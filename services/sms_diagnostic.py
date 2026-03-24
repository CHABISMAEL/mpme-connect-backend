"""
MPME Connect — Diagnostic par SMS/USSD (Mode Dégradé)
======================================================
Version texte du diagnostic de formalisation, utilisable
via SMS ou USSD sans app mobile ni connexion internet.

Format : l'utilisateur envoie un SMS avec ses réponses,
le système répond avec son score + prochaine étape.
"""

from services.diagnostic import evaluate_quiz


# Format SMS entrant : "DIAG 1 3 1 2 4"
# Chaque chiffre = numéro de l'option choisie (1-4)
# Question 1: IFU, Question 2: RCCM, Question 3: CNSS,
# Question 4: Comptabilité, Question 5: Compte bancaire

QUESTION_OPTIONS_MAP = {
    "q1_ifu": ["done", "pending", "not_started", "unknown"],
    "q2_rccm": ["done", "pending", "not_started", "unknown"],
    "q3_cnss": ["done", "pending", "not_started", "no_employees"],
    "q4_comptabilite": ["app_or_software", "notebook", "memory", "none"],
    "q5_compte_bancaire": ["bank_account", "mobile_money", "personal", "none"],
}

SMS_QUESTIONS = [
    "Q1- IFU?\n1=Oui\n2=En cours\n3=Non\n4=Je ne sais pas",
    "Q2- RCCM?\n1=Oui\n2=En cours\n3=Non\n4=Je ne sais pas",
    "Q3- CNSS?\n1=Oui\n2=En cours\n3=Non\n4=Pas d'employes",
    "Q4- Comptabilite?\n1=App\n2=Cahier\n3=Memoire\n4=Rien",
    "Q5- Compte bancaire?\n1=Compte pro\n2=Mobile Money\n3=Perso\n4=Especes",
]

SMS_QUESTIONS_FON = [
    "Q1- IFU?\n1=En\n2=Edo wiwamɛ\n3=Eǒ\n4=Un tuun ǎ",
    "Q2- RCCM?\n1=En\n2=Edo wiwamɛ\n3=Eǒ\n4=Un tuun ǎ",
    "Q3- CNSS?\n1=En\n2=Edo wiwamɛ\n3=Eǒ\n4=Ma ɖo azɔwatɔ ǎ",
    "Q4- Akwɛ wlanwlan?\n1=App\n2=Kaye\n3=Ta mɛ\n4=Nǔɖe ǎ",
    "Q5- Compte bancaire?\n1=Compte pro\n2=Mobile Money\n3=Ce mɛ tɔn\n4=Cash",
]


def parse_sms_diagnostic(sms_text: str) -> dict:
    """
    Parse un SMS de diagnostic et retourne le résultat.

    Formats acceptés :
        "DIAG 1 3 1 2 4"     → réponses complètes
        "DIAG"                → renvoie les questions
        "DIAG 1"             → réponse partielle (1 question)
        "MPME 1 3 1 2 4"     → alias

    Returns:
        dict avec type (questions|result|error), contenu SMS, et données structurées
    """
    text = sms_text.strip().upper()

    # Détecter le préfixe
    prefix = None
    for p in ("DIAG", "MPME", "SCORE", "FORMALISATION"):
        if text.startswith(p):
            prefix = p
            text = text[len(p):].strip()
            break

    if prefix is None:
        return {
            "type": "error",
            "sms_response": "Envoyez DIAG pour commencer votre diagnostic de formalisation MPME Connect.",
            "sms_response_fon": "Sɛ́ DIAG bo bɛ diagnostic formalisation MPME Connect towe.",
        }

    # Pas de réponses → envoyer les questions
    if not text:
        return _send_questions()

    # Parser les réponses
    parts = text.split()
    answers_raw = []
    for p in parts:
        if p.isdigit() and 1 <= int(p) <= 4:
            answers_raw.append(int(p))

    if len(answers_raw) < 5:
        return _send_questions(partial=answers_raw)

    # Convertir en format quiz
    question_ids = list(QUESTION_OPTIONS_MAP.keys())
    answers = {}
    for i, qid in enumerate(question_ids):
        option_index = answers_raw[i] - 1  # 1-indexed → 0-indexed
        answers[qid] = QUESTION_OPTIONS_MAP[qid][option_index]

    # Évaluer
    result = evaluate_quiz(answers)

    # Formater la réponse SMS (160 caractères max par SMS)
    sms_parts = _format_sms_result(result)

    return {
        "type": "result",
        "sms_response": sms_parts["main"],
        "sms_response_fon": sms_parts["main_fon"],
        "sms_followup": sms_parts.get("followup"),
        "full_result": result,
    }


