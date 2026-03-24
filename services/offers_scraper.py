"""
MPME Connect — Scraper d'offres de crédit (Pilier 3 : Temps Réel)
==================================================================
Scrape les sites des institutions financières béninoises pour détecter
les changements d'offres, nouveaux taux, nouvelles conditions.

Sources configurées : FNM, Ecobank, BOA, PADME, FECECAM, Coris Bank, FNPEEJ.
"""

import json
import hashlib
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.request import urlopen, Request
from urllib.error import URLError

logger = logging.getLogger(__name__)

_DATA_DIR = Path(__file__).parent.parent / "data"
_OFFERS_PATH = _DATA_DIR / "credit_offers.json"
_CHANGELOG_PATH = _DATA_DIR / "offers_changelog.json"

# ─────────────────────────────────────────────
# SOURCES — Sites des institutions financières
# ─────────────────────────────────────────────

SOURCES = [
    {
        "id": "fnm",
        "institution": "FNM",
        "name": "Fonds National de la Microfinance",
        "url": "https://fnm.bj",
        "pages": [
            "https://fnm.bj/produits",
            "https://fnm.bj/microfinance",
        ],
        "offer_ids": ["fnm_micro"],
    },
    {
        "id": "ecobank",
        "institution": "Ecobank",
        "name": "Ecobank Bénin",
        "url": "https://www.ecobank.com/bj",
        "pages": [
            "https://www.ecobank.com/bj/personal-banking/loans",
            "https://www.ecobank.com/bj/business-banking/loans",
        ],
        "offer_ids": ["ecobank_xpress"],
    },
    {
        "id": "boa",
        "institution": "BOA",
        "name": "Bank of Africa Bénin",
        "url": "https://www.boabenin.com",
        "pages": [
            "https://www.boabenin.com/entreprises/credits",
            "https://www.boabenin.com/pme",
        ],
        "offer_ids": ["boa_entreprendre"],
    },
    {
        "id": "padme",
        "institution": "PADME",
        "name": "PADME Microfinance",
        "url": "https://padme-benin.org",
        "pages": [
            "https://padme-benin.org/produits",
            "https://padme-benin.org/credit-pme",
        ],
        "offer_ids": ["padme_express", "padme_pme"],
    },
    {
        "id": "fececam",
        "institution": "FECECAM",
        "name": "FECECAM",
        "url": "https://fececam.bj",
        "pages": [
            "https://fececam.bj/produits",
        ],
        "offer_ids": ["fececam_micro", "fececam_individuel"],
    },
    {
        "id": "coris",
        "institution": "Coris Bank",
        "name": "Coris Bank International Bénin",
        "url": "https://www.coris-bank.com",
        "pages": [
            "https://www.coris-bank.com/benin/entreprises",
        ],
        "offer_ids": ["coris_pme"],
    },
    {
        "id": "fnpeej",
        "institution": "FNPEEJ",
        "name": "Fonds National de Promotion de l'Entreprise et de l'Emploi des Jeunes",
        "url": "https://fnpeej.bj",
        "pages": [
            "https://fnpeej.bj/programmes",
        ],
        "offer_ids": ["fnpeej_jeunes"],
    },
]


# ─────────────────────────────────────────────
# SCRAPING — Récupération des pages
# ─────────────────────────────────────────────

def _fetch_page(url: str, timeout: int = 15) -> Optional[str]:
    """Récupère le contenu HTML d'une page."""
    try:
        req = Request(url, headers={
            "User-Agent": "MPME-Connect/2.0 (Hackathon BeniBiz; credit-aggregator)"
        })
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (URLError, OSError, TimeoutError) as e:
        logger.warning(f"Échec récupération {url}: {e}")
        return None


