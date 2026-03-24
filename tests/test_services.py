"""
Tests des services P4 — Scoring, Diagnostic, NLU, Simulateur, Progression, SMS
Exécuter : python -m pytest tests/test_services.py -v
Ou simplement : python tests/test_services.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from datetime import datetime, timedelta
from services.scoring import calculate_score
from services.diagnostic import get_quiz, evaluate_quiz, get_formalization_checklist, get_step_detail
from services.nlu import extract_entities
from services.credit_simulator import simulate_credit, simulate_score_impact
from services.score_progression import simulate_progression
from services.sms_diagnostic import parse_sms_diagnostic, generate_ussd_menu
from services.marketplace import get_all_offers, get_offer_detail, match_offers
from services.offers_scraper import get_sources_status, get_changelog, _extract_financial_data
from services.offers_notifications import generate_change_notification, generate_eligibility_notification, build_digest


# ─────────────────────────────────────────────
# SCORING
# ─────────────────────────────────────────────

def test_scoring_informel():
    """MPME totalement informelle → score très bas."""
    result = calculate_score(
        user={"sector_views": 0, "years_active": 0, "declared_revenue": 0},
        transactions=[],
        formalization={"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
        app_sessions=0
    )
    assert result["total_score"] < 10
    assert result["level"]["name"] == "Non évalué"
    assert len(result["recommendations"]) > 0
    print(f"  Score informel: {result['total_score']}/100 — {result['level']['name']}")


def test_scoring_maman_adjara():
    """Persona Maman Adjara : 3 mois d'utilisation, pas formalisée."""
    now = datetime.utcnow()
    transactions = [
        {"type": "vente", "amount": 8000, "category": "textile",
         "date": (now - timedelta(days=i)).isoformat()}
        for i in range(90)  # 90 transactions sur 3 mois
    ]
    result = calculate_score(
        user={"sector_views": 5, "years_active": 3, "declared_revenue": 300000},
        transactions=transactions,
        formalization={"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
        app_sessions=20
    )
    assert 20 <= result["total_score"] <= 70
    assert len(result["eligible_credit_types"]) >= 1  # au moins microfinance
    print(f"  Score Maman Adjara: {result['total_score']}/100 — {result['level']['name']}")
    print(f"  Crédits éligibles: {[c['type'] for c in result['eligible_credit_types']]}")


def test_scoring_formalise():
    """MPME bien formalisée → score élevé."""
    now = datetime.utcnow()
    transactions = [
        {"type": "vente", "amount": 15000, "category": cat,
         "date": (now - timedelta(days=i)).isoformat()}
        for i, cat in enumerate(["textile", "alimentation", "transport", "telephone", "autre"] * 20)
    ]
    result = calculate_score(
        user={"sector_views": 25, "years_active": 5, "declared_revenue": 450000},
        transactions=transactions,
        formalization={"ifu": "done", "rccm": "done", "cnss": "done"},
        app_sessions=30
    )
    assert result["total_score"] >= 60
    assert len(result["eligible_credit_types"]) >= 3
    print(f"  Score formalisé: {result['total_score']}/100 — {result['level']['name']}")


# ─────────────────────────────────────────────
# DIAGNOSTIC / QUIZ
# ─────────────────────────────────────────────

def test_quiz_questions():
    """Le quiz retourne bien 5 questions."""
    quiz = get_quiz()
    assert quiz["total_questions"] == 5
    assert len(quiz["questions"]) == 5
    for q in quiz["questions"]:
        assert "question" in q
        assert "question_fon" in q
        assert len(q["options"]) >= 3
    print(f"  Quiz: {quiz['total_questions']} questions OK")


def test_quiz_informel():
    """Quiz : toutes réponses négatives → score bas + recommandations IFU en priorité."""
    result = evaluate_quiz({
        "q1_ifu": "not_started",
        "q2_rccm": "not_started",
        "q3_cnss": "not_started",
        "q4_comptabilite": "none",
        "q5_compte_bancaire": "none"
    })
    assert result["score"] < 20
    assert result["level"]["name"] == "Informel"
    assert result["next_step"]["step"] == "ifu"
    assert "ifu.impots.bj" in result["next_step"]["online"]["url"]
    print(f"  Quiz informel: {result['score']}% — {result['level']['name']}")
    print(f"  Prochaine étape: {result['next_step']['title']}")
    print(f"  Lien: {result['next_step']['online']['url']}")


def test_quiz_avance():
    """Quiz : IFU + RCCM done, comptabilité cahier → score moyen."""
    result = evaluate_quiz({
        "q1_ifu": "done",
        "q2_rccm": "done",
        "q3_cnss": "not_started",
        "q4_comptabilite": "notebook",
        "q5_compte_bancaire": "mobile_money"
    })
    assert 50 <= result["score"] <= 80
    assert result["level"]["color"] in ("blue", "yellow")
    print(f"  Quiz avancé: {result['score']}% — {result['level']['name']}")
    print(f"  Recommandations: {[r['title'] for r in result['recommendations']]}")


def test_quiz_formalise():
    """Quiz : tout complété → score élevé."""
    result = evaluate_quiz({
        "q1_ifu": "done",
        "q2_rccm": "done",
        "q3_cnss": "done",
        "q4_comptabilite": "app_or_software",
        "q5_compte_bancaire": "bank_account"
    })
    assert result["score"] >= 80
    assert result["level"]["name"] == "Formalisé"
    print(f"  Quiz formalisé: {result['score']}% — {result['level']['name']}")


def test_checklist():
    """La checklist retourne 5 étapes avec tous les champs."""
    checklist = get_formalization_checklist({
        "ifu": "done", "rccm": "pending", "cnss": "not_started",
        "comptabilite": "pending", "compte_bancaire": "not_started"
    })
    assert len(checklist) == 5
    for step in checklist:
        assert "id" in step
        assert "status" in step
        assert "cost" in step
        assert "url" in step or step["id"] in ("comptabilite", "compte_bancaire")
    print(f"  Checklist: {len(checklist)} étapes")
    for s in checklist:
        print(f"    {s['id']}: {s['status']} — {s['name']}")


def test_step_detail():
    """Le détail d'une étape contient adresses et liens."""
    detail = get_step_detail("ifu")
    assert "demarche_en_ligne" in detail
    assert "demarche_physique" in detail
    assert len(detail["demarche_physique"]) >= 3
    assert "ifu.impots.bj" in detail["demarche_en_ligne"]["url"]
    print(f"  Détail IFU: {len(detail['demarche_physique'])} lieux physiques")
    for lieu in detail["demarche_physique"]:
        print(f"    - {lieu['lieu']} ({lieu['adresse']})")


# ─────────────────────────────────────────────
# NLU — FRANÇAIS
# ─────────────────────────────────────────────

def test_nlu_francais_vente():
    """NLU : 'j'ai vendu 3 sacs de riz à 5000 francs' → vente, 5000."""
    result = extract_entities("j'ai vendu 3 sacs de riz à 5000 francs")
    assert result["type"] == "vente"
    assert result["amount"] == 5000
    assert result["product"] == "riz"
    assert result["quantity"] == 3
    assert result["detected_language"] == "fr"
    print(f"  NLU FR vente: type={result['type']}, montant={result['amount']}, "
          f"produit={result['product']}, qté={result['quantity']}")


def test_nlu_francais_achat():
    """NLU : 'acheté du ciment pour 25000' → achat, 25000."""
    result = extract_entities("j'ai acheté du ciment pour 25000")
    assert result["type"] == "achat"
    assert result["amount"] == 25000
    assert result["category"] == "construction"
    print(f"  NLU FR achat: type={result['type']}, montant={result['amount']}, "
          f"catégorie={result['category']}")


# ─────────────────────────────────────────────
# NLU — FON
# ─────────────────────────────────────────────

def test_nlu_fon():
    """NLU : texte en fon → détection langue + extraction."""
    result = extract_entities("un sa tomátì gò atɔ̀n 15000")
    assert result["detected_language"] in ("fon", "mixed")
    assert result["type"] == "vente"  # "sa" = vendre
    assert result["amount"] == 15000
    print(f"  NLU FON: type={result['type']}, montant={result['amount']}, "
          f"langue={result['detected_language']}")


def test_nlu_mixed():
    """NLU : texte mixte fon/français."""
    result = extract_entities("j'ai vendu 5 kilos de hwɛ̀vì à 2000 francs")
    assert result["type"] == "vente"
    assert result["amount"] == 2000
    assert result["product"] == "poisson"  # hwɛ̀vì = poisson
    print(f"  NLU mixte: type={result['type']}, montant={result['amount']}, "
          f"produit={result['product']}, langue={result['detected_language']}")


# ─────────────────────────────────────────────
# NLU — YORUBA (NOUVEAU)
# ─────────────────────────────────────────────

def test_nlu_yoruba_vente():
    """NLU : texte yoruba 'mo tà ẹja 10000' → vente, 10000."""
    result = extract_entities("mo tà ẹja àpò ẹ̀ta 10000")
    assert result["type"] == "vente"  # "tà" = vendre
    assert result["amount"] == 10000
    assert result["product"] == "poisson"  # ẹja = poisson
    assert result["detected_language"] in ("yoruba", "mixed")
    print(f"  NLU YORUBA vente: type={result['type']}, montant={result['amount']}, "
          f"produit={result['product']}, langue={result['detected_language']}")


def test_nlu_yoruba_achat():
    """NLU : texte yoruba achat 'mo rà ìrẹsì 5000'."""
    result = extract_entities("mo rà ìrẹsì 5000")
    assert result["type"] == "achat"  # "rà" = acheter
    assert result["amount"] == 5000
    assert result["detected_language"] in ("yoruba", "mixed")
    print(f"  NLU YORUBA achat: type={result['type']}, montant={result['amount']}, "
          f"langue={result['detected_language']}")


# ─────────────────────────────────────────────
# SIMULATEUR DE CRÉDIT (NOUVEAU)
# ─────────────────────────────────────────────

def test_credit_simulator_informel():
    """Simulateur : MPME informelle score 15 → aucun crédit accessible."""
    result = simulate_credit(
        score=15,
        formalization={"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
        montant_souhaite=500_000,
        duree_mois=12
    )
    assert result["nombre_offres"] == 0
    assert len(result["offres_non_accessibles"]) > 0
    assert result["conseil"]["urgence"] == "high"
    print(f"  Crédit informel: {result['nombre_offres']} offres accessibles")
    print(f"  Conseil: {result['conseil']['text'][:80]}...")


def test_credit_simulator_moyen():
    """Simulateur : MPME score 45 + IFU → crédit PME accessible."""
    result = simulate_credit(
        score=45,
        formalization={"ifu": "done", "rccm": "not_started", "cnss": "not_started"},
        montant_souhaite=2_000_000,
        duree_mois=12
    )
    assert result["nombre_offres"] >= 2  # microfinance + PME
    # Vérifier les mensualités calculées
    for offre in result["offres_accessibles"]:
        best = offre["meilleure_offre"]
        assert best["mensualite_min"] > 0
        assert best["cout_total_min"] >= offre["montant_ajuste"]
    print(f"  Crédit moyen: {result['nombre_offres']} offres accessibles")
    for o in result["offres_accessibles"]:
        best = o["meilleure_offre"]
        print(f"    {o['name']}: {best['mensualite_min']}-{best['mensualite_max']} FCFA/mois")


def test_credit_simulator_formalise():
    """Simulateur : MPME score 75 + IFU + RCCM → tous crédits accessibles."""
    result = simulate_credit(
        score=75,
        formalization={"ifu": "done", "rccm": "done", "cnss": "done"},
        montant_souhaite=10_000_000,
        duree_mois=24
    )
    assert result["nombre_offres"] >= 4  # micro + PME + bancaire + fonds nationaux
    print(f"  Crédit formalisé: {result['nombre_offres']} offres accessibles")
    for o in result["offres_accessibles"]:
        best = o["meilleure_offre"]
        print(f"    {o['name']}: {best['mensualite_min']}-{best['mensualite_max']} FCFA/mois "
              f"sur {best['duree_mois']} mois")


def test_credit_score_impact():
    """Simulateur : impact des actions sur les crédits débloqués."""
    impacts = simulate_score_impact(
        current_score=35,
        formalization={"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"},
        montant_souhaite=5_000_000
    )
    assert len(impacts) >= 3  # IFU, RCCM, IFU+RCCM, comptabilité
    # Vérifier que IFU+RCCM ensemble est mentionné
    combo = [i for i in impacts if "IFU + RCCM" in i["action"]]
    assert len(combo) == 1
    assert combo[0]["new_credits"] > 0
    print(f"  Impact des actions:")
    for i in impacts:
        print(f"    {i['action']}: {i['score_gain']} → {i['new_credits']} crédits ({', '.join(i['credits_debloques'][:2])}...)")


# ─────────────────────────────────────────────
# PROGRESSION DE SCORE (NOUVEAU)
# ─────────────────────────────────────────────

def test_score_progression_informel():
    """Progression : MPME informelle → parcours optimal en 3 étapes."""
    # Simuler les details d'un score bas
    details = {
        "comptabilite": {"score": 5, "max": 30, "sub": {"regularite": 3, "completude": 2, "duree": 0}},
        "formalisation": {"score": 0, "max": 25, "sub": {"ifu": 0, "rccm": 0, "cnss": 0}},
        "secteur": {"score": 2, "max": 15},
        "anciennete": {"score": 4, "max": 10},
        "coherence": {"score": 0, "max": 10},
        "engagement": {"score": 2, "max": 10},
    }
    formalization = {"ifu": "not_started", "rccm": "not_started", "cnss": "not_started"}

    result = simulate_progression(details, formalization)
    assert result["current_score"] == 13
    assert len(result["actions"]) >= 4
    assert result["potential_max"] > 50
    assert len(result["optimal_path"]["steps"]) <= 3

    print(f"  Score actuel: {result['current_score']}")
    print(f"  Score potentiel max: {result['potential_max']}")
    print(f"  Parcours optimal:")
    for step in result["optimal_path"]["steps"]:
        print(f"    Étape {step['step']}: {step['action']} ({step['gain']}) → Score: {step['score_after']}")
    print(f"  {result['optimal_path']['message']}")


def test_score_progression_trilingue():
    """Progression : les actions ont des traductions fon et yoruba."""
    details = {
        "comptabilite": {"score": 10, "max": 30, "sub": {"regularite": 5, "completude": 3, "duree": 2}},
        "formalisation": {"score": 3, "max": 25, "sub": {"ifu": 3, "rccm": 0, "cnss": 0}},
        "secteur": {"score": 5, "max": 15},
        "anciennete": {"score": 6, "max": 10},
        "coherence": {"score": 5, "max": 10},
        "engagement": {"score": 3, "max": 10},
    }
    formalization = {"ifu": "pending", "rccm": "not_started", "cnss": "not_started"}

    result = simulate_progression(details, formalization)
    for action in result["actions"]:
        assert "action_fon" in action, f"Traduction fon manquante pour {action['id']}"
        assert "action_yoruba" in action, f"Traduction yoruba manquante pour {action['id']}"
    print(f"  Progression trilingue: {len(result['actions'])} actions avec traductions FR/FON/YORUBA")
    for a in result["actions"][:3]:
        print(f"    FR: {a['action']}")
        print(f"    FON: {a['action_fon']}")
        print(f"    YOR: {a['action_yoruba']}")


# ─────────────────────────────────────────────
# DIAGNOSTIC SMS / USSD (NOUVEAU)
# ─────────────────────────────────────────────

def test_sms_diagnostic_questions():
    """SMS : envoi de 'DIAG' retourne les questions."""
    result = parse_sms_diagnostic("DIAG")
    assert result["type"] == "questions"
    assert "Q1" in result["sms_response"]
    assert "Q5" in result["sms_response"]
    print(f"  SMS questions:\n    {result['sms_response'][:100]}...")


def test_sms_diagnostic_complet():
    """SMS : 'DIAG 1 3 1 2 4' → résultat complet avec score et lien."""
    result = parse_sms_diagnostic("DIAG 1 3 1 2 4")
    assert result["type"] == "result"
    assert "Score:" in result["sms_response"]
    assert result["full_result"]["score"] > 0
    print(f"  SMS résultat: {result['sms_response']}")
    if result.get("sms_followup"):
        print(f"  SMS suivi: {result['sms_followup'][:80]}...")


def test_sms_diagnostic_fon():
    """SMS : la réponse contient aussi la version fon."""
    result = parse_sms_diagnostic("DIAG 3 3 3 4 4")
    assert result["type"] == "result"
    assert result.get("sms_response_fon")
    assert "Score:" in result["sms_response_fon"]
    print(f"  SMS fon: {result['sms_response_fon']}")


def test_sms_diagnostic_erreur():
    """SMS : texte invalide → message d'aide."""
    result = parse_sms_diagnostic("bonjour")
    assert result["type"] == "error"
    assert "DIAG" in result["sms_response"]
    print(f"  SMS erreur: {result['sms_response']}")


def test_ussd_menu():
    """USSD : navigation étape par étape."""
    # Étape 0 : menu principal
    menu = generate_ussd_menu(step=0)
    assert "MPME Connect" in menu["text"]
    assert menu["expects_input"] is True

    # Étape 1 : question 1
    q1 = generate_ussd_menu(step=1, answers=[])
    assert "IFU" in q1["text"]

    # Étape 6 : résultat final
    result = generate_ussd_menu(step=6, answers=[1, 1, 1, 1, 1])
    assert result["expects_input"] is False
    assert "Score:" in result["text"]
    print(f"  USSD menu: OK")
    print(f"  USSD Q1: {q1['text']}")
    print(f"  USSD résultat: {result['text']}")


# ─────────────────────────────────────────────
# P3 — PLACE DE MARCHÉ TRILINGUE (NOUVEAU)
# ─────────────────────────────────────────────

def test_marketplace_catalogue_trilingue():
    """P3 : le catalogue retourne les offres avec traductions fon/yoruba."""
    result = get_all_offers()
    offers = result["offers"]
    assert len(offers) == 9
    assert "ui_labels" in result
    assert "fon" in result["ui_labels"]
    assert "yoruba" in result["ui_labels"]
    # Vérifier que chaque offre a des traductions
    for o in offers:
        assert o["product_name_fon"], f"Traduction fon manquante pour {o['id']}"
        assert o["product_name_yoruba"], f"Traduction yoruba manquante pour {o['id']}"
        assert o["description_fon"], f"Description fon manquante pour {o['id']}"
        assert o["description_yoruba"], f"Description yoruba manquante pour {o['id']}"
        assert len(o["avantages_fon"]) > 0, f"Avantages fon manquants pour {o['id']}"
        assert len(o["avantages_yoruba"]) > 0, f"Avantages yoruba manquants pour {o['id']}"
    print(f"  Catalogue: {len(offers)} offres trilingues")
    print(f"  Exemple: {offers[0]['product_name']}")
    print(f"    FON: {offers[0]['product_name_fon']}")
    print(f"    YOR: {offers[0]['product_name_yoruba']}")


def test_marketplace_detail_i18n():
    """P3 : le détail d'une offre inclut les traductions i18n."""
    detail = get_offer_detail("fececam_micro")
    assert detail is not None
    assert "i18n" in detail
    assert "fon" in detail["i18n"]
    assert "yoruba" in detail["i18n"]
    assert detail["i18n"]["fon"]["name"] != ""
    assert "ui_labels" in detail
    print(f"  Détail fececam_micro:")
    print(f"    FR: {detail['product']['name']}")
    print(f"    FON: {detail['i18n']['fon']['name']}")
    print(f"    YOR: {detail['i18n']['yoruba']['name']}")


def test_marketplace_matching_trilingue():
    """P3 : le matching retourne badges et résumé trilingues."""
    result = match_offers(
        score=42,
        formalization={"ifu": "done", "rccm": "not_started", "cnss": "not_started"},
        user_profile={"years_active": 2, "sector": "textile", "has_bank_account": False},
        montant_souhaite=1_000_000,
        duree_mois=12,
    )
    assert result["compatible_count"] >= 1
    assert "ui_labels" in result
    # Résumé trilingue
    assert "text_yoruba" in result["summary"]
    assert result["summary"]["text_fon"] != ""
    assert result["summary"]["text_yoruba"] != ""
    # Badges trilingues sur les offres compatibles
    for o in result["compatible"]:
        assert "badge_label_fon" in o["match"]
        assert "badge_label_yoruba" in o["match"]
        assert o["product_name_fon"] != ""
        assert o["product_name_yoruba"] != ""
    print(f"  Matching: {result['compatible_count']} compatibles / {result['total_offers']} total")
    print(f"  Résumé FR: {result['summary']['text'][:80]}...")
    print(f"  Résumé FON: {result['summary']['text_fon'][:80]}...")
    print(f"  Résumé YOR: {result['summary']['text_yoruba'][:80]}...")


def test_marketplace_filtre():
    """P3 : filtrage par type et institution fonctionne."""
    micro = get_all_offers(type_filter="microfinance")
    assert len(micro["offers"]) >= 2
    ecobank = get_all_offers(institution_filter="Ecobank")
    assert len(ecobank["offers"]) >= 1
    assert all("Ecobank" in o["institution"] for o in ecobank["offers"])
    print(f"  Filtre microfinance: {len(micro['offers'])} offres")
    print(f"  Filtre Ecobank: {len(ecobank['offers'])} offres")


# ─────────────────────────────────────────────
# P3 — TEMPS RÉEL : Scraper + Notifications
# ─────────────────────────────────────────────

def test_scraper_sources_configured():
    """P3 Temps Réel : 7 sources configurées pour les 9 offres."""
    sources = get_sources_status()
    assert len(sources) == 7
    # Vérifier que toutes les institutions sont couvertes
    institutions = {s["institution"] for s in sources}
    assert "FNM" in institutions
    assert "Ecobank" in institutions
    assert "BOA" in institutions
    assert "PADME" in institutions
    assert "FECECAM" in institutions
    assert "Coris Bank" in institutions
    assert "FNPEEJ" in institutions
    # Vérifier que toutes les offres sont liées
    all_offer_ids = []
    for s in sources:
        all_offer_ids.extend(s["offers_linked"])
    assert len(all_offer_ids) == 9
    print(f"  Sources: {len(sources)} institutions configurées")
    for s in sources:
        print(f"    {s['institution']}: {s['pages_count']} pages, offres: {s['offers_linked']}")


def test_scraper_extract_financial_data():
    """P3 Temps Réel : extraction de données financières depuis du HTML."""
    html = """
    <div class="offre">
        <h2>Crédit PME Express</h2>
        <p>Taux : 12% à 18% l'an</p>
        <p>Montant : 500 000 FCFA à 10 000 000 FCFA</p>
        <p>Durée : 6 à 36 mois</p>
        <p>Autre durée possible : 2 ans</p>
    </div>
    """
    data = _extract_financial_data(html)
    assert 12.0 in data["taux"]
    assert 18.0 in data["taux"]
    assert 500_000 in data["montants"]
    assert 10_000_000 in data["montants"]
    assert 6 in data["durees"]
    assert 36 in data["durees"]
    assert 24 in data["durees"]  # 2 ans = 24 mois
    print(f"  Extraction HTML:")
    print(f"    Taux: {data['taux']}")
    print(f"    Montants: {data['montants']}")
    print(f"    Durées: {data['durees']}")


def test_notification_taux_baisse():
    """P3 Temps Réel : notification trilingue de baisse de taux."""
    change = {
        "type": "taux_change",
        "institution": "Ecobank",
        "offer_id": "ecobank_xpress",
        "field": "taux_annuel_min",
        "old_value": 12.0,
        "new_value": 9.5,
    }
    notif = generate_change_notification(change)
    assert notif["type"] == "good_news"
    assert "9.5%" in notif["text"]
    assert "Ecobank" in notif["text"]
    assert notif["text_fon"] != ""
    assert notif["text_yoruba"] != ""
    assert notif["sms_text"] != ""
    print(f"  Notification baisse taux:")
    print(f"    FR: {notif['text']}")
    print(f"    FON: {notif['text_fon']}")
    print(f"    YOR: {notif['text_yoruba']}")
    print(f"    SMS: {notif['sms_text']}")


def test_notification_nouvelle_offre():
    """P3 Temps Réel : notification trilingue de nouvelle offre."""
    change = {
        "type": "offer_added",
        "institution": "BCEAO",
        "offer_id": "bceao_pme",
    }
    notif = generate_change_notification(change)
    assert notif["type"] == "new_offer"
    assert "BCEAO" in notif["text"]
    assert "BCEAO" in notif["text_fon"]
    assert "BCEAO" in notif["text_yoruba"]
    print(f"  Notification nouvelle offre:")
    print(f"    FR: {notif['text']}")
    print(f"    FON: {notif['text_fon']}")
    print(f"    YOR: {notif['text_yoruba']}")


def test_notification_eligibilite():
    """P3 Temps Réel : notification trilingue d'éligibilité."""
    notif = generate_eligibility_notification(
        user_name="Adjara",
        offer_name="Crédit Express PADME",
        institution="PADME",
        reason="score_increase",
    )
    assert notif["type"] == "eligibility"
    assert "Adjara" in notif["text"]
    assert "Adjara" in notif["text_fon"]
    assert "Adjara" in notif["text_yoruba"]
    assert "PADME" in notif["sms_text"]
    print(f"  Notification éligibilité:")
    print(f"    FR: {notif['text']}")
    print(f"    FON: {notif['text_fon']}")
    print(f"    YOR: {notif['text_yoruba']}")


def test_digest_hebdomadaire():
    """P3 Temps Réel : résumé hebdomadaire trilingue."""
    changes = [
        {"type": "good_news", "institution": "Ecobank"},
        {"type": "good_news", "institution": "BOA"},
        {"type": "new_offer", "institution": "FNM"},
        {"type": "info", "institution": "PADME"},
    ]
    digest = build_digest(changes)
    assert "text_fon" in digest
    assert "text_yoruba" in digest
    assert digest["changes_count"] == 4
    print(f"  Digest hebdo:")
    print(f"    FR: {digest['text']}")
    print(f"    FON: {digest['text_fon']}")
    print(f"    YOR: {digest['text_yoruba']}")
    print(f"    SMS: {digest['sms_text']}")


# ─────────────────────────────────────────────
# EXÉCUTION
# ─────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        # Scoring
        ("Scoring - Informel", test_scoring_informel),
        ("Scoring - Maman Adjara", test_scoring_maman_adjara),
        ("Scoring - Formalisé", test_scoring_formalise),
        # Quiz / Diagnostic
        ("Quiz - Questions", test_quiz_questions),
        ("Quiz - Informel", test_quiz_informel),
        ("Quiz - Avancé", test_quiz_avance),
        ("Quiz - Formalisé", test_quiz_formalise),
        ("Checklist", test_checklist),
        ("Détail étape IFU", test_step_detail),
        # NLU Français
        ("NLU - Français vente", test_nlu_francais_vente),
        ("NLU - Français achat", test_nlu_francais_achat),
        # NLU Fon
        ("NLU - Fon", test_nlu_fon),
        ("NLU - Mixte fon/fr", test_nlu_mixed),
        # NLU Yoruba (NOUVEAU)
        ("NLU - Yoruba vente", test_nlu_yoruba_vente),
        ("NLU - Yoruba achat", test_nlu_yoruba_achat),
        # Simulateur crédit (NOUVEAU)
        ("Crédit - Informel", test_credit_simulator_informel),
        ("Crédit - Moyen", test_credit_simulator_moyen),
        ("Crédit - Formalisé", test_credit_simulator_formalise),
        ("Crédit - Impact actions", test_credit_score_impact),
        # Progression (NOUVEAU)
        ("Progression - Informel", test_score_progression_informel),
        ("Progression - Trilingue", test_score_progression_trilingue),
        # SMS/USSD (NOUVEAU)
        ("SMS - Questions", test_sms_diagnostic_questions),
        ("SMS - Diagnostic complet", test_sms_diagnostic_complet),
        ("SMS - Fon", test_sms_diagnostic_fon),
        ("SMS - Erreur", test_sms_diagnostic_erreur),
        ("USSD - Menu", test_ussd_menu),
        # P3 Place de Marché (NOUVEAU)
        ("P3 - Catalogue trilingue", test_marketplace_catalogue_trilingue),
        ("P3 - Détail i18n", test_marketplace_detail_i18n),
        ("P3 - Matching trilingue", test_marketplace_matching_trilingue),
        ("P3 - Filtres", test_marketplace_filtre),
        # P3 Temps Réel (NOUVEAU)
        ("P3 RT - Sources configurées", test_scraper_sources_configured),
        ("P3 RT - Extraction HTML", test_scraper_extract_financial_data),
        ("P3 RT - Notif baisse taux", test_notification_taux_baisse),
        ("P3 RT - Notif nouvelle offre", test_notification_nouvelle_offre),
        ("P3 RT - Notif éligibilité", test_notification_eligibilite),
        ("P3 RT - Digest hebdo", test_digest_hebdomadaire),
    ]

    passed = 0
    failed = 0

    print("\n" + "=" * 60)
    print("MPME Connect — Tests Services P3 + P4")
    print("=" * 60 + "\n")

    for name, test_fn in tests:
        try:
            print(f"[TEST] {name}")
            test_fn()
            print(f"  -> PASS\n")
            passed += 1
        except Exception as e:
            print(f"  -> FAIL: {e}\n")
            failed += 1

    print("=" * 60)
    print(f"Résultat: {passed} PASS / {failed} FAIL sur {len(tests)} tests")
    print("=" * 60)
