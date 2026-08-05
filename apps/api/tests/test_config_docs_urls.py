"""La doc interactive (/docs, /redoc, /openapi.json) est DÉSACTIVÉE hors dev.

Garde de config pure (`Settings.docs_urls`), sans DB ni app. Incident 2026-08-05 :
`api.ag.infinityauh.com/docs` + `/openapi.json` (59 routes) étaient servis PUBLIQUEMENT
sans auth. Ce test verrouille le failsafe code-level ; retirer le garde dans `config.py`
(re-servir la doc en prod) doit faire ROUGIR l'un des deux cas.
"""
from apps.api.core.config import Settings

_DISABLED = {"docs_url": None, "redoc_url": None, "openapi_url": None}


def test_docs_desactivees_hors_dev():
    # prod/staging/preprod + tout nom INCONNU (typo incluse) = non-dev → doc coupée.
    for env in ("prod", "production", "staging", "preprod", "inconnu-typo", ""):
        assert Settings(environment=env).docs_urls == _DISABLED, env


def test_docs_servies_en_dev():
    # Les seuls environnements RECONNUS comme dev/test gardent les défauts FastAPI.
    for env in ("development", "dev", "test", "testing", "local", "  DEV  "):
        assert Settings(environment=env).docs_urls == {}, env
