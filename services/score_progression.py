"""
MPME Connect — Score Progression & What-If Simulator
=====================================================
Montre à la MPME l'impact concret de chaque action sur son score.
"Si je fais X, mon score passe de Y à Z et je débloque tel crédit."
"""


def simulate_progression(current_details: dict, formalization: dict) -> dict:
    """
    Simule les gains de score pour chaque action possible.

    Args:
        current_details: le dict 'details' retourné par calculate_score()
        formalization: dict {ifu, rccm, cnss} avec valeurs 'done'|'pending'|'not_started'

    Returns:
        dict avec actions possibles, gains estimés, et parcours optimal
    """
    current_total = sum(d["score"] for d in current_details.values())
    actions = []

    # ── Gains formalisation ──
    if formalization.get("ifu") != "done":
        current_ifu = current_details.get("formalisation", {}).get("sub", {}).get("ifu", 0)
        gain = 10 - current_ifu
        actions.append({
            "id": "ifu",
            "action": "Obtenir l'IFU",
            "action_fon": "Yí IFU towe",
            "action_yoruba": "Gba IFU rẹ",
            "category": "formalisation",
            "gain_points": gain,
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "facile",
            "effort_label": "Gratuit, 24-72h",
            "effort_label_fon": "Vɛ́ nǔ ǎ, ganxixo 24-72",
            "unlocks": _get_unlocks(current_total + gain, {**formalization, "ifu": "done"}),
            "priority": 1,
        })

    if formalization.get("rccm") != "done":
        current_rccm = current_details.get("formalisation", {}).get("sub", {}).get("rccm", 0)
        gain = 10 - current_rccm
        actions.append({
            "id": "rccm",
            "action": "Obtenir le RCCM",
            "action_fon": "Yí RCCM towe",
            "action_yoruba": "Gba RCCM rẹ",
            "category": "formalisation",
            "gain_points": gain,
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "moyen",
            "effort_label": "15 000 - 50 000 FCFA, 24-72h",
            "effort_label_fon": "Akwɛ̀ 15 000 - 50 000, ganxixo 24-72",
            "unlocks": _get_unlocks(current_total + gain, {**formalization, "rccm": "done"}),
            "priority": 2,
        })

    if formalization.get("cnss") != "done":
        current_cnss = current_details.get("formalisation", {}).get("sub", {}).get("cnss", 0)
        gain = 5 - current_cnss
        actions.append({
            "id": "cnss",
            "action": "S'inscrire à la CNSS",
            "action_fon": "Wlán nyikɔ ɖo CNSS",
            "action_yoruba": "Forúkọ sílẹ̀ ní CNSS",
            "category": "formalisation",
            "gain_points": gain,
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "moyen",
            "effort_label": "Inscription gratuite",
            "effort_label_fon": "Nyikɔ wlánwlán vɛ́ nǔ ǎ",
            "unlocks": _get_unlocks(current_total + gain, {**formalization, "cnss": "done"}),
            "priority": 3,
        })

    # ── Gains comptabilité ──
    compta = current_details.get("comptabilite", {})
    compta_score = compta.get("score", 0)
    compta_max = compta.get("max", 30)
    if compta_score < compta_max * 0.7:
        gain = min(compta_max - compta_score, 15)  # Gain réaliste sur 1 mois
        actions.append({
            "id": "comptabilite_reguliere",
            "action": "Enregistrer vos transactions chaque jour pendant 1 mois",
            "action_fon": "Wlán nusàsà towe lɛ gbè bǐ gbè nú sun ɖokpo",
            "action_yoruba": "Kọ gbogbo owó tí ẹ ń ná àti tí ẹ ń gbà sílẹ̀ lójoojúmọ́",
            "category": "comptabilite",
            "gain_points": round(gain, 1),
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "facile",
            "effort_label": "2 minutes/jour avec MPME Connect",
            "effort_label_fon": "Cɛjú 2 gbè bǐ gbè kpo MPME Connect kpo",
            "unlocks": _get_unlocks(current_total + gain, formalization),
            "priority": 1,
        })

    # ── Gains secteur ──
    secteur = current_details.get("secteur", {})
    secteur_score = secteur.get("score", 0)
    if secteur_score < 10:
        gain = min(15 - secteur_score, 8)
        actions.append({
            "id": "secteur",
            "action": "Consulter les infos de votre secteur dans l'app",
            "action_fon": "Kpɔ́n nǔ e kúnkplɔ́n nú we dó azɔ̌ towe wú é",
            "action_yoruba": "Wo àwọn ìròyìn nípa iṣẹ́ rẹ nínú app náà",
            "category": "secteur",
            "gain_points": round(gain, 1),
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "facile",
            "effort_label": "5 minutes de lecture",
            "effort_label_fon": "Cɛjú 5 xixa",
            "unlocks": _get_unlocks(current_total + gain, formalization),
            "priority": 4,
        })

    # ── Gains engagement ──
    engagement = current_details.get("engagement", {})
    engagement_score = engagement.get("score", 0)
    if engagement_score < 7:
        gain = min(10 - engagement_score, 6)
        actions.append({
            "id": "engagement",
            "action": "Utiliser l'app régulièrement (1x/jour)",
            "action_fon": "Zán application ɔ gbè bǐ gbè",
            "action_yoruba": "Lo app náà lójoojúmọ́",
            "category": "engagement",
            "gain_points": round(gain, 1),
            "new_score": round(min(current_total + gain, 100), 1),
            "effort": "facile",
            "effort_label": "Ouvrir l'app chaque jour",
            "effort_label_fon": "Hùn application ɔ gbè bǐ gbè",
            "unlocks": _get_unlocks(current_total + gain, formalization),
            "priority": 4,
        })

    # ── Gain cohérence ──
    coherence = current_details.get("coherence", {})
    if coherence.get("score", 0) < 5:
        actions.append({
            "id": "coherence",
            "action": "Mettre à jour votre chiffre d'affaires déclaré",
            "action_fon": "Ðyɔ akwɛ̀ nabi e a ɖɔ a nɔ mɔ é",
            "action_yoruba": "Ṣe àtúnṣe owó tí ẹ sọ pé ẹ ń gbà",
            "category": "coherence",
            "gain_points": 10,
            "new_score": round(min(current_total + 10, 100), 1),
            "effort": "facile",
            "effort_label": "2 minutes dans votre profil",
            "effort_label_fon": "Cɛjú 2 ɖo profil towe mɛ",
            "unlocks": _get_unlocks(current_total + 10, formalization),
            "priority": 3,
        })

    # Trier par rapport gain/effort
    actions.sort(key=lambda a: (-a["gain_points"] / (1 if a["effort"] == "facile" else 2), a["priority"]))

    # Parcours optimal (top 3 actions cumulées)
    optimal_path = _build_optimal_path(actions[:3], current_total, formalization)

    return {
        "current_score": round(current_total, 1),
        "actions": actions,
        "optimal_path": optimal_path,
        "potential_max": round(min(current_total + sum(a["gain_points"] for a in actions), 100), 1),
    }


