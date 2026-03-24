"""
MPME Connect — Place de Marché de Crédit (P3)
===============================================
Matching intelligent entre le profil MPME et les offres de crédit
disponibles au Bénin. Catalogue, filtrage, scoring de compatibilité.
"""

import json
from pathlib import Path
from typing import Optional

from services.credit_simulator import _calculate_mensualite, _format_fcfa


# ─── Chargement du catalogue + i18n ───
_DATA_DIR = Path(__file__).parent.parent / "data"
_OFFERS_PATH = _DATA_DIR / "credit_offers.json"
_I18N_PATH = _DATA_DIR / "credit_offers_i18n.json"
_CATALOG: dict = {}
_I18N: dict = {}


def _load_catalog():
    global _CATALOG
    if not _CATALOG:
        with open(_OFFERS_PATH, "r", encoding="utf-8") as f:
            _CATALOG = json.load(f)
    return _CATALOG


def _load_i18n():
    global _I18N
    if not _I18N:
        with open(_I18N_PATH, "r", encoding="utf-8") as f:
            _I18N = json.load(f)
    return _I18N


def _get_i18n(offer_id: str) -> dict:
    """Retourne les traductions fon/yoruba pour une offre."""
    i18n = _load_i18n()
    return i18n.get(offer_id, {})


# ─────────────────────────────────────────────
# CATALOGUE — Liste des offres
# ─────────────────────────────────────────────

def get_all_offers(
    type_filter: Optional[str] = None,
    institution_filter: Optional[str] = None,
) -> list[dict]:
    """
    Retourne toutes les offres du catalogue avec filtrage optionnel.

    Args:
        type_filter: 'microfinance', 'credit_pme', 'credit_bancaire', 'fonds_nationaux'
        institution_filter: nom de l'institution (ex: 'FECECAM')
    """
    catalog = _load_catalog()
    offers = catalog.get("offers", [])

    if type_filter:
        offers = [o for o in offers if o["product"]["type"] == type_filter]

    if institution_filter:
        inst_lower = institution_filter.lower()
        offers = [o for o in offers if inst_lower in o["institution"]["name"].lower()]

    summaries = [_format_offer_summary(o) for o in offers]
    ui = _load_i18n().get("_ui_labels", {})
    return {"offers": summaries, "ui_labels": ui}


def get_offer_detail(offer_id: str) -> Optional[dict]:
    """Retourne le détail complet d'une offre — enrichi avec traductions fon/yoruba."""
    catalog = _load_catalog()
    for offer in catalog.get("offers", []):
        if offer["id"] == offer_id:
            i18n = _get_i18n(offer_id)
            result = {**offer}
            result["i18n"] = i18n
            # Injecter les labels UI trilingues
            ui = _load_i18n().get("_ui_labels", {})
            result["ui_labels"] = ui
            return result
    return None


# ─────────────────────────────────────────────
# MATCHING — Profil MPME → Offres compatibles
# ─────────────────────────────────────────────

