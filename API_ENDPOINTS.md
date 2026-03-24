# MPME Connect — API Endpoints pour le Frontend

**Base URL :** `http://localhost:8000`
**Docs interactives (Swagger) :** `http://localhost:8000/docs`
**Toutes les réponses sont en JSON. Le CORS est activé.**

---

## 1. SCORING — Score de maturité MPME

### `POST /api/v1/scoring`
Calcule le score sur 100 points (6 dimensions).

**Body :**
```json
{
  "user": {
    "sector_views": 5,
    "years_active": 3,
    "declared_revenue": 300000
  },
  "transactions": [
    {
      "type": "vente",
      "amount": 8000,
      "category": "textile",
      "date": "2026-03-20T10:30:00"
    }
  ],
  "formalization": {
    "ifu": "not_started",
    "rccm": "not_started",
    "cnss": "not_started"
  },
  "app_sessions": 20
}
```

**Réponse :**
```json
{
  "total_score": 41.8,
  "level": {
    "name": "Intermédiaire",
    "color": "yellow",
    "description": "Vous avez les bases..."
  },
  "details": {
    "comptabilite": { "score": 15, "max": 30, "detail": "...", "sub": {...} },
    "formalisation": { "score": 0, "max": 25, "detail": "...", "sub": {...} },
    "secteur": { "score": 3.8, "max": 15 },
    "anciennete": { "score": 6, "max": 10 },
    "coherence": { "score": 10, "max": 10 },
    "engagement": { "score": 6.7, "max": 10 }
  },
  "recommendations": [...],
  "eligible_credit_types": [
    { "type": "microfinance", "institutions": ["FECECAM", "PADME"], "montant_range": "50 000 - 2 000 000 FCFA" }
  ],
  "calculated_at": "2026-03-24T..."
}
```

---

### `POST /api/v1/scoring/progression`
Score actuel + simulation "si je fais X, mon score passe à Y".
**Même body que `/scoring`.**

**Réponse (en plus du score) :**
```json
{
  "score": { ... },
  "progression": {
    "current_score": 13,
    "potential_max": 77,
    "actions": [
      {
        "id": "ifu",
        "action": "Obtenir l'IFU",
        "action_fon": "Yí IFU towe",
        "action_yoruba": "Gba IFU rẹ",
        "gain_points": 10,
        "new_score": 23,
        "effort": "facile",
        "effort_label": "Gratuit, 24-72h",
        "unlocks": ["Microfinance (50K - 2M FCFA)"]
      }
    ],
    "optimal_path": {
      "steps": [
        { "step": 1, "action": "Enregistrer vos transactions...", "gain": "+15 pts", "score_after": 28 },
        { "step": 2, "action": "Obtenir l'IFU", "gain": "+10 pts", "score_after": 38 },
        { "step": 3, "action": "Mettre à jour votre CA", "gain": "+10 pts", "score_after": 48 }
      ],
      "message": "En suivant ces 3 étapes, votre score passe de 13 à 48/100.",
      "message_fon": "Nú a wà afɔ 3 elɔ lɛ ɔ, score towe ná gosin 13 yì 48/100."
    }
  }
}
```

---

## 2. DIAGNOSTIC — Quiz de formalisation

### `GET /api/v1/diagnostic/quiz`
Retourne les 5 questions (français + fon).

**Réponse :**
```json
{
  "title": "Diagnostic de formalisation",
  "total_questions": 5,
  "questions": [
    {
      "id": "q1_ifu",
      "question": "Avez-vous un Identifiant Fiscal Unique (IFU) ?",
      "question_fon": "A ɖó IFU (numéro contribution) à ?",
      "options": [
        { "value": "done", "label": "Oui, j'ai mon IFU", "label_fon": "Ɛ̌, un ɖó IFU ce", "points": 20 },
        { "value": "pending", "label": "C'est en cours", "label_fon": "É ɖo wìwà mɛ", "points": 8 },
        { "value": "not_started", "label": "Non, pas encore", "label_fon": "Eǒ, un ma ɖó ǎ", "points": 0 },
        { "value": "unknown", "label": "Je ne sais pas ce que c'est", "label_fon": "Un tuùn nǔ e é nyí é ǎ", "points": 0 }
      ]
    }
  ]
}
```

