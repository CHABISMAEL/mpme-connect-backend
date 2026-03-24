"""
MPME Connect — NLU (Natural Language Understanding)
===================================================
Extraction d'entités comptables à partir de texte
(transcription vocale Whisper ou saisie manuelle).

Supporte le français, le fon et le yoruba.
"""

import re
import json
from pathlib import Path
from typing import Optional


# Charger les dictionnaires
_DICT_DIR = Path(__file__).parent.parent / "data"
_FON_DICT: dict = {}
_YORUBA_DICT: dict = {}


def _load_fon_dict():
    global _FON_DICT
    if not _FON_DICT:
        with open(_DICT_DIR / "fon_dict.json", "r", encoding="utf-8") as f:
            _FON_DICT = json.load(f)
    return _FON_DICT


def _load_yoruba_dict():
    global _YORUBA_DICT
    if not _YORUBA_DICT:
        with open(_DICT_DIR / "yoruba_dict.json", "r", encoding="utf-8") as f:
            _YORUBA_DICT = json.load(f)
    return _YORUBA_DICT


# Mots-clés de détection de type de transaction
KEYWORDS_VENTE = [
    "vendu", "vente", "vendre", "recette", "reçu", "gagné", "encaissé",
    "client", "livré", "livraison",
    "sa", "sà", "yí", "yí akwɛ̀",  # fon
    "tà", "ta", "gbà owó", "gbà",  # yoruba
]
KEYWORDS_ACHAT = [
    "acheté", "achat", "acheter", "dépense", "payé", "payer", "coûté",
    "fournisseur", "commandé",
    "xle", "xlɛ́", "xɔ", "sàn", "sàn akwɛ̀",  # fon
    "rà", "ra", "san", "sanwó",  # yoruba
]
KEYWORDS_CATEGORIES = {
    "alimentation": ["nourriture", "manger", "riz", "maïs", "poisson", "viande", "tomate", "huile", "gari",
                     "nùɖuɖu", "hwɛ̀vì", "làn", "blǒ", "lǐzì", "tomátì", "ami",  # fon
                     "oúnjẹ", "ẹja", "ẹran", "ìrẹsì", "àgbàdo", "tòmátì", "epo"],  # yoruba
    "textile": ["tissu", "pagne", "wax", "vêtement", "couture", "àvò", "yɔ̀vó àvò",
                "aṣọ", "aṣọ òyìnbó"],  # yoruba
    "transport": ["taxi", "zem", "zémidjan", "essence", "moto", "vélo", "transport",
                  "kɛ̀kɛ́", "tàxí",  # fon
                  "kẹ̀kẹ́", "tákísì"],  # yoruba
    "construction": ["ciment", "fer", "sable", "brique", "construction", "cimɛ́ntì",
                     "siménti"],  # yoruba
    "sante": ["médicament", "pharmacie", "hôpital", "santé", "tɔ̀n",
              "oògùn"],  # yoruba
    "loyer": ["loyer", "maison", "boutique", "location"],
    "telephone": ["crédit", "forfait", "mtn", "moov", "téléphone"],
    "hygiene": ["savon", "lessive", "nettoyage", "savɔ̌n",
                "ọṣẹ"],  # yoruba
    "autre": []
}


