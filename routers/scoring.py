"""
Endpoints Scoring — Score de maturité MPME
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from services.scoring import calculate_score
from services.score_progression import simulate_progression

router = APIRouter()


# ─── Modèles request ───

class TransactionIn(BaseModel):
    id: str | None = None
    type: str = "autre"
    amount: float = 0
    category: str = "autre"
    date: str = ""

    class Config:
        json_schema_extra = {
            "example": {
                "type": "vente",
                "amount": 8000,
                "category": "textile",
                "date": "2026-03-20T10:30:00"
            }
        }


class UserProfile(BaseModel):
    sector_views: int = 0
    years_active: int = 0
    declared_revenue: float = 0
    has_bank_account: bool = False


class FormalizationStatus(BaseModel):
    ifu: str = "not_started"
    rccm: str = "not_started"
    cnss: str = "not_started"

    class Config:
        json_schema_extra = {
            "example": {
                "ifu": "done",
                "rccm": "pending",
                "cnss": "not_started"
            }
        }


class ScoreRequest(BaseModel):
    user: UserProfile
    transactions: list[TransactionIn] = []
    formalization: FormalizationStatus
    app_sessions: int = Field(0, ge=0, description="Sessions sur l'app (30 derniers jours)")

    class Config:
        json_schema_extra = {
            "example": {
                "user": {"sector_views": 5, "years_active": 3, "declared_revenue": 300000},
                "transactions": [
                    {"type": "vente", "amount": 8000, "category": "textile", "date": "2026-03-20T10:30:00"}
                ],
                "formalization": {"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
                "app_sessions": 20
            }
        }


# ─── Endpoints ───

@router.post("/scoring", summary="Calculer le score de maturité")
def compute_score(req: ScoreRequest):
    """
    Calcule le score de maturité d'une MPME sur 100 points.

    **6 dimensions :**
    - Qualité comptable (30 pts)
    - Formalisation (25 pts)
    - Connaissance secteur (15 pts)
    - Ancienneté (10 pts)
    - Cohérence financière (10 pts)
    - Engagement app (10 pts)

    **Retourne :** score total, niveau, détail par dimension, recommandations, crédits éligibles.
    """
    result = calculate_score(
        user=req.user.model_dump(),
        transactions=[t.model_dump() for t in req.transactions],
        formalization=req.formalization.model_dump(),
        app_sessions=req.app_sessions,
    )
    return result


@router.post("/scoring/progression", summary="Simuler la progression du score")
def score_progression(req: ScoreRequest):
    """
    Calcule le score actuel puis simule les gains possibles
    pour chaque action (IFU, RCCM, comptabilité...).

    Retourne un **parcours optimal en 3 étapes** avec gains estimés
    et crédits débloqués, en **français, fon et yoruba**.
    """
    score_result = calculate_score(
        user=req.user.model_dump(),
        transactions=[t.model_dump() for t in req.transactions],
        formalization=req.formalization.model_dump(),
        app_sessions=req.app_sessions,
    )

    progression = simulate_progression(
        current_details=score_result["details"],
        formalization=req.formalization.model_dump(),
    )

    return {
        "score": score_result,
        "progression": progression,
    }
