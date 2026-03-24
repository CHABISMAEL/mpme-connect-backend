"""
MPME Connect — Simulateur de Crédit
====================================
Simule les conditions de crédit accessibles selon le score de maturité.
Calcule mensualités, coût total, et compare les offres disponibles.
"""

from typing import Optional


# Taux d'intérêt annuels moyens par type de crédit au Bénin (2024-2025)
CREDIT_OFFERS = {
    "microfinance": {
        "name": "Crédit Microfinance",
        "institutions": [
            {"name": "FECECAM", "taux_min": 18, "taux_max": 24, "duree_max_mois": 12},
            {"name": "PADME", "taux_min": 15, "taux_max": 22, "duree_max_mois": 18},
            {"name": "FINADEV", "taux_min": 18, "taux_max": 24, "duree_max_mois": 12},
        ],
        "montant_min": 50_000,
        "montant_max": 2_000_000,
        "score_min": 20,
        "requires_ifu": False,
        "requires_rccm": False,
        "garantie": "Caution solidaire ou épargne préalable (10-20%)",
    },
    "credit_pme": {
        "name": "Crédit PME",
        "institutions": [
            {"name": "PADME", "taux_min": 12, "taux_max": 18, "duree_max_mois": 24},
            {"name": "FECECAM", "taux_min": 14, "taux_max": 20, "duree_max_mois": 24},
            {"name": "Ecobank Xpress", "taux_min": 10, "taux_max": 15, "duree_max_mois": 36},
        ],
        "montant_min": 500_000,
        "montant_max": 10_000_000,
        "score_min": 40,
        "requires_ifu": True,
        "requires_rccm": False,
        "garantie": "IFU + business plan + garantie matérielle ou caution",
    },
    "credit_bancaire": {
        "name": "Crédit Bancaire",
        "institutions": [
            {"name": "Ecobank", "taux_min": 8, "taux_max": 14, "duree_max_mois": 48},
            {"name": "BOA", "taux_min": 9, "taux_max": 15, "duree_max_mois": 48},
            {"name": "Coris Bank", "taux_min": 8, "taux_max": 13, "duree_max_mois": 60},
            {"name": "BGFI", "taux_min": 10, "taux_max": 16, "duree_max_mois": 48},
        ],
        "montant_min": 2_000_000,
        "montant_max": 50_000_000,
        "score_min": 60,
        "requires_ifu": True,
        "requires_rccm": True,
        "garantie": "IFU + RCCM + états financiers + garantie immobilière ou matérielle",
    },
    "fonds_nationaux": {
        "name": "Fonds Nationaux",
        "institutions": [
            {"name": "FNM", "taux_min": 5, "taux_max": 10, "duree_max_mois": 36},
            {"name": "FNPEEJ", "taux_min": 3, "taux_max": 8, "duree_max_mois": 48},
        ],
        "montant_min": 1_000_000,
        "montant_max": 20_000_000,
        "score_min": 70,
        "requires_ifu": True,
        "requires_rccm": True,
        "garantie": "IFU + RCCM + plan d'affaires détaillé + garantie",
    },
}


