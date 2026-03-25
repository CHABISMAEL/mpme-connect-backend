"""
MPME Connect — API Backend (FastAPI)
=====================================
Point d'entrée de l'API. Lance avec :
    uvicorn main:app --reload --port 8000
Ou :
    python main.py
"""

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import scoring, diagnostic, nlu, credit, offers, sms, admin

app = FastAPI(
    title="MPME Connect API",
    description="API de services pour l'accompagnement des MPME au Bénin — Scoring, Diagnostic, NLU, Crédit, SMS/USSD",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — autoriser le frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En prod : restreindre aux domaines front
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enregistrer les routeurs
app.include_router(scoring.router, prefix="/api/v1", tags=["Scoring"])
app.include_router(diagnostic.router, prefix="/api/v1", tags=["Diagnostic"])
app.include_router(nlu.router, prefix="/api/v1", tags=["NLU"])
app.include_router(credit.router, prefix="/api/v1", tags=["Crédit — Simulateur"])
app.include_router(offers.router, prefix="/api/v1", tags=["Crédit — Place de Marché (P3)"])
app.include_router(sms.router, prefix="/api/v1", tags=["SMS / USSD"])
app.include_router(admin.router, prefix="/api/v1", tags=["Admin — Temps Réel"])


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "MPME Connect API",
        "version": "2.0.0",
        "status": "ok",
        "docs": "/docs",
        "endpoints": {
            "scoring": "/api/v1/scoring",
            "diagnostic": "/api/v1/diagnostic",
            "nlu": "/api/v1/nlu",
            "credit": "/api/v1/credit",
            "offers": "/api/v1/offers",
            "sms": "/api/v1/sms",
            "admin": "/api/v1/admin",
        }
    }


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