def _hash_content(content: str) -> str:
    """Hash du contenu pour détecter les changements."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def _extract_financial_data(html: str) -> dict:
    """
    Extraction basique de données financières depuis du HTML.
    Cherche les patterns : taux (%), montants (FCFA), durées (mois).
    """
    data = {
        "taux": [],
        "montants": [],
        "durees": [],
        "raw_numbers": [],
    }

    # Taux d'intérêt (ex: "12%", "8,5%", "taux de 15%")
    taux_patterns = re.findall(r'(\d{1,2}[,.]?\d{0,2})\s*%', html)
    for t in taux_patterns:
        val = float(t.replace(",", "."))
        if 0.5 <= val <= 30:  # taux réaliste
            data["taux"].append(val)

    # Montants FCFA (ex: "500 000 FCFA", "5.000.000 F CFA")
    montant_patterns = re.findall(
        r'(\d{1,3}(?:[\s.,]\d{3})*)\s*(?:F\s*CFA|FCFA|XOF)', html, re.IGNORECASE
    )
    for m in montant_patterns:
        val = int(re.sub(r'[\s.,]', '', m))
        if val >= 10_000:  # montant réaliste
            data["montants"].append(val)

    # Durées — ranges "6 à 36 mois" et simples "12 mois"
    duree_ranges = re.findall(r'(\d{1,3})\s*(?:à|a|-)\s*(\d{1,3})\s*mois', html, re.IGNORECASE)
    for d1, d2 in duree_ranges:
        data["durees"].extend([int(d1), int(d2)])

    duree_simple = re.findall(r'(\d{1,3})\s*mois', html, re.IGNORECASE)
    for d in duree_simple:
        val = int(d)
        if val not in data["durees"]:
            data["durees"].append(val)

    duree_ans = re.findall(r'(\d{1,2})\s*ans?', html, re.IGNORECASE)
    for d in duree_ans:
        val = int(d) * 12
        if val not in data["durees"]:
            data["durees"].append(val)

    return data


# ─────────────────────────────────────────────
# DÉTECTION DE CHANGEMENTS
# ─────────────────────────────────────────────

def _load_changelog() -> list:
    """Charge l'historique des changements."""
    if _CHANGELOG_PATH.exists():
        with open(_CHANGELOG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def _save_changelog(changelog: list):
    """Sauvegarde l'historique des changements."""
    # Garder max 100 entrées
    changelog = changelog[-100:]
    with open(_CHANGELOG_PATH, "w", encoding="utf-8") as f:
        json.dump(changelog, f, ensure_ascii=False, indent=2)


def _load_offers() -> dict:
    """Charge le catalogue actuel."""
    with open(_OFFERS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_offers(catalog: dict):
    """Sauvegarde le catalogue."""
    catalog["last_updated"] = datetime.now(timezone.utc).isoformat()
    with open(_OFFERS_PATH, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)


def _detect_changes(source: dict, scraped_data: dict, current_offers: list) -> list:
    """
    Compare les données scrapées avec les offres actuelles.
    Retourne une liste de changements détectés.
    """
    changes = []
    now = datetime.now(timezone.utc).isoformat()

    for offer_id in source["offer_ids"]:
        offer = next((o for o in current_offers if o["id"] == offer_id), None)
        if not offer:
            continue

        cond = offer["conditions"]

        # Vérifier si les taux scrapés diffèrent
        if scraped_data["taux"]:
            taux_min = min(scraped_data["taux"])
            taux_max = max(scraped_data["taux"])

            if abs(taux_min - cond["taux_annuel_min"]) > 0.5:
                changes.append({
                    "type": "taux_change",
                    "offer_id": offer_id,
                    "institution": source["institution"],
                    "field": "taux_annuel_min",
                    "old_value": cond["taux_annuel_min"],
                    "new_value": taux_min,
                    "detected_at": now,
                    "source_url": source["pages"][0],
                })

            if abs(taux_max - cond["taux_annuel_max"]) > 0.5:
                changes.append({
                    "type": "taux_change",
                    "offer_id": offer_id,
                    "institution": source["institution"],
                    "field": "taux_annuel_max",
                    "old_value": cond["taux_annuel_max"],
                    "new_value": taux_max,
                    "detected_at": now,
                    "source_url": source["pages"][0],
                })

        # Vérifier montants
        if scraped_data["montants"]:
            montant_max_scraped = max(scraped_data["montants"])
            if montant_max_scraped != cond["montant_max"] and montant_max_scraped > 50_000:
                changes.append({
                    "type": "montant_change",
                    "offer_id": offer_id,
                    "institution": source["institution"],
                    "field": "montant_max",
                    "old_value": cond["montant_max"],
                    "new_value": montant_max_scraped,
                    "detected_at": now,
                    "source_url": source["pages"][0],
                })

    return changes


# ─────────────────────────────────────────────
# API PUBLIQUE — Fonctions appelées par le router
# ─────────────────────────────────────────────

def scrape_all_sources() -> dict:
    """
    Scrape toutes les sources configurées.
    Retourne un rapport avec les changements détectés.
    """
    catalog = _load_offers()
    current_offers = catalog.get("offers", [])
    changelog = _load_changelog()

    report = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "sources_checked": 0,
        "sources_reachable": 0,
        "sources_unreachable": [],
        "changes_detected": [],
        "pages_hashes": {},
    }

    for source in SOURCES:
        report["sources_checked"] += 1
        source_reachable = False

        for page_url in source["pages"]:
            html = _fetch_page(page_url)
            if html:
                source_reachable = True
                report["pages_hashes"][page_url] = _hash_content(html)

                # Extraire les données financières
                scraped = _extract_financial_data(html)

                # Détecter les changements
                changes = _detect_changes(source, scraped, current_offers)
                report["changes_detected"].extend(changes)

        if source_reachable:
            report["sources_reachable"] += 1
        else:
            report["sources_unreachable"].append({
                "institution": source["institution"],
                "url": source["url"],
            })

    # Sauvegarder les changements détectés dans le changelog
    for change in report["changes_detected"]:
        changelog.append(change)
    if report["changes_detected"]:
        _save_changelog(changelog)

    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["total_changes"] = len(report["changes_detected"])

    return report


def scrape_source(source_id: str) -> dict:
    """Scrape une source spécifique."""
    source = next((s for s in SOURCES if s["id"] == source_id), None)
    if not source:
        return {"error": f"Source '{source_id}' non trouvée"}

    catalog = _load_offers()
    current_offers = catalog.get("offers", [])

    result = {
        "source": source["institution"],
        "pages_checked": [],
        "data_extracted": {},
        "changes": [],
    }

    for page_url in source["pages"]:
        html = _fetch_page(page_url)
        page_result = {"url": page_url, "reachable": html is not None}

        if html:
            scraped = _extract_financial_data(html)
            page_result["data"] = scraped
            result["data_extracted"] = scraped
            changes = _detect_changes(source, scraped, current_offers)
            result["changes"].extend(changes)

        result["pages_checked"].append(page_result)

    return result


def apply_changes(change_ids: list[str] = None) -> dict:
    """
    Applique les changements détectés au catalogue.
    Si change_ids est None, applique tous les changements en attente.
    """
    changelog = _load_changelog()
    catalog = _load_offers()
    offers = catalog.get("offers", [])
    applied = []

    pending = [c for c in changelog if not c.get("applied")]

    for change in pending:
        offer = next((o for o in offers if o["id"] == change["offer_id"]), None)
        if not offer:
            continue

        field = change.get("field")
        new_value = change.get("new_value")

        if field and new_value and field in offer["conditions"]:
            offer["conditions"][field] = new_value
            change["applied"] = True
            change["applied_at"] = datetime.now(timezone.utc).isoformat()
            applied.append(change)

    if applied:
        _save_offers(catalog)
        _save_changelog(changelog)

    return {
        "applied_count": len(applied),
        "applied": applied,
        "pending_remaining": len([c for c in changelog if not c.get("applied")]),
    }


def get_changelog(limit: int = 20) -> list:
    """Retourne l'historique des changements."""
    changelog = _load_changelog()
    return changelog[-limit:]


def get_sources_status() -> list:
    """Retourne le statut de toutes les sources configurées."""
    return [
        {
            "id": s["id"],
            "institution": s["institution"],
            "name": s["name"],
            "url": s["url"],
            "pages_count": len(s["pages"]),
            "offers_linked": s["offer_ids"],
        }
        for s in SOURCES
    ]


def add_offer(offer_data: dict) -> dict:
    """Ajoute une nouvelle offre au catalogue."""
    catalog = _load_offers()
    offers = catalog.get("offers", [])

    # Vérifier que l'ID n'existe pas déjà
    if any(o["id"] == offer_data["id"] for o in offers):
        return {"error": f"L'offre '{offer_data['id']}' existe déjà"}

    offers.append(offer_data)
    catalog["offers"] = offers
    _save_offers(catalog)

    # Logger le changement
    changelog = _load_changelog()
    changelog.append({
        "type": "offer_added",
        "offer_id": offer_data["id"],
        "institution": offer_data.get("institution", {}).get("name", ""),
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "source": "admin",
    })
    _save_changelog(changelog)

    return {"status": "ok", "offer_id": offer_data["id"], "total_offers": len(offers)}


def update_offer(offer_id: str, updates: dict) -> dict:
    """Met à jour une offre existante."""
    catalog = _load_offers()
    offers = catalog.get("offers", [])

    offer = next((o for o in offers if o["id"] == offer_id), None)
    if not offer:
        return {"error": f"Offre '{offer_id}' non trouvée"}

    old_values = {}

    # Mettre à jour les conditions
    if "conditions" in updates:
        for key, val in updates["conditions"].items():
            if key in offer["conditions"]:
                old_values[key] = offer["conditions"][key]
                offer["conditions"][key] = val

    # Mettre à jour les infos produit
    if "product" in updates:
        for key, val in updates["product"].items():
            if key in offer["product"]:
                offer["product"][key] = val

    _save_offers(catalog)

    # Logger
    changelog = _load_changelog()
    changelog.append({
        "type": "offer_updated",
        "offer_id": offer_id,
        "old_values": old_values,
        "new_values": updates.get("conditions", {}),
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "source": "admin",
    })
    _save_changelog(changelog)

    return {"status": "ok", "offer_id": offer_id, "fields_updated": list(updates.keys())}


def delete_offer(offer_id: str) -> dict:
    """Supprime une offre du catalogue."""
    catalog = _load_offers()
    offers = catalog.get("offers", [])

    offer = next((o for o in offers if o["id"] == offer_id), None)
    if not offer:
        return {"error": f"Offre '{offer_id}' non trouvée"}

    catalog["offers"] = [o for o in offers if o["id"] != offer_id]
    _save_offers(catalog)

    changelog = _load_changelog()
    changelog.append({
        "type": "offer_deleted",
        "offer_id": offer_id,
        "institution": offer.get("institution", {}).get("name", ""),
        "detected_at": datetime.now(timezone.utc).isoformat(),
        "source": "admin",
    })
    _save_changelog(changelog)

    return {"status": "ok", "offer_id": offer_id, "remaining_offers": len(catalog["offers"])}
