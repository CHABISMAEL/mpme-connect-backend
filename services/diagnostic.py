"""
MPME Connect — Quiz Diagnostic de Formalisation (P4)
====================================================
5 questions pour évaluer le niveau de formalisation d'une MPME.
Génère un score diagnostic + recommandations personnalisées avec
liens, adresses et démarches concrètes au Bénin.
"""

import json
import os
from pathlib import Path


# Charger le guide de formalisation
_GUIDE_PATH = Path(__file__).parent.parent / "data" / "formalization_guide.json"
_GUIDE: dict = {}

def _load_guide():
    global _GUIDE
    if not _GUIDE:
        with open(_GUIDE_PATH, "r", encoding="utf-8") as f:
            _GUIDE = json.load(f)
    return _GUIDE


# ─────────────────────────────────────────────
# DÉFINITION DU QUIZ (5 questions)
# ─────────────────────────────────────────────

QUIZ_QUESTIONS = [
    {
        "id": "q1_ifu",
        "question": "Avez-vous un Identifiant Fiscal Unique (IFU) ?",
        "question_fon": "A ɖó IFU (numéro contribution) à ?",
        "options": [
            {"value": "done", "label": "Oui, j'ai mon IFU", "label_fon": "Ɛ̌, un ɖó IFU ce", "points": 20},
            {"value": "pending", "label": "C'est en cours", "label_fon": "É ɖo wìwà mɛ", "points": 8},
            {"value": "not_started", "label": "Non, pas encore", "label_fon": "Eǒ, un ma ɖó ǎ", "points": 0},
            {"value": "unknown", "label": "Je ne sais pas ce que c'est", "label_fon": "Un tuùn nǔ e é nyí é ǎ", "points": 0}
        ],
        "formalization_key": "ifu"
    },
    {
        "id": "q2_rccm",
        "question": "Votre entreprise est-elle immatriculée au Registre du Commerce (RCCM) ?",
        "question_fon": "Azɔ̌ towe ɖo Registre du Commerce jí à ?",
        "options": [
            {"value": "done", "label": "Oui, j'ai le RCCM", "label_fon": "Ɛ̌, un ɖó RCCM ce", "points": 20},
            {"value": "pending", "label": "C'est en cours", "label_fon": "É ɖo wìwà mɛ", "points": 8},
            {"value": "not_started", "label": "Non", "label_fon": "Eǒ", "points": 0},
            {"value": "unknown", "label": "Je ne sais pas", "label_fon": "Un tuùn ǎ", "points": 0}
        ],
        "formalization_key": "rccm"
    },
    {
        "id": "q3_cnss",
        "question": "Êtes-vous inscrit(e) à la CNSS (Caisse Nationale de Sécurité Sociale) ?",
        "question_fon": "A ɖo CNSS (Sécurité Sociale) jí à ?",
        "options": [
            {"value": "done", "label": "Oui", "label_fon": "Ɛ̌", "points": 15},
            {"value": "pending", "label": "C'est en cours", "label_fon": "É ɖo wìwà mɛ", "points": 5},
            {"value": "not_started", "label": "Non", "label_fon": "Eǒ", "points": 0},
            {"value": "no_employees", "label": "Je n'ai pas d'employés", "label_fon": "Un ma ɖó azɔ̌watɔ́ ǎ", "points": 10}
        ],
        "formalization_key": "cnss"
    },
    {
        "id": "q4_comptabilite",
        "question": "Comment tenez-vous votre comptabilité ?",
        "question_fon": "Nɛ̌ a ka nɔ wlán akwɛ̀ towe lɛ gbɔn ?",
        "options": [
            {"value": "app_or_software", "label": "Avec une application ou un logiciel", "label_fon": "Kpo application kpo", "points": 25},
            {"value": "notebook", "label": "Dans un cahier", "label_fon": "Ðo kàyé mɛ", "points": 15},
            {"value": "memory", "label": "De mémoire / dans ma tête", "label_fon": "Ðo ta ce mɛ", "points": 5},
            {"value": "none", "label": "Je ne tiens pas de comptabilité", "label_fon": "Un nɔ wlán nǔ ǎ", "points": 0}
        ],
        "formalization_key": "comptabilite"
    },
    {
        "id": "q5_compte_bancaire",
        "question": "Avez-vous un compte bancaire ou mobile money pour votre activité ?",
        "question_fon": "A ɖó compte bancaire alǒ mobile money nú azɔ̌ towe à ?",
        "options": [
            {"value": "bank_account", "label": "Oui, un compte bancaire professionnel", "label_fon": "Ɛ̌, compte bancaire azɔ̌ tɔn", "points": 20},
            {"value": "mobile_money", "label": "J'utilise Mobile Money (MTN/Moov)", "label_fon": "Un nɔ zán Mobile Money", "points": 12},
            {"value": "personal", "label": "Mon compte personnel seulement", "label_fon": "Compte ce mɛ tɔn kɛ́ɖɛ́", "points": 5},
            {"value": "none", "label": "Non, je travaille en espèces uniquement", "label_fon": "Eǒ, akwɛ̀ cash kɛ́ɖɛ́", "points": 0}
        ],
        "formalization_key": "compte_bancaire"
    }
]


