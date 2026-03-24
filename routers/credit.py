"""
Endpoints Crédit — Simulation et comparaison des offres de crédit
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from services.credit_simulator import simulate_credit, simulate_score_impact

router = APIRouter()


class FormalizationStatus(BaseModel):
    ifu: str = "not_started"
    rccm: str = "not_started"
    cnss: str = "not_started"


class CreditSimulationRequest(BaseModel):
    score: float = Field(..., ge=0, le=100, description="Score de maturité actuel")
    formalization: FormalizationStatus
    montant_souhaite: int = Field(..., gt=0, description="Montant souhaité en FCFA")
    duree_mois: int = Field(12, ge=1, le=60, description="Durée en mois")

    class Config:
        json_schema_extra = {
            "example": {
                "score": 45,
                "formalization": {"ifu": "done", "rccm": "not_started", "cnss": "not_started"},
                "montant_souhaite": 2000000,
                "duree_mois": 12
            }
        }


class ScoreImpactRequest(BaseModel):
    current_score: float = Field(..., ge=0, le=100)
    formalization: FormalizationStatus
    montant_souhaite: int = Field(5000000, gt=0)

    class Config:
        json_schema_extra = {
            "example": {
                "current_score": 35,
                "formalization": {"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
                "montant_souhaite": 5000000
            }
        }


@router.post("/credit/simulate", summary="Simuler un crédit")
def credit_simulate(req: CreditSimulationRequest):
    """
    Simule les crédits accessibles selon le score et la formalisation.

    **Retourne pour chaque type de crédit accessible :**
    - Institutions disponibles (FECECAM, PADME, Ecobank, BOA...)
    - Mensualités min/max calculées
    - Coût total et intérêts
    - Garanties requises
    - Meilleure offre

    **Types de crédit :**
    - Microfinance (score ≥ 20) : 50K - 2M FCFA
    - PME (score ≥ 40 + IFU) : 500K - 10M FCFA
    - Bancaire (score ≥ 60 + IFU + RCCM) : 2M - 50M FCFA
    - Fonds Nationaux (score ≥ 70 + IFU + RCCM) : 1M - 20M FCFA
    """
    return simulate_credit(
        score=req.score,
        formalization=req.formalization.model_dump(),
        montant_souhaite=req.montant_souhaite,
        duree_mois=req.duree_mois,
    )


@router.post("/credit/impact", summary="Impact des actions sur les crédits")
def credit_impact(req: ScoreImpactRequest):
    """
    Montre l'impact de chaque action de formalisation sur les crédits débloqués.

    Exemple de réponse :
    - *"Si vous obtenez l'IFU → score +10 → Crédit PME débloqué"*
    - *"IFU + RCCM ensemble → score +20 → Crédit Bancaire débloqué"*

    Trilingue : français, fon, yoruba.
    """
    return simulate_score_impact(
        current_score=req.current_score,
        formalization=req.formalization.model_dump(),
        montant_souhaite=req.montant_souhaite,
    )