def match_offers(
    score: float,
    formalization: dict,
    user_profile: Optional[dict] = None,
    montant_souhaite: Optional[int] = None,
    duree_mois: Optional[int] = None,
) -> dict:
    """
    Matching intelligent : croise le profil MPME avec le catalogue.

    Args:
        score: score de maturité (0-100)
        formalization: dict {ifu, rccm, cnss} → 'done'|'pending'|'not_started'
        user_profile: dict optionnel {years_active, sector, age, gender, has_bank_account}
        montant_souhaite: montant désiré en FCFA (optionnel)
        duree_mois: durée souhaitée (optionnel)

    Returns:
        dict avec offres compatibles, presque compatibles, et non compatibles
    """
    catalog = _load_catalog()
    offers = catalog.get("offers", [])

    has_ifu = formalization.get("ifu") == "done"
    has_rccm = formalization.get("rccm") == "done"
    has_cnss = formalization.get("cnss") == "done"
    has_bank = (user_profile or {}).get("has_bank_account", False)
    years_active = (user_profile or {}).get("years_active", 0)
    months_active = years_active * 12

    compatible = []
    almost = []
    not_compatible = []

    for offer in offers:
        cond = offer["conditions"]
        match_result = _evaluate_match(
            offer=offer,
            score=score,
            has_ifu=has_ifu,
            has_rccm=has_rccm,
            has_cnss=has_cnss,
            has_bank=has_bank,
            months_active=months_active,
            montant_souhaite=montant_souhaite,
        )

        # Ajouter la simulation si compatible et montant demandé
        if match_result["compatible"] and montant_souhaite:
            montant = max(cond["montant_min"], min(montant_souhaite, cond["montant_max"]))
            duree = duree_mois or min(12, cond["duree_max_mois"])
            duree = max(cond["duree_min_mois"], min(duree, cond["duree_max_mois"]))

            sim = {
                "montant": montant,
                "duree_mois": duree,
                "mensualite_min": _calculate_mensualite(montant, cond["taux_annuel_min"], duree)["mensualite"],
                "mensualite_max": _calculate_mensualite(montant, cond["taux_annuel_max"], duree)["mensualite"],
                "cout_total_min": _calculate_mensualite(montant, cond["taux_annuel_min"], duree)["cout_total"],
                "cout_total_max": _calculate_mensualite(montant, cond["taux_annuel_max"], duree)["cout_total"],
            }
            match_result["simulation"] = sim

        summary = _format_offer_summary(offer)
        summary["match"] = match_result

        if match_result["compatible"]:
            compatible.append(summary)
        elif match_result["compatibility_score"] >= 60:
            almost.append(summary)
        else:
            not_compatible.append(summary)

    # Trier par score de compatibilité
    compatible.sort(key=lambda o: -o["match"]["compatibility_score"])
    almost.sort(key=lambda o: -o["match"]["compatibility_score"])

    ui = _load_i18n().get("_ui_labels", {})
    return {
        "compatible": compatible,
        "almost_compatible": almost,
        "not_compatible": not_compatible,
        "total_offers": len(offers),
        "compatible_count": len(compatible),
        "summary": _build_matching_summary(score, compatible, almost, formalization),
        "ui_labels": ui,
    }


def _evaluate_match(
    offer: dict,
    score: float,
    has_ifu: bool,
    has_rccm: bool,
    has_cnss: bool,
    has_bank: bool,
    months_active: int,
    montant_souhaite: Optional[int],
) -> dict:
    """Évalue la compatibilité entre un profil et une offre."""
    cond = offer["conditions"]
    blockers = []
    warnings = []
    points = 0
    max_points = 0

    # Score minimum (30 pts)
    max_points += 30
    if score >= cond["score_min"]:
        points += 30
    else:
        gap = cond["score_min"] - score
        if gap <= 10:
            points += 15
            warnings.append(f"Score proche du minimum ({score:.0f}/{cond['score_min']})")
        else:
            blockers.append(f"Score insuffisant ({score:.0f} < {cond['score_min']})")

    # IFU (20 pts)
    max_points += 20
    if not cond["requires_ifu"]:
        points += 20
    elif has_ifu:
        points += 20
    else:
        blockers.append("IFU requis")

    # RCCM (15 pts)
    max_points += 15
    if not cond["requires_rccm"]:
        points += 15
    elif has_rccm:
        points += 15
    else:
        blockers.append("RCCM requis")

    # CNSS (5 pts)
    max_points += 5
    if not cond["requires_cnss"]:
        points += 5
    elif has_cnss:
        points += 5
    else:
        warnings.append("CNSS recommandée")

    # Compte bancaire (10 pts)
    max_points += 10
    if not cond["requires_bank_account"]:
        points += 10
    elif has_bank:
        points += 10
    else:
        blockers.append("Compte bancaire requis")

    # Ancienneté (10 pts)
    max_points += 10
    if months_active >= cond["anciennete_min_mois"]:
        points += 10
    elif cond["anciennete_min_mois"] - months_active <= 6:
        points += 5
        warnings.append(f"Ancienneté proche du minimum ({months_active} mois / {cond['anciennete_min_mois']} requis)")
    else:
        blockers.append(f"Ancienneté insuffisante ({months_active} mois < {cond['anciennete_min_mois']} requis)")

    # Montant (10 pts)
    max_points += 10
    if montant_souhaite:
        if cond["montant_min"] <= montant_souhaite <= cond["montant_max"]:
            points += 10
        elif montant_souhaite < cond["montant_min"]:
            points += 5
            warnings.append(f"Montant minimum : {_format_fcfa(cond['montant_min'])}")
        else:
            points += 3
            warnings.append(f"Montant maximum : {_format_fcfa(cond['montant_max'])}")
    else:
        points += 10  # Pas de filtre montant

    compatibility_score = round((points / max_points) * 100) if max_points > 0 else 0
    is_compatible = len(blockers) == 0

    # Badge
    if is_compatible and compatibility_score >= 90:
        badge = "excellent"
        badge_label = "Parfaitement adapté"
        badge_color = "green"
    elif is_compatible:
        badge = "compatible"
        badge_label = "Compatible"
        badge_color = "blue"
    elif compatibility_score >= 60:
        badge = "almost"
        badge_label = "Presque éligible"
        badge_color = "yellow"
    else:
        badge = "not_compatible"
        badge_label = "Non éligible"
        badge_color = "red"

    return {
        "compatible": is_compatible,
        "compatibility_score": compatibility_score,
        "badge": badge,
        "badge_label": badge_label,
        "badge_label_fon": _badge_fon(badge),
        "badge_label_yoruba": _badge_yoruba(badge),
        "badge_color": badge_color,
        "blockers": blockers,
        "warnings": warnings,
        "unlock_actions": _get_unlock_actions(blockers),
    }