# ─────────────────────────────────────────────
# TRAITEMENT DU QUIZ
# ─────────────────────────────────────────────

def get_quiz() -> dict:
    """Retourne les questions du quiz."""
    return {
        "title": "Diagnostic de formalisation",
        "description": "5 questions rapides pour évaluer où en est votre entreprise et vous guider vers les prochaines étapes.",
        "questions": QUIZ_QUESTIONS,
        "total_questions": len(QUIZ_QUESTIONS)
    }


def evaluate_quiz(answers: dict) -> dict:
    """
    Évalue les réponses du quiz et génère le diagnostic.

    Args:
        answers: dict {question_id: selected_value}
            Ex: {"q1_ifu": "done", "q2_rccm": "not_started", ...}

    Returns:
        dict avec score, niveau, état de formalisation,
        recommandations détaillées avec liens et adresses.
    """
    guide = _load_guide()

    total_points = 0
    max_points = 100
    formalization_status = {}
    answer_details = []

    for question in QUIZ_QUESTIONS:
        qid = question["id"]
        selected_value = answers.get(qid, "not_started")

        # Trouver l'option sélectionnée
        selected_option = None
        for opt in question["options"]:
            if opt["value"] == selected_value:
                selected_option = opt
                break

        if not selected_option:
            selected_option = question["options"][-1]  # fallback dernière option
            selected_value = selected_option["value"]

        points = selected_option["points"]
        total_points += points

        # Mapper vers le statut de formalisation
        fkey = question["formalization_key"]
        if selected_value in ("done", "app_or_software", "bank_account"):
            formalization_status[fkey] = "done"
        elif selected_value in ("pending", "notebook", "mobile_money", "personal"):
            formalization_status[fkey] = "pending"
        elif selected_value == "no_employees":
            formalization_status[fkey] = "not_applicable"
        else:
            formalization_status[fkey] = "not_started"

        answer_details.append({
            "question_id": qid,
            "question": question["question"],
            "answer": selected_option["label"],
            "value": selected_value,
            "points": points,
            "max_points": max(o["points"] for o in question["options"]),
            "formalization_key": fkey,
            "status": formalization_status[fkey]
        })

    # Score en pourcentage
    score_pct = round((total_points / max_points) * 100)

    # Niveau
    level = _get_diagnostic_level(score_pct)

    # Recommandations personnalisées
    recommendations = _build_recommendations(formalization_status, answer_details, guide)

    # Prochaine étape prioritaire
    next_step = recommendations[0] if recommendations else None

    return {
        "score": score_pct,
        "score_raw": total_points,
        "score_max": max_points,
        "level": level,
        "formalization_status": formalization_status,
        "answers": answer_details,
        "recommendations": recommendations,
        "next_step": next_step,
        "summary": _build_summary(score_pct, formalization_status)
    }


# ─────────────────────────────────────────────
# NIVEAUX DIAGNOSTIC
# ─────────────────────────────────────────────