def extract_entities(text: str) -> dict:
    """
    Extrait les entités comptables d'un texte (français, fon ou yoruba).

    Args:
        text: texte brut (transcription vocale ou saisie)

    Returns:
        dict {
            type: "vente" | "achat" | "inconnu",
            amount: int | None,
            currency: "FCFA",
            category: str,
            product: str | None,
            quantity: int | None,
            unit: str | None,
            confidence: float (0-1),
            raw_text: str,
            detected_language: "fr" | "fon" | "yoruba" | "mixed"
        }
    """
    fon_dict = _load_fon_dict()
    yoruba_dict = _load_yoruba_dict()
    text_lower = text.lower().strip()

    # Détecter la langue
    lang = _detect_language(text_lower, fon_dict, yoruba_dict)

    # Type de transaction
    tx_type, type_confidence = _extract_type(text_lower)

    # Montant (avec support chiffres fon et yoruba)
    amount, amount_confidence = _extract_amount(text_lower, fon_dict, yoruba_dict)

    # Catégorie
    category = _extract_category(text_lower)

    # Produit
    product = _extract_product(text_lower, fon_dict, yoruba_dict)

    # Quantité et unité
    quantity, unit = _extract_quantity(text_lower, fon_dict, yoruba_dict)

    # Confiance globale
    confidence = _calculate_confidence(tx_type, amount, category, type_confidence, amount_confidence)

    return {
        "type": tx_type,
        "amount": amount,
        "currency": "FCFA",
        "category": category,
        "product": product,
        "quantity": quantity,
        "unit": unit,
        "confidence": round(confidence, 2),
        "raw_text": text,
        "detected_language": lang
    }


# ─────────────────────────────────────────────
# EXTRACTION DU TYPE
# ─────────────────────────────────────────────

def _keyword_in_text(keyword: str, text: str) -> bool:
    """Vérifie qu'un mot-clé est présent comme mot entier (pas comme sous-chaîne)."""
    # Pour les mots courts (≤3 chars), utiliser les word boundaries
    if len(keyword) <= 3:
        return bool(re.search(rf'(?:^|\s){re.escape(keyword)}(?:\s|$)', text))
    return keyword in text


def _extract_type(text: str) -> tuple[str, float]:
    """Détermine si c'est une vente ou un achat."""
    vente_score = sum(1 for kw in KEYWORDS_VENTE if _keyword_in_text(kw, text))
    achat_score = sum(1 for kw in KEYWORDS_ACHAT if _keyword_in_text(kw, text))

    if vente_score > achat_score:
        confidence = min(vente_score / 3, 1.0)
        return "vente", confidence
    elif achat_score > vente_score:
        confidence = min(achat_score / 3, 1.0)
        return "achat", confidence
    else:
        return "inconnu", 0.0


# ─────────────────────────────────────────────
# EXTRACTION DU MONTANT
# ─────────────────────────────────────────────

def _extract_amount(text: str, fon_dict: dict, yoruba_dict: dict) -> tuple[Optional[int], float]:
    """
    Extrait le montant d'un texte.
    Gère : "5000", "5 000", "cinq mille", "kanɖé wǒ atɔ́ŋ" (15000 en fon),
           "ẹgbẹ̀rún mẹ́wàá" (10000 en yoruba), etc.
    """
    amounts = []

    # ── 1. Pattern numérique : 5000, 5 000, 5.000 ──
    numeric_patterns = re.findall(r'\b(\d[\d\s\.]*\d)\b|\b(\d+)\b', text)
    for groups in numeric_patterns:
        for g in groups:
            if g:
                cleaned = g.replace(' ', '').replace('.', '')
                if cleaned.isdigit():
                    val = int(cleaned)
                    if 50 <= val <= 100_000_000:
                        amounts.append(val)

    # ── 2. Pattern textuel français ──
    text_amounts = {
        "cent": 100, "deux cents": 200, "trois cents": 300,
        "cinq cents": 500, "mille": 1000, "deux mille": 2000,
        "trois mille": 3000, "cinq mille": 5000, "dix mille": 10000,
        "vingt mille": 20000, "cinquante mille": 50000,
        "cent mille": 100000, "un million": 1000000
    }
    for pattern, value in text_amounts.items():
        if pattern in text:
            amounts.append(value)

    # ── 3. Chiffres fon (composition additive/multiplicative) ──
    fon_amount = _parse_fon_number(text, fon_dict)
    if fon_amount and fon_amount >= 50:
        amounts.append(fon_amount)

    # ── 4. Chiffres yoruba (composition) ──
    yoruba_amount = _parse_yoruba_number(text, yoruba_dict)
    if yoruba_amount and yoruba_amount >= 50:
        amounts.append(yoruba_amount)

    if amounts:
        return amounts[-1], 0.9 if len(amounts) == 1 else 0.7
    return None, 0.0


