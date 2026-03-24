"""
MPME Connect — Moteur de Scoring de Maturité
=============================================
Score sur 100 points répartis en 6 dimensions :
  - Qualité comptable   : 30 pts
  - Formalisation        : 25 pts
  - Connaissance secteur : 15 pts
  - Ancienneté           : 10 pts
  - Cohérence financière : 10 pts
  - Engagement app       : 10 pts

Le score détermine l'éligibilité aux offres de crédit.
"""

from datetime import datetime, timedelta
from typing import Optional


def calculate_score(
    user: dict,
    transactions: list[dict],
    formalization: dict,
    app_sessions: int = 0
) -> dict:
    """
    Calcule le score de maturité d'une MPME.

    Args:
        user: dict avec clés {ifu_status, rccm_status, cnss_status,
              sector_views, years_active, declared_revenue, has_bank_account}
        transactions: liste de dicts {id, type, amount, category, date, ...}
        formalization: dict {ifu: 'done'|'pending'|'not_started',
                            rccm: ..., cnss: ..., comptabilite: ..., compte_bancaire: ...}
        app_sessions: nombre de sessions sur l'app (30 derniers jours)

    Returns:
        dict avec score total, détail par dimension, niveau, recommandations
    """
    details = {}

    # ─── 1. QUALITÉ COMPTABLE (30 pts) ───
    accounting_score = _score_accounting(transactions)
    details["comptabilite"] = accounting_score

    # ─── 2. FORMALISATION (25 pts) ───
    formal_score = _score_formalization(formalization)
    details["formalisation"] = formal_score

    # ─── 3. CONNAISSANCE SECTORIELLE (15 pts) ───
    sector_views = user.get("sector_views", 0)
    sector_score = min(sector_views / 20, 1.0) * 15
    details["secteur"] = {
        "score": round(sector_score, 1),
        "max": 15,
        "detail": f"{sector_views} consultations sectorielles"
    }

    # ─── 4. ANCIENNETÉ (10 pts) ───
    years_active = user.get("years_active", 0)
    anciennete_score = min(years_active * 2, 10)
    details["anciennete"] = {
        "score": round(anciennete_score, 1),
        "max": 10,
        "detail": f"{years_active} an(s) d'activité"
    }

    # ─── 5. COHÉRENCE FINANCIÈRE (10 pts) ───
    coherence_score = _score_coherence(user, transactions)
    details["coherence"] = coherence_score

    # ─── 6. ENGAGEMENT APP (10 pts) ───
    engagement_score = min(app_sessions / 30, 1.0) * 10
    details["engagement"] = {
        "score": round(engagement_score, 1),
        "max": 10,
        "detail": f"{app_sessions} sessions (30 derniers jours)"
    }

    # ─── TOTAL ───
    total = sum(d["score"] for d in details.values())
    total = round(min(total, 100), 1)

    level = _get_level(total)
    recommendations = _get_recommendations(details, formalization)

    return {
        "total_score": total,
        "level": level,
        "details": details,
        "recommendations": recommendations,
        "calculated_at": datetime.utcnow().isoformat(),
        "eligible_credit_types": _get_eligible_credits(total, formalization)
    }


# ─────────────────────────────────────────────
# SOUS-FONCTIONS DE SCORING
# ─────────────────────────────────────────────

def _score_accounting(transactions: list[dict]) -> dict:
    """Qualité comptable sur 30 points."""
    now = datetime.utcnow()
    last_30 = now - timedelta(days=30)
    last_180 = now - timedelta(days=180)

    recent_tx = [
        t for t in transactions
        if _parse_date(t.get("date")) and _parse_date(t["date"]) > last_30
    ]
    all_tx_6m = [
        t for t in transactions
        if _parse_date(t.get("date")) and _parse_date(t["date"]) > last_180
    ]

    # Régularité : transactions régulières sur 30 jours (15 pts)
    regularity = min(len(recent_tx) / 10, 1.0) * 15

    # Complétude : diversité des catégories utilisées (10 pts)
    categories = set(t.get("category", "autre") for t in recent_tx)
    completeness = min(len(categories) / 5, 1.0) * 10

    # Durée d'utilisation : mois actifs sur 6 mois (5 pts)
    active_months = set()
    for t in all_tx_6m:
        d = _parse_date(t["date"])
        if d:
            active_months.add((d.year, d.month))
    duration = min(len(active_months) / 6, 1.0) * 5

    total = round(regularity + completeness + duration, 1)

    return {
        "score": total,
        "max": 30,
        "detail": f"{len(recent_tx)} tx ce mois, {len(categories)} catégories, {len(active_months)} mois actifs",
        "sub": {
            "regularite": round(regularity, 1),
            "completude": round(completeness, 1),
            "duree": round(duration, 1)
        }
    }


