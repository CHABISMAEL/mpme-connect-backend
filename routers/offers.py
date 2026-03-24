"""
Endpoints P3 — Place de Marché de Crédit
Catalogue, matching, détail des offres.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional

from services.marketplace import get_all_offers, get_offer_detail, match_offers

router = APIRouter()


# ─── Modèles ───

class FormalizationStatus(BaseModel):
    ifu: str = "not_started"
    rccm: str = "not_started"
    cnss: str = "not_started"


class UserProfile(BaseModel):
    years_active: int = 0
    sector: str = "autre"
    age: int | None = None
    gender: str | None = None
    has_bank_account: bool = False


class MatchRequest(BaseModel):
    score: float = Field(..., ge=0, le=100, description="Score de maturité")
    formalization: FormalizationStatus
    user_profile: UserProfile = UserProfile()
    montant_souhaite: int | None = Field(None, gt=0, description="Montant souhaité en FCFA")
    duree_mois: int | None = Field(None, ge=1, le=60, description="Durée souhaitée en mois")

    class Config:
        json_schema_extra = {
            "example": {
                "score": 42,
                "formalization": {"ifu": "done", "rccm": "not_started", "cnss": "not_started"},
                "user_profile": {"years_active": 2, "sector": "textile", "has_bank_account": False},
                "montant_souhaite": 1000000,
                "duree_mois": 12
            }
        }


# ─── Endpoints ───

@router.get("/offers", summary="Catalogue des offres de crédit")
def list_offers(
    type: Optional[str] = Query(None, description="Filtrer par type : microfinance, credit_pme, credit_bancaire, fonds_nationaux"),
    institution: Optional[str] = Query(None, description="Filtrer par institution : FECECAM, PADME, Ecobank, etc."),
):
    """
    Retourne le **catalogue complet** des offres de crédit disponibles au Bénin.

    **9 offres** de 7 institutions : FECECAM, PADME, Ecobank, BOA, Coris Bank, FNM, FNPEEJ.

    Filtrable par `type` et `institution`.
    Chaque offre contient : montant, taux, durée, garantie, avantages, tags.
    """
    return get_all_offers(type_filter=type, institution_filter=institution)


@router.get("/offers/{offer_id}", summary="Détail d'une offre")
def offer_detail(offer_id: str):
    """
    Retourne le **détail complet** d'une offre de crédit :
    - Conditions (montant, taux, durée, garanties)
    - Documents requis
    - Processus étape par étape
    - Contact et agences de l'institution
    - Avantages

    **offer_id** : `fececam_micro`, `fececam_individuel`, `padme_express`, `padme_pme`,
    `ecobank_xpress`, `boa_entreprendre`, `coris_pme`, `fnm_micro`, `fnpeej_jeunes`
    """
    result = get_offer_detail(offer_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Offre '{offer_id}' non trouvée")
    return result


@router.post("/offers/match", summary="Matching profil MPME → offres compatibles")
def match(req: MatchRequest):
    """
    **Matching intelligent** entre le profil de la MPME et les offres disponibles.

    Retourne 3 listes :
    - **compatible** : offres accessibles avec le profil actuel (badge vert/bleu)
    - **almost_compatible** : offres presque accessibles, avec actions pour débloquer (badge jaune)
    - **not_compatible** : offres non accessibles (badge rouge)

    Chaque offre a un **badge de compatibilité** (trilingue FR/Fon/Yoruba) :
    - 🟢 **Parfaitement adapté** (score ≥ 90%)
    - 🔵 **Compatible** (éligible)
    - 🟡 **Presque éligible** (60-99%)
    - 🔴 **Non éligible** (< 60%)

    Si `montant_souhaite` est fourni, chaque offre compatible inclut une **simulation**
    avec mensualités min/max.
    """
    return match_offers(
        score=req.score,
        formalization=req.formalization.model_dump(),
        user_profile=req.user_profile.model_dump(),
        montant_souhaite=req.montant_souhaite,
        duree_mois=req.duree_mois,
    )
