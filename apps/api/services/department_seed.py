"""Fixture des agents démo « départements métier » (CEO, Finance, Marketing, ...).

Contrairement à `project_seed.py` (vitrine de l'orchestration de CE dépôt, modules
techniques M0..M22), cette fixture peuple la vue Depts.tsx avec un organigramme
d'entreprise pour la démo. Volontairement restreinte aux VRAIS départements d'une
société (Direction/CEO, Finance, Marketing, RH, Vente & Achat — cf. la liste blanche
`COMPANY_DEPARTMENTS` de Depts.tsx qui filtre la vue en conséquence) : pas de
"Produit"/"Support client" ni des modules techniques M0..M22, qui n'en sont pas.
On réutilise volontairement le champ `agents.module`, seul mécanisme de regroupement
déjà lu par le frontend — pas de mock déconnecté côté React. Consommée par
`seed.py::_seed_departments` (idempotent, `agent_key` préfixé "demo-dept-").
"""

DEPARTMENTS_DEMO = [
    {
        "module": "Direction (CEO)",
        "agents": [
            {
                "key": "ceo-01",
                "label": "Assistant stratégie",
                "state": "working",
                "task": "Prépare la synthèse du comité de direction Q3",
                "progress": 62,
            },
            {
                "key": "ceo-02",
                "label": "Veille concurrentielle",
                "state": "idle",
                "task": "Veille marché — dernier rapport envoyé",
                "progress": 100,
                "age_min": 180,
            },
            {
                "key": "ceo-03",
                "label": "Revue budgétaire annuelle",
                "state": "blocked",
                "task": "Revue budgétaire 2027",
                "blocker": "En attente de validation CFO",
                "progress": 40,
                "age_min": 20,
            },
        ],
    },
    {
        "module": "Finance",
        "agents": [
            {
                "key": "finance-01",
                "label": "Clôture mensuelle",
                "state": "working",
                "task": "Clôture comptable juillet 2026",
                "progress": 78,
                "tasks_done": 7,
                "tasks_total": 9,
            },
            {
                "key": "finance-02",
                "label": "Rapprochement bancaire",
                "state": "done",
                "task": "Rapprochement bancaire juillet",
                "progress": 100,
                "age_min": 240,
            },
            {
                "key": "finance-03",
                "label": "Relances impayés",
                "state": "blocked",
                "task": "Relance client Delta Corp",
                "blocker": "Attente retour service juridique",
                "progress": 55,
                "age_min": 45,
            },
            {
                "key": "finance-04",
                "label": "Prévisionnel budgétaire",
                "state": "idle",
                "task": "Prévisionnel 2027 — en file",
                "progress": 10,
                "age_min": 400,
            },
        ],
    },
    {
        "module": "Marketing",
        "agents": [
            {
                "key": "marketing-01",
                "label": "Campagne LinkedIn Q3",
                "state": "working",
                "task": "Optimisation campagne Ads LinkedIn",
                "progress": 45,
                "tasks_done": 3,
                "tasks_total": 8,
            },
            {
                "key": "marketing-02",
                "label": "A/B test landing page",
                "state": "working",
                "task": "Test variante CTA page pricing",
                "progress": 30,
            },
            {
                "key": "marketing-03",
                "label": "Newsletter mensuelle",
                "state": "done",
                "task": "Newsletter août envoyée (12k destinataires)",
                "progress": 100,
                "age_min": 600,
            },
            {
                "key": "marketing-04",
                "label": "Étude de marché GCC",
                "state": "error",
                "task": "Étude de marché — échec collecte data",
                "blocker": "API du panel indisponible",
                "progress": 65,
                "age_min": 15,
            },
        ],
    },
    {
        "module": "Vente & Achat",
        "agents": [
            {
                "key": "ventes-01",
                "label": "Prospection SDR",
                "state": "working",
                "task": "Prospection secteur santé — 40 appels/semaine",
                "progress": 55,
            },
            {
                "key": "ventes-02",
                "label": "Suivi pipeline CRM",
                "state": "idle",
                "task": "Pipeline Q3 à jour",
                "progress": 100,
                "age_min": 90,
            },
            {
                "key": "ventes-03",
                "label": "Relance devis",
                "state": "blocked",
                "task": "Devis #4521 en attente retour client",
                "blocker": "Client injoignable depuis 5 jours",
                "progress": 80,
                "age_min": 30,
            },
            {
                "key": "ventes-04",
                "label": "Reporting commercial",
                "state": "done",
                "task": "Reporting commercial juillet livré",
                "progress": 100,
                "age_min": 500,
            },
        ],
    },
    {
        "module": "RH",
        "agents": [
            {
                "key": "rh-01",
                "label": "Recrutement Dev Backend",
                "state": "working",
                "task": "Sourcing + entretiens Dev Backend Senior",
                "progress": 40,
            },
            {
                "key": "rh-02",
                "label": "Onboarding nouveaux arrivants",
                "state": "done",
                "task": "Onboarding session août terminé",
                "progress": 100,
                "age_min": 420,
            },
            {
                "key": "rh-03",
                "label": "Campagne annuelle entretiens",
                "state": "idle",
                "task": "Entretiens annuels — planification",
                "progress": 15,
                "age_min": 200,
            },
        ],
    },
]