def _parse_fon_number(text: str, fon_dict: dict) -> Optional[int]:
    """
    Parse les nombres en fon.
    Ex: "kanɖé wǒ atɔ́ŋ" = 1000 * 10 * 5 → on détecte multiplicateurs
    En pratique au Bénin : "kanɖé 15" = 15000, "kanɖé wǒ" = 10000
    """
    chiffres = fon_dict.get("chiffres", {})
    if not chiffres:
        return None

    # Vérifier si des mots fon de chiffres sont présents
    found_values = []
    for fon_word, info in chiffres.items():
        if fon_word.lower() in text:
            found_values.append(info["value"])

    if not found_values:
        return None

    # Logique : si kanɖé (1000) est présent, multiplier par les autres
    if 1000 in found_values:
        multipliers = [v for v in found_values if v != 1000]
        if multipliers:
            # kanɖé wǒ atɔ́ŋ = 1000 * 15 → mais en pratique c'est 1000 * multiplicateur
            total = 1000 * sum(multipliers)
            return total
        return 1000

    # Sans kanɖé, additionner (pour des petits nombres)
    return sum(found_values) if found_values else None


def _parse_yoruba_number(text: str, yoruba_dict: dict) -> Optional[int]:
    """
    Parse les nombres en yoruba.
    Ex: "ẹgbẹ̀rún mẹ́wàá" = 1000 * 10 = 10000
    """
    chiffres = yoruba_dict.get("chiffres", {})
    if not chiffres:
        return None

    found_values = []
    for yor_word, info in chiffres.items():
        if yor_word.lower() in text:
            found_values.append(info["value"])

    if not found_values:
        return None

    if 1000 in found_values:
        multipliers = [v for v in found_values if v != 1000]
        if multipliers:
            return 1000 * sum(multipliers)
        return 1000

    return sum(found_values) if found_values else None


# ─────────────────────────────────────────────
# EXTRACTION DE CATÉGORIE
# ─────────────────────────────────────────────

def _extract_category(text: str) -> str:
    """Détermine la catégorie de la transaction."""
    best_cat = "autre"
    best_score = 0

    for cat, keywords in KEYWORDS_CATEGORIES.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > best_score:
            best_score = score
            best_cat = cat

    return best_cat


# ─────────────────────────────────────────────
# EXTRACTION DE PRODUIT (avec dictionnaires fon + yoruba)
# ─────────────────────────────────────────────

def _extract_product(text: str, fon_dict: dict, yoruba_dict: dict) -> Optional[str]:
    """Identifie le produit mentionné."""
    # Chercher en fon
    for fon_word, info in fon_dict.get("produits", {}).items():
        if fon_word.lower() in text:
            return info["fr"]

    # Chercher en yoruba
    for yor_word, info in yoruba_dict.get("produits", {}).items():
        if yor_word.lower() in text:
            return info["fr"]

    # Chercher en français (via les traductions)
    for fon_word, info in fon_dict.get("produits", {}).items():
        if info["fr"].lower() in text:
            return info["fr"]

    return None


# ─────────────────────────────────────────────
# EXTRACTION DE QUANTITÉ
# ─────────────────────────────────────────────