# ─────────────────────────────────────────────
# FORMATAGE
# ─────────────────────────────────────────────

def _format_offer_summary(offer: dict) -> dict:
    """Résumé d'une offre pour l'affichage en carte — trilingue FR/Fon/Yoruba."""
    cond = offer["conditions"]
    i18n = _get_i18n(offer["id"])
    fon = i18n.get("fon", {})
    yoruba = i18n.get("yoruba", {})

    return {
        "id": offer["id"],
        "institution": offer["institution"]["name"],
        "institution_type": offer["institution"]["type"],
        "product_name": offer["product"]["name"],
        "product_name_fon": fon.get("name", ""),
        "product_name_yoruba": yoruba.get("name", ""),
        "product_type": offer["product"]["type"],
        "description": offer["product"]["description"],
        "description_fon": fon.get("description", ""),
        "description_yoruba": yoruba.get("description", ""),
        "target": offer["product"]["target"],
        "target_fon": fon.get("target", ""),
        "target_yoruba": yoruba.get("target", ""),
        "montant_range": f"{_format_fcfa(cond['montant_min'])} - {_format_fcfa(cond['montant_max'])}",
        "taux_range": f"{cond['taux_annuel_min']}% - {cond['taux_annuel_max']}%",
        "duree_range": f"{cond['duree_min_mois']} - {cond['duree_max_mois']} mois",
        "garantie": cond["garantie"],
        "garantie_fon": fon.get("garantie", ""),
        "garantie_yoruba": yoruba.get("garantie", ""),
        "requires_ifu": cond["requires_ifu"],
        "requires_rccm": cond["requires_rccm"],
        "score_min": cond["score_min"],
        "avantages": offer.get("avantages", []),
        "avantages_fon": fon.get("avantages", []),
        "avantages_yoruba": yoruba.get("avantages", []),
        "tags": offer.get("tags", []),
    }


def _badge_fon(badge: str) -> str:
    return {
        "excellent": "É sɔgbe tawun",
        "compatible": "É sɔgbe",
        "almost": "É ɖo kpɛ́ɖɛ́",
        "not_compatible": "É ma sɔgbe ǎ",
    }.get(badge, "")


def _badge_yoruba(badge: str) -> str:
    return {
        "excellent": "Ó bá a mu pátápátá",
        "compatible": "Ó bá a mu",
        "almost": "Ó fẹ́rẹ̀ẹ́ bá a mu",
        "not_compatible": "Kò bá a mu",
    }.get(badge, "")


