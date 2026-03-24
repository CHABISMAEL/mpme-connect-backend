"""
Endpoints SMS / USSD — Diagnostic en mode dégradé (sans app)
Intégration Africa's Talking pour le Bénin.
"""

from fastapi import APIRouter, Form, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from services.sms_diagnostic import parse_sms_diagnostic, generate_ussd_menu
from services.sms_gateway import (
    send_sms,
    format_ussd_response,
    get_ussd_session,
    update_ussd_session,
    clear_ussd_session,
)

router = APIRouter()


# ─────────────────────────────────────────────
# MODÈLES (pour l'API interne / Swagger)
# ─────────────────────────────────────────────

class SMSIncoming(BaseModel):
    text: str = Field(..., description="Contenu du SMS reçu")
    sender: str = Field("", description="Numéro de l'expéditeur (optionnel)")

    class Config:
        json_schema_extra = {
            "examples": [
                {"text": "DIAG", "sender": "+22997001234"},
                {"text": "DIAG 1 3 1 2 4", "sender": "+22997001234"},
            ]
        }


class USSDRequest(BaseModel):
    step: int = Field(0, ge=0, le=6, description="Étape USSD actuelle (0=menu, 1-5=questions, 6=résultat)")
    answers: list[int] = Field(default=[], description="Réponses accumulées (1-4 par question)")
    input: int | None = Field(None, description="Saisie utilisateur pour cette étape")

    class Config:
        json_schema_extra = {
            "example": {
                "step": 3,
                "answers": [1, 3],
                "input": 1
            }
        }


# ─────────────────────────────────────────────
# ENDPOINT INTERNE — Test via Swagger
# ─────────────────────────────────────────────

@router.post("/sms/diagnostic", summary="Diagnostic par SMS (test interne)")
def sms_diagnostic(req: SMSIncoming):
    """
    Traite un SMS et retourne la réponse. Pour tester via Swagger.

    **Formats acceptés :**
    - `DIAG` → Renvoie les 5 questions
    - `DIAG 1 3 1 2 4` → Diagnostic complet
    - `MPME 1 3 1 2 4` → Alias

    Pour la production, utiliser `/sms/webhook` (Africa's Talking).
    """
    result = parse_sms_diagnostic(req.text)

    # Envoyer le SMS de réponse si on a un numéro
    sms_sent = None
    if req.sender:
        result["sender"] = req.sender
        sms_sent = send_sms(req.sender, result["sms_response"])
        if result.get("sms_followup"):
            send_sms(req.sender, result["sms_followup"])

    result["sms_delivery"] = sms_sent
    return result


@router.post("/sms/ussd", summary="Menu USSD interactif (test interne)")
def ussd_menu(req: USSDRequest):
    """
    Navigation USSD étape par étape. Pour tester via Swagger.

    Pour la production, utiliser `/sms/ussd/callback` (Africa's Talking).
    """
    answers = list(req.answers)
    if req.input is not None and 1 <= req.step <= 5:
        answers.append(req.input)

    return generate_ussd_menu(step=req.step, answers=answers)


# ─────────────────────────────────────────────
# WEBHOOK SMS — Africa's Talking
# ─────────────────────────────────────────────

