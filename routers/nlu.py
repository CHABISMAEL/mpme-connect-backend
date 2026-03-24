"""
Endpoints NLU — Extraction d'entités comptables (français, fon, yoruba)
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from services.nlu import extract_entities

router = APIRouter()


class NLURequest(BaseModel):
    text: str = Field(..., min_length=1, description="Texte brut (saisie ou transcription vocale)")

    class Config:
        json_schema_extra = {
            "examples": [
                {"text": "j'ai vendu 3 sacs de riz à 5000 francs"},
                {"text": "un sa tomátì gò atɔ̀n 15000"},
                {"text": "mo tà ẹja àpò ẹ̀ta 10000"},
            ]
        }


@router.post("/nlu/extract", summary="Extraire les entités comptables d'un texte")
def nlu_extract(req: NLURequest):
    """
    Analyse un texte en **français**, **fon** ou **yoruba** et extrait :

    - **type** : vente / achat / inconnu
    - **amount** : montant en FCFA
    - **category** : alimentation, textile, transport, construction...
    - **product** : produit identifié (riz, poisson, ciment...)
    - **quantity** et **unit** : quantité et unité (3 sacs, 5 kilos...)
    - **confidence** : score de confiance (0-1)
    - **detected_language** : fr / fon / yoruba / mixed

    Idéal pour transformer une **transcription vocale Whisper** en transaction structurée.
    """
    return extract_entities(req.text)


@router.post("/nlu/transaction", summary="Texte → Transaction prête à enregistrer")
def nlu_to_transaction(req: NLURequest):
    """
    Comme `/nlu/extract` mais formate le résultat en **transaction prête à insérer** en base.

    Retourne un objet avec les champs attendus par le modèle Transaction :
    `type`, `amount`, `category`, `description`, `source`.

    Le frontend peut pré-remplir le formulaire de saisie avec ces données
    et demander confirmation à l'utilisateur.
    """
    entities = extract_entities(req.text)

    # Construire une description lisible
    parts = []
    if entities["quantity"] and entities["unit"]:
        parts.append(f"{entities['quantity']} {entities['unit']}")
    if entities["product"]:
        parts.append(entities["product"])
    description = " de ".join(parts) if parts else entities["raw_text"]

    return {
        "transaction": {
            "type": entities["type"],
            "amount": entities["amount"],
            "category": entities["category"],
            "description": description,
            "source": "voice" if entities["detected_language"] != "fr" else "text",
        },
        "entities": entities,
        "needs_confirmation": entities["confidence"] < 0.7,
        "confirmation_message": _build_confirmation(entities),
    }


def _build_confirmation(entities: dict) -> dict:
    """Message de confirmation dans la langue détectée."""
    amount_str = f"{entities['amount']:,} FCFA".replace(",", " ") if entities["amount"] else "?"
    tx_type = entities["type"]

    if entities["detected_language"] == "fon":
        if tx_type == "vente":
            msg = f"A sa nǔ {amount_str} à?"
        elif tx_type == "achat":
            msg = f"A xɔ nǔ {amount_str} à?"
        else:
            msg = f"Akwɛ̀ {amount_str} — vente alǒ achat?"
    elif entities["detected_language"] == "yoruba":
        if tx_type == "vente":
            msg = f"Ṣé o tà nǹkan {amount_str}?"
        elif tx_type == "achat":
            msg = f"Ṣé o rà nǹkan {amount_str}?"
        else:
            msg = f"Owó {amount_str} — tà tàbí rà?"
    else:
        if tx_type == "vente":
            msg = f"Vous avez vendu pour {amount_str} ?"
        elif tx_type == "achat":
            msg = f"Vous avez acheté pour {amount_str} ?"
        else:
            msg = f"Montant : {amount_str} — c'est une vente ou un achat ?"

    return {
        "text": msg,
        "language": entities["detected_language"],
        "options": [
            {"value": "confirm", "label": "Oui / Ɛ̌ / Bẹ́ẹ̀ ni"},
            {"value": "edit", "label": "Modifier / Ðyɔ / Ṣàtúnṣe"},
            {"value": "cancel", "label": "Annuler / Gbɛ́ / Fagilé"},
        ]
    }