def _get_unlocks(score: float, formalization: dict) -> list[str]:
    """Retourne les types de crédit débloqués à ce score."""
    unlocks = []
    has_ifu = formalization.get("ifu") == "done"
    has_rccm = formalization.get("rccm") == "done"

    if score >= 20:
        unlocks.append("Microfinance (50K - 2M FCFA)")
    if score >= 40 and has_ifu:
        unlocks.append("Crédit PME (500K - 10M FCFA)")
    if score >= 60 and has_ifu and has_rccm:
        unlocks.append("Crédit Bancaire (2M - 50M FCFA)")
    if score >= 70 and has_ifu and has_rccm:
        unlocks.append("Fonds Nationaux (1M - 20M FCFA)")
    return unlocks


def _build_optimal_path(top_actions: list, current_score: float, formalization: dict) -> dict:
    """Construit le chemin optimal en 3 étapes."""
    steps = []
    running_score = current_score
    running_form = dict(formalization)

    for i, action in enumerate(top_actions):
        running_score += action["gain_points"]
        running_score = min(running_score, 100)

        # Mettre à jour la formalisation simulée
        if action["id"] == "ifu":
            running_form["ifu"] = "done"
        elif action["id"] == "rccm":
            running_form["rccm"] = "done"
        elif action["id"] == "cnss":
            running_form["cnss"] = "done"

        steps.append({
            "step": i + 1,
            "action": action["action"],
            "gain": f"+{action['gain_points']} pts",
            "score_after": round(running_score, 1),
            "unlocks": _get_unlocks(running_score, running_form),
        })

    return {
        "steps": steps,
        "final_score": round(running_score, 1),
        "total_gain": round(running_score - current_score, 1),
        "message": f"En suivant ces {len(steps)} étapes, votre score passe de {current_score:.0f} à {running_score:.0f}/100.",
        "message_fon": f"Nú a wà afɔ {len(steps)} elɔ lɛ ɔ, score towe ná gosin {current_score:.0f} yì {running_score:.0f}/100.",
    }