### `POST /api/v1/diagnostic/quiz`
Évalue les réponses du quiz.

**Body :**
```json
{
  "q1_ifu": "done",
  "q2_rccm": "pending",
  "q3_cnss": "not_started",
  "q4_comptabilite": "notebook",
  "q5_compte_bancaire": "mobile_money"
}
```

**Valeurs possibles :**
- q1_ifu : `done`, `pending`, `not_started`, `unknown`
- q2_rccm : `done`, `pending`, `not_started`, `unknown`
- q3_cnss : `done`, `pending`, `not_started`, `no_employees`
- q4_comptabilite : `app_or_software`, `notebook`, `memory`, `none`
- q5_compte_bancaire : `bank_account`, `mobile_money`, `personal`, `none`

**Réponse :**
```json
{
  "score": 55,
  "level": {
    "name": "En cours",
    "color": "yellow",
    "message": "Vous avez commencé la formalisation...",
    "message_fon": "A ko bɛ́ ali ɔ..."
  },
  "formalization_status": {
    "ifu": "done",
    "rccm": "pending",
    "cnss": "not_started",
    "comptabilite": "pending",
    "compte_bancaire": "pending"
  },
  "recommendations": [
    {
      "priority": 1,
      "step": "rccm",
      "title": "Finalisez votre RCCM",
      "title_fon": "Wlán azɔ̌ towe ɖo Registre du Commerce jí",
      "impact": "Existence légale + accès aux crédits bancaires",
      "cost": "15 000 à 50 000 FCFA",
      "delay": "24 à 72h",
      "online": { "url": "https://monentreprise.bj", "instructions": "..." },
      "physical_locations": [
        { "lieu": "APIEx Cotonou", "adresse": "...", "telephone": "..." }
      ]
    }
  ],
  "next_step": { ... },
  "summary": {
    "text": "Vous avez fait 1 étape(s)...",
    "text_fon": "A ko wà afɔ 1...",
    "steps_done": 1,
    "steps_total": 5
  }
}
```

---

### `POST /api/v1/diagnostic/checklist`
Checklist interactive avec statuts.

**Body :**
```json
{
  "ifu": "done",
  "rccm": "pending",
  "cnss": "not_started",
  "comptabilite": "pending",
  "compte_bancaire": "not_started"
}
```

**Réponse :** tableau de 5 étapes avec `id`, `name`, `status`, `cost`, `delay`, `url`, `tip`.

---

### `GET /api/v1/diagnostic/step/{step_id}`
Guide complet d'une étape. `step_id` = `ifu`, `rccm`, `cnss`, `comptabilite`, `compte_bancaire`

**Réponse :** documents requis, démarche en ligne (URL), démarches physiques (adresses, téléphones, horaires à Cotonou, Porto-Novo, Parakou), coût, délai, conseil.

---

## 3. NLU — Saisie vocale / texte → Transaction

### `POST /api/v1/nlu/extract`
Extraction brute d'entités.

**Body :**
```json
{ "text": "j'ai vendu 3 sacs de riz à 5000 francs" }
```

**Réponse :**
```json
{
  "type": "vente",
  "amount": 5000,
  "currency": "FCFA",
  "category": "alimentation",
  "product": "riz",
  "quantity": 3,
  "unit": "sacs",
  "confidence": 0.92,
  "detected_language": "fr"
}
```

Fonctionne aussi en **fon** (`"un sa tomátì gò atɔ̀n 15000"`) et **yoruba** (`"mo tà ẹja àpò ẹ̀ta 10000"`).

---

### `POST /api/v1/nlu/transaction`
Texte → transaction prête à insérer + message de confirmation trilingue.

**Body :**
```json
{ "text": "j'ai vendu 3 sacs de riz à 5000 francs" }
```