def generate_ussd_menu(step: int = 0, answers: list = None) -> dict:
    """
    Génère un menu USSD étape par étape.

    USSD flow: *123# → Menu principal → Question 1 → ... → Question 5 → Résultat

    Args:
        step: étape actuelle (0 = menu, 1-5 = questions, 6 = résultat)
        answers: réponses accumulées

    Returns:
        dict avec le texte USSD à afficher et le prochain état
    """
    if answers is None:
        answers = []

    if step == 0:
        return {
            "text": "MPME Connect\n1. Diagnostic formalisation\n2. Mon score\n3. Aide",
            "text_fon": "MPME Connect\n1. Diagnostic\n2. Score ce\n3. Alɔdo",
            "expects_input": True,
            "next_step": 1,
        }

    if 1 <= step <= 5:
        q_index = step - 1
        return {
            "text": SMS_QUESTIONS[q_index],
            "text_fon": SMS_QUESTIONS_FON[q_index],
            "expects_input": True,
            "next_step": step + 1,
            "current_answers": answers,
        }

    if step == 6 and len(answers) == 5:
        # Évaluer
        question_ids = list(QUESTION_OPTIONS_MAP.keys())
        quiz_answers = {}
        for i, qid in enumerate(question_ids):
            option_index = min(answers[i] - 1, 3)
            quiz_answers[qid] = QUESTION_OPTIONS_MAP[qid][option_index]

        result = evaluate_quiz(quiz_answers)
        sms_parts = _format_sms_result(result)

        return {
            "text": sms_parts["main"],
            "text_fon": sms_parts["main_fon"],
            "expects_input": False,
            "full_result": result,
        }

    return {
        "text": "Erreur. Envoyez DIAG pour recommencer.",
        "expects_input": False,
    }


# ─────────────────────────────────────────────
# FORMATAGE SMS
# ─────────────────────────────────────────────

def _send_questions(partial: list = None) -> dict:
    """Envoie les questions du diagnostic par SMS."""
    if partial and len(partial) < 5:
        remaining = 5 - len(partial)
        next_q = SMS_QUESTIONS[len(partial)]
        return {
            "type": "partial",
            "sms_response": f"Recu {len(partial)}/5. {next_q}\nOu envoyez DIAG suivi de vos 5 reponses (ex: DIAG 1 3 1 2 4)",
            "sms_response_fon": f"Yí {len(partial)}/5. Sɛ́ DIAG kpo xósin 5 towe lɛ kpo.",
            "answers_so_far": partial,
        }

    all_questions = "\n".join(SMS_QUESTIONS)
    return {
        "type": "questions",
        "sms_response": f"DIAGNOSTIC MPME Connect\n{all_questions}\nRepondez: DIAG 1 3 1 2 4",
        "sms_response_fon": "Sɛ́ DIAG kpo xósin towe 5 lɛ kpo. Kpɔ́ndɔwé: DIAG 1 3 1 2 4",
    }


def _format_sms_result(result: dict) -> dict:
    """Formate le résultat du diagnostic en SMS (court)."""
    score = result["score"]
    level = result["level"]["name"]
    next_step = result.get("next_step")

    # SMS principal (max ~160 caractères)
    main = f"MPME Connect - Score: {score}%\nNiveau: {level}\n"

    if next_step:
        main += f"Prochaine etape: {next_step['title']}\n"
        if next_step.get("online", {}).get("url"):
            main += f"Lien: {next_step['online']['url']}"

    main_fon = f"MPME Connect - Score: {score}%\nAyi: {level}\n"
    if next_step:
        main_fon += f"Afɔ e bɔ é: {next_step.get('title_fon', next_step['title'])}"

    # SMS de suivi (détails)
    followup = None
    if len(result.get("recommendations", [])) > 1:
        recs = result["recommendations"][:3]
        followup = "Vos prochaines etapes:\n"
        for i, r in enumerate(recs, 1):
            followup += f"{i}. {r['title']}"
            if r.get("cost"):
                followup += f" ({r['cost']})"
            followup += "\n"

    return {
        "main": main.strip(),
        "main_fon": main_fon.strip(),
        "followup": followup.strip() if followup else None,
    }