def simulate_credit(
    score: float,
    formalization: dict,
    montant_souhaite: int,
    duree_mois: int = 12,
) -> dict:
    """
    Simule les crédits accessibles et calcule les mensualités.

    Args:
        score: score de maturité (0-100)
        formalization: dict {ifu, rccm, cnss} avec valeurs 'done'|'pending'|'not_started'
        montant_souhaite: montant désiré en FCFA
        duree_mois: durée souhaitée en mois

    Returns:
        dict avec offres accessibles, simulations détaillées, et conseil
    """
    has_ifu = formalization.get("ifu") == "done"
    has_rccm = formalization.get("rccm") == "done"

    accessible = []
    non_accessible = []

    for credit_type, offer in CREDIT_OFFERS.items():
        eligible = True
        blockers = []

        if score < offer["score_min"]:
            eligible = False
            blockers.append(f"Score insuffisant ({score:.0f} < {offer['score_min']})")

        if offer["requires_ifu"] and not has_ifu:
            eligible = False
            blockers.append("IFU requis")

        if offer["requires_rccm"] and not has_rccm:
            eligible = False
            blockers.append("RCCM requis")

        if eligible:
            # Vérifier le montant
            montant = max(offer["montant_min"], min(montant_souhaite, offer["montant_max"]))

            simulations = []
            for inst in offer["institutions"]:
                duree = min(duree_mois, inst["duree_max_mois"])
                sim_min = _calculate_mensualite(montant, inst["taux_min"], duree)
                sim_max = _calculate_mensualite(montant, inst["taux_max"], duree)

                simulations.append({
                    "institution": inst["name"],
                    "montant": montant,
                    "duree_mois": duree,
                    "taux_range": f"{inst['taux_min']}% - {inst['taux_max']}%",
                    "mensualite_min": sim_min["mensualite"],
                    "mensualite_max": sim_max["mensualite"],
                    "cout_total_min": sim_min["cout_total"],
                    "cout_total_max": sim_max["cout_total"],
                    "interet_total_min": sim_min["interet_total"],
                    "interet_total_max": sim_max["interet_total"],
                })

            accessible.append({
                "type": credit_type,
                "name": offer["name"],
                "montant_ajuste": montant,
                "montant_range": f"{_format_fcfa(offer['montant_min'])} - {_format_fcfa(offer['montant_max'])}",
                "garantie": offer["garantie"],
                "simulations": simulations,
                "meilleure_offre": min(simulations, key=lambda s: s["mensualite_min"]),
            })
        else:
            non_accessible.append({
                "type": credit_type,
                "name": offer["name"],
                "blockers": blockers,
                "score_requis": offer["score_min"],
                "montant_range": f"{_format_fcfa(offer['montant_min'])} - {_format_fcfa(offer['montant_max'])}",
                "comment_debloquer": _get_unlock_advice(blockers),
            })

    # Conseil personnalisé
    conseil = _get_conseil(score, accessible, non_accessible, montant_souhaite)

    return {
        "montant_demande": montant_souhaite,
        "duree_demandee": duree_mois,
        "score_actuel": score,
        "offres_accessibles": accessible,
        "offres_non_accessibles": non_accessible,
        "nombre_offres": len(accessible),
        "conseil": conseil,
    }


def simulate_score_impact(
    current_score: float,
    formalization: dict,
    montant_souhaite: int,
) -> list[dict]:
    """
    Montre l'impact de chaque action sur les crédits débloqués.
    Ex: "Si vous obtenez l'IFU → score +10 → crédit PME débloqué"
    """
    impacts = []

    # Simuler IFU
    if formalization.get("ifu") != "done":
        new_form = {**formalization, "ifu": "done"}
        new_score = current_score + 10
        result = simulate_credit(new_score, new_form, montant_souhaite)
        impacts.append({
            "action": "Obtenir l'IFU",
            "action_fon": "Yí IFU",
            "action_yoruba": "Gba IFU",
            "score_gain": "+10 pts",
            "new_score": round(new_score, 1),
            "new_credits": len(result["offres_accessibles"]),
            "credits_debloques": [o["name"] for o in result["offres_accessibles"]],
            "effort": "Facile — gratuit, 24-72h",
            "priority": 1,
        })

    # Simuler RCCM
    if formalization.get("rccm") != "done":
        new_form = {**formalization, "rccm": "done"}
        new_score = current_score + 10
        result = simulate_credit(new_score, new_form, montant_souhaite)
        impacts.append({
            "action": "Obtenir le RCCM",
            "action_fon": "Yí RCCM",
            "action_yoruba": "Gba RCCM",
            "score_gain": "+10 pts",
            "new_score": round(new_score, 1),
            "new_credits": len(result["offres_accessibles"]),
            "credits_debloques": [o["name"] for o in result["offres_accessibles"]],
            "effort": "Moyen — 15 000 à 50 000 FCFA",
            "priority": 2,
        })

    # Simuler IFU + RCCM ensemble
    if formalization.get("ifu") != "done" and formalization.get("rccm") != "done":
        new_form = {**formalization, "ifu": "done", "rccm": "done"}
        new_score = current_score + 20
        result = simulate_credit(new_score, new_form, montant_souhaite)
        impacts.append({
            "action": "IFU + RCCM ensemble",
            "action_fon": "IFU kpo RCCM kpo",
            "action_yoruba": "IFU àti RCCM papọ̀",
            "score_gain": "+20 pts",
            "new_score": round(new_score, 1),
            "new_credits": len(result["offres_accessibles"]),
            "credits_debloques": [o["name"] for o in result["offres_accessibles"]],
            "effort": "Moyen — peut se faire en parallèle en 1 semaine",
            "priority": 1,
        })

    # Simuler amélioration comptabilité (+15 pts)
    new_score = current_score + 15
    result = simulate_credit(new_score, formalization, montant_souhaite)
    impacts.append({
        "action": "Enregistrer vos transactions pendant 1 mois",
        "action_fon": "Wlán nusàsà lɛ nú sun ɖokpo",
        "action_yoruba": "Kọ àwọn owó tí ẹ ń ṣe sílẹ̀ fún oṣù kan",
        "score_gain": "+15 pts (estimé)",
        "new_score": round(new_score, 1),
        "new_credits": len(result["offres_accessibles"]),
        "credits_debloques": [o["name"] for o in result["offres_accessibles"]],
        "effort": "Facile — 2 minutes/jour avec MPME Connect",
        "priority": 2,
    })

    impacts.sort(key=lambda i: i["priority"])
    return impacts