def _score_formalization(formalization: dict) -> dict:
    """Formalisation sur 25 points."""
    score = 0
    steps = []

    # IFU (10 pts)
    ifu = formalization.get("ifu", "not_started")
    if ifu == "done":
        score += 10
        steps.append("IFU ✓")
    elif ifu == "pending":
        score += 3
        steps.append("IFU en cours")
    else:
        steps.append("IFU ✗")

    # RCCM (10 pts)
    rccm = formalization.get("rccm", "not_started")
    if rccm == "done":
        score += 10
        steps.append("RCCM ✓")
    elif rccm == "pending":
        score += 3
        steps.append("RCCM en cours")
    else:
        steps.append("RCCM ✗")

    # CNSS (5 pts)
    cnss = formalization.get("cnss", "not_started")
    if cnss == "done":
        score += 5
        steps.append("CNSS ✓")
    elif cnss == "pending":
        score += 2
        steps.append("CNSS en cours")
    else:
        steps.append("CNSS ✗")

    return {
        "score": score,
        "max": 25,
        "detail": " | ".join(steps),
        "sub": {
            "ifu": 10 if ifu == "done" else (3 if ifu == "pending" else 0),
            "rccm": 10 if rccm == "done" else (3 if rccm == "pending" else 0),
            "cnss": 5 if cnss == "done" else (2 if cnss == "pending" else 0),
        }
    }


def _score_coherence(user: dict, transactions: list[dict]) -> dict:
    """Cohérence financière sur 10 points."""
    declared = user.get("declared_revenue", 0)
    if declared <= 0:
        return {"score": 0, "max": 10, "detail": "Revenu non déclaré"}

    # Calculer le CA réel à partir des transactions de vente
    actual = sum(
        t.get("amount", 0) for t in transactions
        if t.get("type") == "vente"
        and _parse_date(t.get("date"))
        and _parse_date(t["date"]) > datetime.utcnow() - timedelta(days=30)
    )

    if declared == 0 and actual == 0:
        gap = 0
    else:
        gap = abs(declared - actual) / max(declared, 1)

    if gap < 0.2:
        score = 10
        detail = f"Écart < 20% (déclaré: {declared}, réel: {actual})"
    elif gap < 0.5:
        score = 5
        detail = f"Écart 20-50% (déclaré: {declared}, réel: {actual})"
    else:
        score = 0
        detail = f"Écart > 50% (déclaré: {declared}, réel: {actual})"

    return {"score": score, "max": 10, "detail": detail}


# ─────────────────────────────────────────────
# NIVEAUX ET RECOMMANDATIONS
# ─────────────────────────────────────────────

def _get_level(score: float) -> dict:
    """Détermine le niveau de maturité."""
    if score >= 80:
        return {
            "name": "Mature",
            "color": "green",
            "description": "Votre entreprise est bien structurée. Vous êtes éligible aux crédits bancaires."
        }
    elif score >= 60:
        return {
            "name": "En progression",
            "color": "blue",
            "description": "Vous progressez bien. Quelques étapes de formalisation vous ouvriront plus d'opportunités."
        }
    elif score >= 40:
        return {
            "name": "Intermédiaire",
            "color": "yellow",
            "description": "Vous avez les bases. La formalisation et la régularité comptable boosteront votre score."
        }
    elif score >= 20:
        return {
            "name": "Débutant",
            "color": "orange",
            "description": "C'est un bon début. Concentrez-vous sur la saisie quotidienne et l'obtention de l'IFU."
        }
    else:
        return {
            "name": "Non évalué",
            "color": "red",
            "description": "Commencez par enregistrer vos transactions quotidiennes pour construire votre profil."
        }