@router.post("/sms/webhook", summary="Webhook SMS Africa's Talking")
async def sms_webhook(
    request: Request,
    from_: str = Form(None, alias="from"),
    text: str = Form(None),
    to: str = Form(None),
    date: str = Form(None),
    id: str = Form(None),
):
    """
    **Webhook pour recevoir les SMS entrants depuis Africa's Talking.**

    Africa's Talking envoie un POST avec les champs :
    - `from` : numéro de l'expéditeur (+229XXXXXXXX)
    - `to` : shortcode/numéro du service
    - `text` : contenu du SMS
    - `date` : date de réception
    - `id` : identifiant du message

    **Config Africa's Talking :**
    Dans votre dashboard → SMS → Incoming Messages → Callback URL :
    `https://votre-domaine.com/api/v1/sms/webhook`

    Le service traite le SMS et renvoie automatiquement la réponse par SMS.
    """
    # Fallback si les Form fields ne marchent pas (content-type différent)
    if not text or not from_:
        body = await request.form()
        text = text or body.get("text", "")
        from_ = from_ or body.get("from", "")

    if not text:
        return {"status": "ignored", "reason": "no text"}

    # Traiter le diagnostic
    result = parse_sms_diagnostic(text)

    # Envoyer la réponse par SMS
    if from_:
        sms_result = send_sms(from_, result["sms_response"])

        # Envoyer le SMS de suivi si disponible
        if result.get("sms_followup"):
            send_sms(from_, result["sms_followup"])

        return {
            "status": "processed",
            "sender": from_,
            "diagnostic_type": result["type"],
            "sms_sent": sms_result.get("status"),
        }

    return {"status": "processed", "diagnostic_type": result["type"]}


# ─────────────────────────────────────────────
# CALLBACK USSD — Africa's Talking
# ─────────────────────────────────────────────

@router.post("/sms/ussd/callback", response_class=PlainTextResponse,
             summary="Callback USSD Africa's Talking")
async def ussd_callback(
    request: Request,
    sessionId: str = Form(None),
    phoneNumber: str = Form(None),
    networkCode: str = Form(None),
    serviceCode: str = Form(None),
    text: str = Form(""),
):
    """
    **Callback USSD pour Africa's Talking.**

    Africa's Talking envoie un POST à chaque interaction USSD :
    - `sessionId` : identifiant unique de la session
    - `phoneNumber` : numéro de l'utilisateur
    - `serviceCode` : code USSD (ex: *384*1234#)
    - `text` : saisies cumulées séparées par `*` (ex: "1*3*1*2*4")

    **Config Africa's Talking :**
    Dashboard → USSD → Create Channel → Callback URL :
    `https://votre-domaine.com/api/v1/sms/ussd/callback`

    **Réponse :** texte brut préfixé par `CON ` (continuer) ou `END ` (terminer).
    """
    # Fallback
    if not sessionId:
        body = await request.form()
        sessionId = sessionId or body.get("sessionId", "unknown")
        phoneNumber = phoneNumber or body.get("phoneNumber", "")
        text = text or body.get("text", "")

    # Parser les saisies USSD (format: "1*3*1*2*4")
    inputs = [int(x) for x in text.split("*") if x.isdigit()] if text else []

    # Déterminer l'étape en fonction du nombre de saisies
    # 0 input = menu, 1 input = après choix menu, 2+ = questions
    if not inputs:
        # Première interaction — menu principal
        menu = generate_ussd_menu(step=0)
        return format_ussd_response(menu["text"], is_end=False)

    if len(inputs) == 1 and inputs[0] == 1:
        # Choix "1. Diagnostic" dans le menu
        q1 = generate_ussd_menu(step=1, answers=[])
        return format_ussd_response(q1["text"], is_end=False)

    if len(inputs) == 1 and inputs[0] == 3:
        # Choix "3. Aide"
        return format_ussd_response(
            "MPME Connect vous aide a formaliser votre entreprise.\n"
            "Composez *384*1234# et choisissez 1 pour le diagnostic.\n"
            "SMS: envoyez DIAG au 1234.",
            is_end=True,
        )

    # Questions du diagnostic (inputs[0] = choix menu, inputs[1:] = réponses)
    answers = inputs[1:]  # On retire le choix du menu
    step = len(answers) + 1  # +1 car on est à la question suivante

    if len(answers) < 5:
        # Encore des questions
        result = generate_ussd_menu(step=step, answers=answers)
        return format_ussd_response(result["text"], is_end=False)
    else:
        # 5 réponses → résultat final
        result = generate_ussd_menu(step=6, answers=answers[:5])
        clear_ussd_session(sessionId)
        return format_ussd_response(result["text"], is_end=True)