# ─────────────────────────────────────────────
# CALCULS FINANCIERS
# ─────────────────────────────────────────────

def _calculate_mensualite(montant: int, taux_annuel: float, duree_mois: int) -> dict:
    """Calcul de mensualité par amortissement constant."""
    taux_mensuel = taux_annuel / 100 / 12

    if taux_mensuel == 0:
        mensualite = montant / duree_mois
    else:
        # Formule d'annuité constante
        mensualite = montant * (taux_mensuel * (1 + taux_mensuel) ** duree_mois) / \
                     ((1 + taux_mensuel) ** duree_mois - 1)

    cout_total = mensualite * duree_mois
    interet_total = cout_total - montant

    return {
        "mensualite": round(mensualite),
        "cout_total": round(cout_total),
        "interet_total": round(interet_total),
    }


def _format_fcfa(amount: int) -> str:
    """Formate un montant en FCFA lisible."""
    if amount >= 1_000_000:
        return f"{amount / 1_000_000:.0f} M FCFA"
    elif amount >= 1_000:
        return f"{amount / 1_000:.0f} 000 FCFA"
    return f"{amount} FCFA"


def _get_unlock_advice(blockers: list[str]) -> str:
    """Conseil pour débloquer un type de crédit."""
    advice = []
    for b in blockers:
        if "Score insuffisant" in b:
            advice.append("Enregistrez vos transactions quotidiennement et complétez votre formalisation pour augmenter votre score.")
        if "IFU" in b:
            advice.append("Rendez-vous sur ifu.impots.bj pour obtenir votre IFU gratuitement (24-72h).")
        if "RCCM" in b:
            advice.append("Immatriculez votre entreprise sur monentreprise.bj (15 000 - 50 000 FCFA).")
    return " ".join(advice)


def _get_conseil(
    score: float,
    accessible: list,
    non_accessible: list,
    montant: int
) -> dict:
    """Génère un conseil personnalisé."""
    if not accessible:
        return {
            "text": f"Avec votre score actuel de {score:.0f}/100, aucun crédit formel n'est encore accessible. "
                    f"Mais pas de panique ! Commencez par l'IFU et enregistrez vos transactions pour construire votre profil.",
            "text_fon": f"Kpo score {score:.0f}/100 towe kpo, crédit sísɔ́ kó vɛ́ wǔ kpɛ́ɖɛ́. "
                        f"Ma ɖi xɛsi ó! Bɛ̌ kpo IFU kpo bo wlán nusàsà towe lɛ.",
            "urgence": "high",
        }

    best = accessible[-1]  # Le plus avantageux (dernier = plus gros montant)
    best_sim = best["meilleure_offre"]

    text = (
        f"Bonne nouvelle ! Avec votre score de {score:.0f}/100, "
        f"vous pouvez accéder au {best['name']}. "
        f"Pour {_format_fcfa(best_sim['montant'])} sur {best_sim['duree_mois']} mois, "
        f"comptez environ {_format_fcfa(best_sim['mensualite_min'])} à "
        f"{_format_fcfa(best_sim['mensualite_max'])}/mois."
    )

    if non_accessible:
        next_type = non_accessible[0]
        text += f" En améliorant votre score, vous pourrez aussi accéder au {next_type['name']}."

    return {
        "text": text,
        "text_fon": f"Wɛn ɖagbe! Score {score:.0f}/100 towe zɔ́n bɔ a sixu byɔ́ {best['name']}.",
        "urgence": "low" if len(accessible) >= 3 else "medium",
    }