def _get_diagnostic_level(score: int) -> dict:
    if score >= 80:
        return {
            "name": "Formalisé",
            "emoji": "🟢",
            "color": "green",
            "message": "Votre entreprise est bien formalisée. Vous pouvez accéder aux crédits bancaires et aux marchés publics.",
            "message_fon": "Azɔ̌ towe ɖo alɔkpa ɖagbe mɛ. A sixu byɔ́ akwɛ̀ ɖo banque."
        }
    elif score >= 60:
        return {
            "name": "Avancé",
            "emoji": "🔵",
            "color": "blue",
            "message": "Vous avez fait de bons progrès. Quelques étapes supplémentaires vous donneront accès à plus d'opportunités.",
            "message_fon": "A ɖo ali ɖagbe jí. Afɔ kpɛví ɖé lɛ kpo bá hun ali nú we."
        }
    elif score >= 40:
        return {
            "name": "En cours",
            "emoji": "🟡",
            "color": "yellow",
            "message": "Vous avez commencé la formalisation. Les étapes ci-dessous vont accélérer votre progression.",
            "message_fon": "A ko bɛ́ ali ɔ. Afɔ e ɖo dò lɛ é ná d'alɔ we."
        }
    elif score >= 20:
        return {
            "name": "Débutant",
            "emoji": "🟠",
            "color": "orange",
            "message": "C'est un bon début ! Commencez par obtenir votre IFU, c'est gratuit et rapide.",
            "message_fon": "Bɛ́ ɖagbe wɛ! Bɛ̌ kpo IFU kpo, é vɛ́ nǔ ǎ bo yá wɛ."
        }
    else:
        return {
            "name": "Informel",
            "emoji": "🔴",
            "color": "red",
            "message": "Votre entreprise est encore informelle. Pas de panique ! Suivez les étapes ci-dessous pour commencer votre formalisation.",
            "message_fon": "Azɔ̌ towe kpó ɖo ali nu. Ma ɖi xɛsi ó! Xwedó afɔ e ɖo dò lɛ é."
        }


# ─────────────────────────────────────────────
# RECOMMANDATIONS DÉTAILLÉES
# ─────────────────────────────────────────────