def _get_unlock_actions(blockers: list[str]) -> list[dict]:
    """Actions concrètes pour débloquer une offre."""
    actions = []
    for b in blockers:
        if "Score insuffisant" in b:
            actions.append({
                "action": "Augmentez votre score",
                "action_fon": "Dó score towe jí",
                "action_yoruba": "Mú score rẹ ga síi",
                "how": "Enregistrez vos transactions quotidiennement et complétez votre formalisation.",
            })
        elif "IFU" in b:
            actions.append({
                "action": "Obtenez votre IFU",
                "action_fon": "Yí IFU towe",
                "action_yoruba": "Gba IFU rẹ",
                "how": "Rendez-vous sur ifu.impots.bj — gratuit, 24-72h.",
            })
        elif "RCCM" in b:
            actions.append({
                "action": "Immatriculez au RCCM",
                "action_fon": "Yí RCCM towe",
                "action_yoruba": "Gba RCCM rẹ",
                "how": "Rendez-vous sur monentreprise.bj — 15 000 à 50 000 FCFA.",
            })
        elif "Compte bancaire" in b:
            actions.append({
                "action": "Ouvrez un compte bancaire",
                "action_fon": "Hùn compte bancaire",
                "action_yoruba": "Ṣí account banki kan",
                "how": "FECECAM, Ecobank ou BOA — dépôt initial dès 5 000 FCFA.",
            })
        elif "Ancienneté" in b:
            actions.append({
                "action": "Continuez votre activité",
                "action_fon": "Yì nukɔn kpo azɔ̌ towe kpo",
                "action_yoruba": "Máa tẹ̀síwájú pẹ̀lú iṣẹ́ rẹ",
                "how": "Enregistrez régulièrement vos transactions pour prouver votre ancienneté.",
            })
    return actions


def _build_matching_summary(
    score: float,
    compatible: list,
    almost: list,
    formalization: dict,
) -> dict:
    """Résumé du matching pour l'utilisateur — trilingue FR/Fon/Yoruba."""
    if compatible:
        best = compatible[0]
        text = (
            f"Avec votre score de {score:.0f}/100, vous êtes éligible à "
            f"{len(compatible)} offre(s) de crédit. "
            f"La meilleure option pour vous : {best['product_name']} "
            f"({best['institution']}) — {best['montant_range']}."
        )
        text_fon = (
            f"Kpo score {score:.0f}/100 towe kpo, a sixu byɔ́ crédit "
            f"{len(compatible)}. {best['product_name']} ({best['institution']}) "
            f"nyí ee ɖagbe hugǎn nú we é."
        )
        best_name_yoruba = best.get("product_name_yoruba", best["product_name"])
        text_yoruba = (
            f"Pẹ̀lú score {score:.0f}/100 rẹ, o lè béèrè fún owó àyànfúnni "
            f"{len(compatible)}. {best_name_yoruba} ({best['institution']}) "
            f"ni èyí tí ó dára jù lọ fún ẹ."
        )
    elif almost:
        text = (
            f"Votre score de {score:.0f}/100 est proche de l'éligibilité pour "
            f"{len(almost)} offre(s). Quelques actions simples vous ouvriront ces portes."
        )
        text_fon = (
            f"Score {score:.0f}/100 towe ɖo kpɛ́ɖɛ́. Afɔ kpɛví ɖé lɛ ná hun ali nú we."
        )
        text_yoruba = (
            f"Score {score:.0f}/100 rẹ súnmọ́ àǹfààní fún owó àyànfúnni "
            f"{len(almost)}. Ìgbésẹ̀ kékeré kan máa ṣí ilẹ̀kùn fún ẹ."
        )
    else:
        text = (
            f"Avec votre score actuel de {score:.0f}/100, commencez par l'IFU "
            f"et enregistrez vos transactions. Chaque étape vous rapproche du crédit."
        )
        text_fon = (
            f"Bɛ̌ kpo IFU kpo bo wlán nusàsà towe lɛ. "
            f"Afɔ ɖokpo ɖokpo nɔ d'alɔ we."
        )
        text_yoruba = (
            f"Bẹ̀rẹ̀ pẹ̀lú IFU kí o sì máa kọ àwọn owó tí ẹ ń ṣòwò sílẹ̀. "
            f"Ìgbésẹ̀ kọ̀ọ̀kan máa mú ẹ súnmọ́ owó àyànfúnni."
        )

    return {
        "text": text,
        "text_fon": text_fon,
        "text_yoruba": text_yoruba,
    }