def _get_recommendations(details: dict, formalization: dict) -> list[dict]:
    """Génère des recommandations priorisées selon les faiblesses."""
    recs = []

    # Formalisation — les plus gros gains de score
    if formalization.get("ifu") != "done":
        recs.append({
            "priority": 1,
            "category": "formalisation",
            "step": "ifu",
            "title": "Obtenez votre IFU",
            "description": "L'IFU vous rapporte 10 points de score et vous ouvre l'accès aux crédits formels.",
            "action": "Rendez-vous sur ifu.impots.bj ou au Centre des Impôts le plus proche. C'est gratuit et prend 24-72h.",
            "impact": "+10 pts",
            "effort": "Facile"
        })

    if formalization.get("rccm") != "done":
        recs.append({
            "priority": 2,
            "category": "formalisation",
            "step": "rccm",
            "title": "Immatriculez votre entreprise (RCCM)",
            "description": "Le RCCM prouve l'existence légale de votre entreprise et vaut 10 points.",
            "action": "Rendez-vous sur monentreprise.bj ou au guichet unique APIEx. Coût : 15 000 à 50 000 FCFA.",
            "impact": "+10 pts",
            "effort": "Moyen"
        })

    if formalization.get("cnss") != "done":
        recs.append({
            "priority": 3,
            "category": "formalisation",
            "step": "cnss",
            "title": "Inscrivez-vous à la CNSS",
            "description": "Obligatoire si vous avez des employés. Vaut 5 points supplémentaires.",
            "action": "Déposez votre dossier à l'agence CNSS la plus proche. Inscription gratuite.",
            "impact": "+5 pts",
            "effort": "Moyen"
        })

    # Comptabilité
    compta = details.get("comptabilite", {})
    if compta.get("score", 0) < 20:
        recs.append({
            "priority": 1 if not recs else 2,
            "category": "comptabilite",
            "step": "saisie_quotidienne",
            "title": "Enregistrez vos transactions chaque jour",
            "description": "Notez chaque vente et chaque achat. C'est la base de votre score comptable (30 pts).",
            "action": "Utilisez le module Comptabilité de l'app. 2 minutes par transaction, même vocalement.",
            "impact": "+15 à +30 pts",
            "effort": "Facile (quotidien)"
        })

    # Cohérence
    coherence = details.get("coherence", {})
    if coherence.get("score", 0) < 5:
        recs.append({
            "priority": 3,
            "category": "coherence",
            "step": "declaration_revenue",
            "title": "Mettez à jour votre chiffre d'affaires déclaré",
            "description": "L'écart entre votre CA déclaré et réel est trop important.",
            "action": "Allez dans Profil et mettez à jour votre revenu mensuel estimé.",
            "impact": "+5 à +10 pts",
            "effort": "Facile"
        })

    # Engagement
    engagement = details.get("engagement", {})
    if engagement.get("score", 0) < 5:
        recs.append({
            "priority": 4,
            "category": "engagement",
            "step": "utilisation_reguliere",
            "title": "Utilisez l'app régulièrement",
            "description": "Votre engagement montre votre sérieux aux institutions financières.",
            "action": "Ouvrez l'app au moins 1 fois par jour pour enregistrer vos transactions.",
            "impact": "+5 à +10 pts",
            "effort": "Facile"
        })

    # Trier par priorité
    recs.sort(key=lambda r: r["priority"])
    return recs


def _get_eligible_credits(score: float, formalization: dict) -> list[dict]:
    """Détermine les types de crédit accessibles selon le score."""
    eligible = []

    # Microfinance accessible dès score 20
    if score >= 20:
        eligible.append({
            "type": "microfinance",
            "institutions": ["FECECAM", "PADME", "FINADEV"],
            "montant_range": "50 000 - 2 000 000 FCFA",
            "condition": "Score minimum atteint",
            "requires_ifu": False
        })

    # Crédit PME accessible dès score 40 + IFU
    if score >= 40 and formalization.get("ifu") == "done":
        eligible.append({
            "type": "credit_pme",
            "institutions": ["PADME", "FECECAM", "Ecobank Xpress"],
            "montant_range": "500 000 - 10 000 000 FCFA",
            "condition": "Score ≥ 40 + IFU",
            "requires_ifu": True
        })

    # Crédit bancaire accessible dès score 60 + IFU + RCCM
    if (
        score >= 60
        and formalization.get("ifu") == "done"
        and formalization.get("rccm") == "done"
    ):
        eligible.append({
            "type": "credit_bancaire",
            "institutions": ["Ecobank", "BOA", "Coris Bank", "BGFI"],
            "montant_range": "2 000 000 - 50 000 000 FCFA",
            "condition": "Score ≥ 60 + IFU + RCCM",
            "requires_ifu": True
        })

    # Fonds nationaux dès score 70 + IFU + RCCM
    if (
        score >= 70
        and formalization.get("ifu") == "done"
        and formalization.get("rccm") == "done"
    ):
        eligible.append({
            "type": "fonds_nationaux",
            "institutions": ["FNM (Fonds National de la Microfinance)", "FNPEEJ"],
            "montant_range": "1 000 000 - 20 000 000 FCFA",
            "condition": "Score ≥ 70 + IFU + RCCM",
            "requires_ifu": True
        })

    return eligible


# ─────────────────────────────────────────────
# UTILITAIRES
# ─────────────────────────────────────────────

def _parse_date(date_str) -> Optional[datetime]:
    """Parse une date string en datetime."""
    if isinstance(date_str, datetime):
        return date_str
    if not date_str:
        return None
    date_s = str(date_str)
    # Couper les microsecondes et le timezone si présents
    date_s = date_s.split(".")[0].split("+")[0].split("Z")[0]
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(date_s, fmt)
        except ValueError:
            continue
    return None