def _build_recommendations(
    formalization: dict,
    answers: list[dict],
    guide: dict
) -> list[dict]:
    """Construit les recommandations avec infos concrètes du guide."""
    recs = []

    # ── IFU ──
    if formalization.get("ifu") in ("not_started", "pending"):
        ifu_guide = guide.get("ifu", {})
        is_pending = formalization["ifu"] == "pending"

        rec = {
            "priority": 1,
            "step": "ifu",
            "title": "Finalisez votre demande d'IFU" if is_pending else "Obtenez votre IFU (gratuit)",
            "title_fon": "Yí IFU towe (vɛ́ nǔ ǎ)",
            "why": ifu_guide.get("pourquoi", ""),
            "impact": "Débloque l'accès aux crédits PME et bancaires",
            "effort": "Facile — gratuit, 24 à 72h",
            "cost": ifu_guide.get("cout", "Gratuit"),
            "delay": ifu_guide.get("delai", "24-72h"),
            "documents": ifu_guide.get("documents_requis", []),
            "online": ifu_guide.get("demarche_en_ligne", {}),
            "physical_locations": ifu_guide.get("demarche_physique", []),
            "tip": ifu_guide.get("conseil", ""),
            "score_gain": "+10 pts sur votre score de maturité"
        }
        recs.append(rec)

    # ── RCCM ──
    if formalization.get("rccm") in ("not_started", "pending"):
        rccm_guide = guide.get("rccm", {})
        is_pending = formalization["rccm"] == "pending"

        rec = {
            "priority": 2,
            "step": "rccm",
            "title": "Finalisez votre RCCM" if is_pending else "Immatriculez votre entreprise (RCCM)",
            "title_fon": "Wlán azɔ̌ towe ɖo Registre du Commerce jí",
            "why": rccm_guide.get("pourquoi", ""),
            "impact": "Existence légale + accès aux crédits bancaires",
            "effort": "Moyen — 15 000 à 50 000 FCFA, 24-72h",
            "cost": rccm_guide.get("cout", ""),
            "delay": rccm_guide.get("delai", ""),
            "documents": rccm_guide.get("documents_requis", []),
            "online": rccm_guide.get("demarche_en_ligne", {}),
            "physical_locations": rccm_guide.get("demarche_physique", []),
            "tip": rccm_guide.get("conseil", ""),
            "score_gain": "+10 pts sur votre score de maturité"
        }
        recs.append(rec)

    # ── CNSS ──
    if formalization.get("cnss") in ("not_started", "pending"):
        cnss_guide = guide.get("cnss", {})
        is_pending = formalization["cnss"] == "pending"

        rec = {
            "priority": 3,
            "step": "cnss",
            "title": "Finalisez votre inscription CNSS" if is_pending else "Inscrivez-vous à la CNSS",
            "title_fon": "Wlán nyikɔ towe ɖo CNSS",
            "why": cnss_guide.get("pourquoi", ""),
            "impact": "Protection sociale + crédibilité auprès des partenaires",
            "effort": "Moyen — inscription gratuite, cotisations mensuelles",
            "cost": cnss_guide.get("cout", ""),
            "delay": cnss_guide.get("delai", ""),
            "documents": cnss_guide.get("documents_requis", []),
            "online": cnss_guide.get("demarche_en_ligne", {}),
            "physical_locations": cnss_guide.get("demarche_physique", []),
            "tip": cnss_guide.get("conseil", ""),
            "score_gain": "+5 pts sur votre score de maturité"
        }
        # Ne pas recommander si pas d'employés
        if formalization.get("cnss") != "not_applicable":
            recs.append(rec)

    # ── COMPTABILITÉ ──
    compta_answer = next((a for a in answers if a["formalization_key"] == "comptabilite"), None)
    if compta_answer and compta_answer["status"] != "done":
        compta_guide = guide.get("comptabilite", {})
        recs.append({
            "priority": 1 if compta_answer["status"] == "not_started" else 3,
            "step": "comptabilite",
            "title": "Commencez à enregistrer vos transactions" if compta_answer["status"] == "not_started"
                     else "Passez à la comptabilité numérique",
            "title_fon": "Bɛ̌ wlán nusàsà towe lɛ",
            "why": compta_guide.get("pourquoi", "La comptabilité est la base de votre score. Les banques veulent voir vos chiffres."),
            "impact": "Jusqu'à +30 pts de score comptable",
            "effort": "Facile — 2 minutes par transaction avec MPME Connect",
            "cost": "Gratuit avec MPME Connect",
            "delay": "Immédiat",
            "documents": [],
            "online": {
                "url": "",
                "instructions": "Utilisez le module Comptabilité de MPME Connect. Saisissez chaque vente et chaque achat, même vocalement."
            },
            "physical_locations": compta_guide.get("options_accompagnement", []),
            "tip": compta_guide.get("conseil", ""),
            "score_gain": "+15 à +30 pts sur votre score comptable"
        })

    # ── COMPTE BANCAIRE ──
    bank_answer = next((a for a in answers if a["formalization_key"] == "compte_bancaire"), None)
    if bank_answer and bank_answer["value"] in ("none", "personal"):
        bank_guide = guide.get("compte_bancaire", {})
        recs.append({
            "priority": 4,
            "step": "compte_bancaire",
            "title": "Ouvrez un compte pour votre activité",
            "title_fon": "Hùn compte nú azɔ̌ towe",
            "why": bank_guide.get("pourquoi", ""),
            "impact": "Historique bancaire = accès facilité au crédit",
            "effort": "Facile — dépôt initial dès 5 000 FCFA",
            "cost": bank_guide.get("cout", ""),
            "delay": bank_guide.get("delai", ""),
            "documents": bank_guide.get("documents_requis", []),
            "online": {},
            "options_bancaires": bank_guide.get("options", []),
            "tip": bank_guide.get("conseil", ""),
            "score_gain": "Améliore votre profil crédit"
        })

    # Trier par priorité
    recs.sort(key=lambda r: r["priority"])
    return recs


def _build_summary(score: int, formalization: dict) -> dict:
    """Résumé textuel du diagnostic."""
    done_count = sum(1 for v in formalization.values() if v == "done")
    pending_count = sum(1 for v in formalization.values() if v == "pending")
    total = len(formalization)

    if done_count == total:
        text = "Félicitations ! Votre entreprise est entièrement formalisée."
        text_fon = "A yé! Azɔ̌ towe ko ɖo alɔkpa ɖagbe mɛ bǐ."
    elif done_count >= 3:
        text = f"Vous avez complété {done_count} étapes sur {total}. Vous êtes sur la bonne voie !"
        text_fon = f"A ko wà afɔ {done_count} ɖo {total} mɛ. A ɖo ali ɖagbe jí!"
    elif done_count >= 1:
        text = f"Vous avez fait {done_count} étape(s). Continuez, chaque étape vous rapproche du crédit."
        text_fon = f"A ko wà afɔ {done_count}. Yì nukɔn, afɔ ɖokpo ɖokpo nɔ d'alɔ we."
    else:
        text = "Votre entreprise est encore informelle. Commencez par l'IFU, c'est gratuit et ça change tout."
        text_fon = "Azɔ̌ towe kpó ɖo ali nu. Bɛ̌ kpo IFU kpo, é vɛ́ nǔ ǎ bɔ é nɔ huzu nǔ lɛ bǐ."

    return {
        "text": text,
        "text_fon": text_fon,
        "steps_done": done_count,
        "steps_pending": pending_count,
        "steps_total": total
    }