**Réponse :**
```json
{
  "transaction": {
    "type": "vente",
    "amount": 5000,
    "category": "alimentation",
    "description": "3 sacs de riz",
    "source": "text"
  },
  "entities": { ... },
  "needs_confirmation": false,
  "confirmation_message": {
    "text": "Vous avez vendu pour 5 000 FCFA ?",
    "language": "fr",
    "options": [
      { "value": "confirm", "label": "Oui / Ɛ̌ / Bẹ́ẹ̀ ni" },
      { "value": "edit", "label": "Modifier / Ðyɔ / Ṣàtúnṣe" },
      { "value": "cancel", "label": "Annuler / Gbɛ́ / Fagilé" }
    ]
  }
}
```

> Si `needs_confirmation: true` (confiance < 70%), afficher le message de confirmation avant d'enregistrer.

---

## 4. CRÉDIT — Simulation et comparaison

### `POST /api/v1/credit/simulate`
Simule les crédits accessibles avec mensualités.

**Body :**
```json
{
  "score": 45,
  "formalization": { "ifu": "done", "rccm": "not_started", "cnss": "not_started" },
  "montant_souhaite": 2000000,
  "duree_mois": 12
}
```

**Réponse :**
```json
{
  "montant_demande": 2000000,
  "nombre_offres": 2,
  "offres_accessibles": [
    {
      "type": "microfinance",
      "name": "Crédit Microfinance",
      "garantie": "Caution solidaire ou épargne préalable (10-20%)",
      "simulations": [
        {
          "institution": "PADME",
          "montant": 2000000,
          "duree_mois": 12,
          "taux_range": "15% - 22%",
          "mensualite_min": 180517,
          "mensualite_max": 187189,
          "cout_total_min": 2166204,
          "cout_total_max": 2246268
        }
      ],
      "meilleure_offre": { ... }
    }
  ],
  "offres_non_accessibles": [
    {
      "type": "credit_bancaire",
      "name": "Crédit Bancaire",
      "blockers": ["Score insuffisant (45 < 60)", "RCCM requis"],
      "comment_debloquer": "Enregistrez vos transactions... Immatriculez votre entreprise sur monentreprise.bj..."
    }
  ],
  "conseil": {
    "text": "Bonne nouvelle ! Avec votre score de 45/100, vous pouvez accéder au Crédit PME...",
    "text_fon": "Wɛn ɖagbe! ..."
  }
}
```

---

### `POST /api/v1/credit/impact`
"Si je fais l'IFU, quels crédits je débloque ?"

**Body :**
```json
{
  "current_score": 35,
  "formalization": { "ifu": "not_started", "rccm": "not_started", "cnss": "not_started" },
  "montant_souhaite": 5000000
}
```

**Réponse :** liste d'actions avec `score_gain`, `new_credits`, `credits_debloques` (trilingue FR/Fon/Yoruba).

---

## 5. SMS / USSD — Mode dégradé (sans app)

### `POST /api/v1/sms/diagnostic`
Traite un SMS entrant.

**Body :**
```json
{ "text": "DIAG 1 3 1 2 4", "sender": "+22997001234" }
```

- `"DIAG"` → renvoie les questions
- `"DIAG 1 3 1 2 4"` → résultat complet

**Réponse :**
```json
{
  "type": "result",
  "sms_response": "MPME Connect - Score: 50%\nNiveau: En cours\nProchaine etape: ...\nLien: https://monentreprise.bj",
  "sms_response_fon": "MPME Connect - Score: 50%\nAyi: ...",
  "sms_followup": "Vos prochaines etapes:\n1. ...\n2. ...",
  "full_result": { ... }
}
```

---

### `POST /api/v1/sms/ussd`
Menu USSD étape par étape.

**Body :**
```json
{ "step": 0, "answers": [], "input": null }
```

Puis à chaque interaction :
```json
{ "step": 1, "answers": [], "input": 1 }
{ "step": 2, "answers": [1], "input": 3 }
...
{ "step": 6, "answers": [1, 3, 1, 2, 4], "input": null }
```

---

## Lancer le backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Swagger : http://localhost:8000/docs
