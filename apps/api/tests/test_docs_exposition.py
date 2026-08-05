"""Garde d'exposition : la documentation interactive n'existe QUE hors production.

Constaté le 2026-08-05 — `/docs`, `/redoc` et `/openapi.json` étaient servis publiquement et **sans
authentification** sur `api.ag.<domaine>`. Les routes métier étaient bien protégées (aucune donnée ne
fuyait), mais la surface complète de l'API — routes, schémas, paramètres — était énumérable par
n'importe qui : de la reconnaissance offerte sur un cockpit interne sans consommateur public.

Ce test verrouille les DEUX sens. Fermer sans vérifier l'ouverture ferait passer une garde qui casse
le confort de développement ; l'inverse laisserait la fermeture se faire désactiver sans bruit.
"""
import importlib

import pytest
from fastapi.testclient import TestClient

import apps.api.main as main_module
from apps.api.core.config import settings

ROUTES_DOC = ("/docs", "/redoc", "/openapi.json")


def test_doc_servie_en_dev():
    assert settings.est_environnement_dev, (
        "prémisse du test : l'environnement de test doit être un dev reconnu, sinon "
        "ce test vérifierait l'ouverture dans un environnement où elle n'est pas attendue"
    )
    client = TestClient(main_module.app)
    for route in ROUTES_DOC:
        assert client.get(route).status_code == 200, route


@pytest.fixture
def app_prod(monkeypatch):
    """Reconstruit l'app avec un environnement de production, puis restaure.

    On recharge `main.py` plutôt que de recalculer la décision dans le test : c'est le CÂBLAGE réel
    qui est vérifié. Un test qui ré-implémenterait la condition passerait même si `FastAPI(...)`
    cessait de la lire.
    """
    monkeypatch.setattr(settings, "environment", "prod")
    importlib.reload(main_module)
    yield main_module.app
    monkeypatch.undo()
    importlib.reload(main_module)


def test_doc_fermee_hors_dev(app_prod):
    # La mutation a-t-elle réellement pris ? Sans cette assertion, un rechargement sans effet
    # rendrait le test vert pour la mauvaise raison.
    assert not settings.est_environnement_dev
    assert app_prod.docs_url is None
    assert app_prod.redoc_url is None
    assert app_prod.openapi_url is None

    client = TestClient(app_prod)
    for route in ROUTES_DOC:
        assert client.get(route).status_code == 404, route


def test_environnement_inconnu_ferme_la_doc(monkeypatch):
    """Un `ENVIRONMENT` mal orthographié doit FERMER la doc, jamais l'ouvrir.

    C'est la raison d'être du choix de `est_environnement_dev` plutôt qu'un test `== "prod"` :
    un `ENVIRONMENT=prod-eu` ou une faute de frappe ne doit pas rouvrir l'exposition.
    """
    monkeypatch.setattr(settings, "environment", "producton")  # faute volontaire
    assert not settings.est_environnement_dev
    importlib.reload(main_module)
    try:
        assert main_module.app.openapi_url is None
    finally:
        monkeypatch.undo()
        importlib.reload(main_module)
