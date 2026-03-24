"""
Endpoints Diagnostic — Quiz de formalisation + Checklist + Guide
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.diagnostic import (
    get_quiz,
    evaluate_quiz,
    get_formalization_checklist,
    get_step_detail,
)

router = APIRouter()


# ─── Modèles ───

class QuizAnswers(BaseModel):
    q1_ifu: str = "not_started"
    q2_rccm: str = "not_started"
    q3_cnss: str = "not_started"
    q4_comptabilite: str = "none"
    q5_compte_bancaire: str = "none"

    class Config:
        json_schema_extra = {
            "example": {
                "q1_ifu": "done",
                "q2_rccm": "pending",
                "q3_cnss": "not_started",
                "q4_comptabilite": "notebook",
                "q5_compte_bancaire": "mobile_money"
            }
        }


class FormalizationStatus(BaseModel):
    ifu: str = "not_started"
    rccm: str = "not_started"
    cnss: str = "not_started"
    comptabilite: str = "not_started"
    compte_bancaire: str = "not_started"


# ─── Endpoints ───

@router.get("/diagnostic/quiz", summary="Obtenir les questions du quiz")
def quiz_questions():
    """
    Retourne les **5 questions** du diagnostic de formalisation.

    Chaque question contient :
    - Texte en **français** et **fon**
    - 4 options avec points associés
    - Clé de formalisation correspondante

    Le frontend affiche ces questions et envoie les réponses à `POST /diagnostic/quiz`.
    """
    return get_quiz()


@router.post("/diagnostic/quiz", summary="Évaluer les réponses du quiz")
def quiz_evaluate(answers: QuizAnswers):
    """
    Évalue les réponses et retourne :
    - **Score** en pourcentage
    - **Niveau** (Informel → Formalisé) avec message en français et fon
    - **État de formalisation** par étape
    - **Recommandations** priorisées avec liens, adresses, coûts et délais réels au Bénin
    - **Prochaine étape** prioritaire avec lien direct
    """
    return evaluate_quiz(answers.model_dump())


@router.post("/diagnostic/checklist", summary="Obtenir la checklist de formalisation")
def checklist(status: FormalizationStatus):
    """
    Retourne les **5 étapes** de formalisation avec leur état actuel :
    IFU, RCCM, CNSS, Comptabilité, Compte bancaire.

    Chaque étape contient : coût, délai, URL, nombre de lieux physiques.
    """
    return get_formalization_checklist(status.model_dump())


@router.get("/diagnostic/step/{step_id}", summary="Détail d'une étape de formalisation")
def step_detail(step_id: str):
    """
    Retourne le **guide complet** d'une étape :
    - Documents requis
    - Démarche en ligne (URL + instructions)
    - Démarches physiques (adresses, téléphones, horaires à Cotonou, Porto-Novo, Parakou)
    - Coût et délai
    - Conseil pratique

    **step_id** : `ifu`, `rccm`, `cnss`, `comptabilite`, `compte_bancaire`
    """
    result = get_step_detail(step_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result