def _extract_quantity(text: str, fon_dict: dict, yoruba_dict: dict) -> tuple[Optional[int], Optional[str]]:
    """Extrait la quantité et l'unité."""
    # Quantité numérique avant une unité
    units_fr = ["sac", "sacs", "kilo", "kilos", "kg", "panier", "paniers",
                "tas", "bouteille", "bouteilles", "carton", "cartons",
                "pièce", "pièces", "paquet", "paquets"]

    # Pattern français : "3 sacs", "5 kilos"
    for unit_word in units_fr:
        pattern = rf'(\d+)\s*{re.escape(unit_word)}'
        match = re.search(pattern, text)
        if match:
            return int(match.group(1)), unit_word

    # Pattern fon : "gò 3" ou "3 gò"
    for fon_unit, info in fon_dict.get("unites", {}).items():
        pattern = rf'(\d+)\s*{re.escape(fon_unit)}|{re.escape(fon_unit)}\s*(\d+)'
        match = re.search(pattern, text)
        if match:
            qty = match.group(1) or match.group(2)
            return int(qty), info["fr"]

    # Pattern yoruba : "àpò 3" ou "3 àpò"
    for yor_unit, info in yoruba_dict.get("unites", {}).items():
        pattern = rf'(\d+)\s*{re.escape(yor_unit)}|{re.escape(yor_unit)}\s*(\d+)'
        match = re.search(pattern, text)
        if match:
            qty = match.group(1) or match.group(2)
            return int(qty), info["fr"]

    # Chiffres fon comme quantité (avant un produit connu)
    fon_qty = _extract_fon_quantity(text, fon_dict)
    if fon_qty:
        return fon_qty

    # Chiffres yoruba comme quantité
    yor_qty = _extract_yoruba_quantity(text, yoruba_dict)
    if yor_qty:
        return yor_qty

    return None, None


def _extract_fon_quantity(text: str, fon_dict: dict) -> Optional[tuple[int, Optional[str]]]:
    """Extrait une quantité exprimée en chiffres fon."""
    chiffres = fon_dict.get("chiffres", {})
    for fon_word, info in chiffres.items():
        val = info["value"]
        if val <= 10 and fon_word.lower() in text:
            # Chercher une unité à proximité
            for unit_word, unit_info in fon_dict.get("unites", {}).items():
                if unit_word.lower() in text:
                    return val, unit_info["fr"]
            return val, None
    return None


def _extract_yoruba_quantity(text: str, yoruba_dict: dict) -> Optional[tuple[int, Optional[str]]]:
    """Extrait une quantité exprimée en chiffres yoruba."""
    chiffres = yoruba_dict.get("chiffres", {})
    for yor_word, info in chiffres.items():
        val = info["value"]
        if val <= 10 and yor_word.lower() in text:
            for unit_word, unit_info in yoruba_dict.get("unites", {}).items():
                if unit_word.lower() in text:
                    return val, unit_info["fr"]
            return val, None
    return None


# ─────────────────────────────────────────────
# DÉTECTION DE LANGUE
# ─────────────────────────────────────────────

def _detect_language(text: str, fon_dict: dict, yoruba_dict: dict) -> str:
    """Détecte si le texte est en français, fon, yoruba ou mixte."""
    fon_words = set()
    for category in ["actions", "produits", "unites", "chiffres", "expressions_courantes"]:
        if category in fon_dict:
            fon_words.update(fon_dict[category].keys())

    yoruba_words = set()
    for category in ["actions", "produits", "unites", "chiffres", "expressions_courantes"]:
        if category in yoruba_dict:
            yoruba_words.update(yoruba_dict[category].keys())

    words = text.split()
    fon_count = sum(1 for w in words if w in fon_words)
    yoruba_count = sum(1 for w in words if w in yoruba_words)
    total = len(words)

    if fon_count == 0 and yoruba_count == 0:
        return "fr"
    elif fon_count > yoruba_count and fon_count > total * 0.5:
        return "fon"
    elif yoruba_count > fon_count and yoruba_count > total * 0.5:
        return "yoruba"
    elif fon_count > 0 or yoruba_count > 0:
        return "mixed"
    return "fr"


# ─────────────────────────────────────────────
# CALCUL DE CONFIANCE
# ─────────────────────────────────────────────

def _calculate_confidence(
    tx_type: str,
    amount: Optional[int],
    category: str,
    type_conf: float,
    amount_conf: float
) -> float:
    """Score de confiance global de l'extraction."""
    score = 0.0

    if tx_type != "inconnu":
        score += 0.35 * type_conf
    if amount is not None:
        score += 0.40 * amount_conf
    if category != "autre":
        score += 0.25

    return min(score, 1.0)