# ─────────────────────────────────────────────
# CHECKLIST DE FORMALISATION
# ─────────────────────────────────────────────

def get_formalization_checklist(formalization_status: dict) -> list[dict]:
    """
    Retourne la checklist interactive de formalisation
    avec l'état actuel de chaque étape.
    """
    guide = _load_guide()

    steps = [
        {
            "id": "ifu",
            "order": 1,
            "name": guide["ifu"]["name"],
            "description": guide["ifu"]["description"],
            "status": formalization_status.get("ifu", "not_started"),
            "cost": guide["ifu"]["cout"],
            "delay": guide["ifu"]["delai"],
            "url": guide["ifu"]["demarche_en_ligne"]["url"],
            "locations_count": len(guide["ifu"]["demarche_physique"]),
            "required_for": ["Crédits PME", "Crédits bancaires", "Marchés publics"],
            "tip": guide["ifu"]["conseil"]
        },
        {
            "id": "rccm",
            "order": 2,
            "name": guide["rccm"]["name"],
            "description": guide["rccm"]["description"],
            "status": formalization_status.get("rccm", "not_started"),
            "cost": guide["rccm"]["cout"],
            "delay": guide["rccm"]["delai"],
            "url": guide["rccm"]["demarche_en_ligne"]["url"],
            "locations_count": len(guide["rccm"]["demarche_physique"]),
            "required_for": ["Compte bancaire pro", "Crédits bancaires", "Contrats officiels"],
            "tip": guide["rccm"]["conseil"]
        },
        {
            "id": "cnss",
            "order": 3,
            "name": guide["cnss"]["name"],
            "description": guide["cnss"]["description"],
            "status": formalization_status.get("cnss", "not_started"),
            "cost": guide["cnss"]["cout"],
            "delay": guide["cnss"]["delai"],
            "url": guide["cnss"]["demarche_en_ligne"]["url"],
            "locations_count": len(guide["cnss"]["demarche_physique"]),
            "required_for": ["Protection employés", "Crédibilité partenaires"],
            "tip": guide["cnss"]["conseil"]
        },
        {
            "id": "comptabilite",
            "order": 4,
            "name": "Comptabilité régulière",
            "description": "Enregistrer vos recettes et dépenses quotidiennement.",
            "status": formalization_status.get("comptabilite", "not_started"),
            "cost": "Gratuit avec MPME Connect",
            "delay": "Immédiat",
            "url": "",
            "locations_count": 0,
            "required_for": ["Score de maturité", "Demandes de crédit", "Gestion saine"],
            "tip": "2 minutes par transaction. Utilisez la saisie vocale si c'est plus facile."
        },
        {
            "id": "compte_bancaire",
            "order": 5,
            "name": "Compte bancaire professionnel",
            "description": "Séparer finances personnelles et professionnelles.",
            "status": formalization_status.get("compte_bancaire", "not_started"),
            "cost": "Dépôt initial 5 000 - 25 000 FCFA",
            "delay": "1 à 3 jours",
            "url": "",
            "locations_count": len(guide["compte_bancaire"].get("options", [])),
            "required_for": ["Historique bancaire", "Accès au crédit"],
            "tip": guide["compte_bancaire"]["conseil"]
        }
    ]

    return steps


def get_step_detail(step_id: str) -> dict:
    """
    Retourne le détail complet d'une étape de formalisation :
    documents, démarches en ligne et physiques, adresses, conseils.
    """
    guide = _load_guide()

    if step_id not in guide:
        return {"error": f"Étape '{step_id}' non trouvée"}

    return guide[step_id]
