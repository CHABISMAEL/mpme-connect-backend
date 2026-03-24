"""
Endpoints Admin — Gestion du catalogue en temps réel
Scraping, CRUD offres, changelog, notifications.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional

from services.offers_scraper import (
    scrape_all_sources,
    scrape_source,
    apply_changes,
    get_changelog,
    get_sources_status,
    add_offer,
    update_offer,
    delete_offer,
)
from services.offers_notifications import (
    generate_change_notification,
    build_digest,
)

router = APIRouter()


# ─── Modèles ───

class OfferConditionsUpdate(BaseModel):
    taux_annuel_min: Optional[float] = None
    taux_annuel_max: Optional[float] = None
    montant_min: Optional[int] = None
    montant_max: Optional[int] = None
    duree_min_mois: Optional[int] = None
    duree_max_mois: Optional[int] = None
    score_min: Optional[int] = None
    garantie: Optional[str] = None
    requires_ifu: Optional[bool] = None
    requires_rccm: Optional[bool] = None
    requires_cnss: Optional[bool] = None
    requires_bank_account: Optional[bool] = None
    anciennete_min_mois: Optional[int] = None


class OfferProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    target: Optional[str] = None
    type: Optional[str] = None


class OfferUpdate(BaseModel):
    conditions: Optional[OfferConditionsUpdate] = None
    product: Optional[OfferProductUpdate] = None

    class Config:
        json_schema_extra = {
            "example": {
                "conditions": {
                    "taux_annuel_min": 10.0,
                    "taux_annuel_max": 14.0,
                    "montant_max": 60_000_000,
                },
            }
        }


# ─── Scraping & Temps Réel ───

@router.post("/admin/scrape", summary="Scraper toutes les sources")
def scrape_all():
    """
    Lance le scraping de **toutes les sources** configurées (7 institutions).

    Retourne un rapport avec :
    - Sources vérifiées et accessibles
    - Changements détectés (taux, montants, conditions)
    - Hash des pages pour suivi

    Les changements ne sont **pas appliqués automatiquement** — utilisez
    `POST /admin/apply-changes` pour les valider.
    """
    return scrape_all_sources()


@router.post("/admin/scrape/{source_id}", summary="Scraper une source spécifique")
def scrape_one(source_id: str):
    """
    Scrape une source spécifique.

    **source_id** : `fnm`, `ecobank`, `boa`, `padme`, `fececam`, `coris`, `fnpeej`
    """
    result = scrape_source(source_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/admin/sources", summary="Liste des sources configurées")
def list_sources():
    """
    Retourne la liste des **7 sources** configurées avec leurs URLs
    et les offres associées.
    """
    return get_sources_status()


@router.post("/admin/apply-changes", summary="Appliquer les changements détectés")
def apply():
    """
    Applique les changements détectés par le scraper au catalogue.
    Les offres sont mises à jour en temps réel.
    """
    return apply_changes()


@router.get("/admin/changelog", summary="Historique des changements")
def changelog(
    limit: int = Query(20, ge=1, le=100, description="Nombre de changements à retourner"),
):
    """
    Retourne l'historique des changements détectés et appliqués.

    Chaque entrée contient : type, institution, ancienne/nouvelle valeur, date.
    """
    changes = get_changelog(limit)

    # Enrichir avec les notifications trilingues
    enriched = []
    for change in changes:
        notif = generate_change_notification(change)
        enriched.append({**change, "notification": notif})

    return {
        "count": len(enriched),
        "changes": enriched,
    }


@router.get("/admin/digest", summary="Résumé hebdomadaire des changements")
def digest():
    """
    Génère un **résumé trilingue** (FR/Fon/Yoruba) des changements récents.
    Peut être envoyé par SMS aux MPME inscrites.
    """
    changes = get_changelog(50)
    # Enrichir pour le digest
    enriched = []
    for c in changes:
        notif = generate_change_notification(c)
        enriched.append({**c, **notif})
    return build_digest(enriched)


# ─── CRUD Offres ───

@router.put("/admin/offers/{offer_id}", summary="Mettre à jour une offre")
def update(offer_id: str, body: OfferUpdate):
    """
    Met à jour les conditions ou informations d'une offre existante.

    Permet de modifier : taux, montants, durée, garanties, score minimum, etc.
    Le changement est **immédiat** et logué dans le changelog.
    """
    updates = {}
    if body.conditions:
        updates["conditions"] = {k: v for k, v in body.conditions.model_dump().items() if v is not None}
    if body.product:
        updates["product"] = {k: v for k, v in body.product.model_dump().items() if v is not None}

    if not updates:
        raise HTTPException(status_code=400, detail="Aucune modification fournie")

    result = update_offer(offer_id, updates)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.delete("/admin/offers/{offer_id}", summary="Supprimer une offre")
def delete(offer_id: str):
    """
    Supprime une offre du catalogue. Irréversible.
    Le changement est logué dans le changelog.
    """
    result = delete_offer(offer_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result
