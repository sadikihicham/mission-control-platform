"""Configuration centrale de l'API — chargée depuis l'environnement.

Noms d'env figés dans .mission-control/CONTRACTS.md (décisions verrouillées).
"""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Valeur par défaut des secrets partagés avec l'hôte SGI — publiquement lisible dans ce dépôt, donc
# elle n'authentifie personne. Sert de sentinelle aux gardes fail-closed (ADR-0010/0011).
SECRET_DEV_DEFAUT = "dev-insecure-change-me"
# Environnements où le défaut ci-dessus reste acceptable. Tout ce qui n'est PAS dans cette liste
# (`prod`, `staging`, `preprod`, ou une faute de frappe) est traité comme non-dev : la garde se
# resserre sur l'inconnu au lieu de se relâcher.
_ENVS_DEV = frozenset({"development", "dev", "test", "testing", "local"})


def _secret_absent(valeur: str) -> bool:
    """Un secret n'est réellement posé que s'il reste quelque chose après `strip()` ET que ce reste
    n'est pas la sentinelle du dépôt.

    Comparer la valeur BRUTE laisserait passer `dev-insecure-change-me\\n` : les fichiers `.env` et
    l'interpolation compose préservent espaces et sauts de ligne, donc un opérateur qui recopie la
    valeur par défaut obtient un secret « différent » de la sentinelle — et la garde s'ouvre sur
    exactement le scénario qu'elle existe pour fermer. Seule la DÉCISION est prise sur la valeur
    strippée ; la clé HMAC réelle reste la valeur brute, on ne réécrit pas le secret."""
    v = valeur.strip()
    return not v or v == SECRET_DEV_DEFAUT


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Identité
    app_name: str = "Project Mission Control API"
    environment: str = "development"

    # Infra (Contract — voir CONTRACTS.md)
    database_url: str = "postgresql+psycopg://mc:mc@postgres:5432/mission_control"
    redis_url: str = "redis://redis:6379/0"

    # Sécurité
    jwt_secret: str = "dev-insecure-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 12

    # Ingest heartbeat (Contract D)
    mc_ingest_token: str = "dev-ingest-token"

    # Agent Control V1 — sélection de l'adaptateur hôte (ADR-0001, contrat V1 §13).
    # `local` = mode embarqué/autonome résolu contre le registre DB (mc_installations
    # / mc_user_mappings). `jwt` = hôte réel (ADR-0010, ex. SGI) dont le JWT est
    # validé directement, sans passer par le JWT/les utilisateurs V0 de ce service.
    # Surchargeable via l'env MC_HOST_ADAPTER.
    mc_host_adapter: str = "local"

    # Adaptateur `jwt` (ADR-0010) : secret partagé avec la plateforme hôte pour
    # valider SES JWT (HS256, claims `sub`/`company_id`/`role`). Distinct de
    # `jwt_secret` ci-dessus, qui signe les JWT propres à ce service (V0).
    # Surchargeable via SGI_JWT_SECRET / SGI_JWT_ALGORITHM.
    sgi_jwt_secret: str = SECRET_DEV_DEFAUT
    sgi_jwt_algorithm: str = "HS256"

    # Pont d'activation par tenant (ADR-0011) : secret partagé HMAC pour vérifier
    # POST /integrations/sgi/subscription-events (webhook sortant SGI → bascule de
    # `mc_installations.status`). Distinct de sgi_jwt_secret (identité utilisateur)
    # — celui-ci authentifie un appel machine-à-machine, jamais un utilisateur.
    # Surchargeable via SGI_WEBHOOK_SECRET.
    sgi_webhook_secret: str = SECRET_DEV_DEFAUT

    @property
    def est_environnement_dev(self) -> bool:
        """Vrai seulement pour un environnement de développement/test RECONNU. Un nom inconnu
        (faute de frappe incluse) compte comme non-dev : les gardes se resserrent sur l'inconnu."""
        return self.environment.strip().lower() in _ENVS_DEV

    @property
    def docs_urls(self) -> dict[str, str | None]:
        """URLs de la doc interactive à passer à `FastAPI(**...)`.

        En dev/test : dict VIDE → FastAPI garde ses défauts (/docs, /redoc, /openapi.json).
        Hors dev (prod/staging/preprod/inconnu) : les TROIS sont désactivées (None). Ce cockpit
        interne de supervision n'a pas à publier son plan d'API. Incident 2026-08-05 :
        `api.ag.infinityauh.com/docs` + `/openapi.json` (59 routes) étaient servis PUBLIQUEMENT,
        sans auth. Ce garde est un failsafe AU NIVEAU DU CODE qui survit à une dérive infra — un
        domaine public rouvert par erreur au deploy (ce qui a précisément rouvert le trou le 05/08)
        ne réexpose plus la doc, indépendamment de la config Caddy. Défense en profondeur : le
        retrait d'Internet (Tailscale-only) reste le fix structurel, celui-ci en est le filet."""
        if self.est_environnement_dev:
            return {}
        return {"docs_url": None, "redoc_url": None, "openapi_url": None}

    @property
    def pont_sgi_configure(self) -> bool:
        """Le webhook entrant SGI (ADR-0011) est-il réellement authentifiable ?

        Sa route est montée SANS CONDITION (`main.py`) et n'a pas d'autre authentification que ce
        secret partagé. Tant qu'il porte la valeur du dépôt, quiconque la connaît peut forger une
        signature valide et suspendre un tenant — d'où la désactivation de la route hors dev."""
        return not _secret_absent(self.sgi_webhook_secret)

    @model_validator(mode="after")
    def _exige_le_secret_jwt_si_adaptateur_jwt(self) -> "Settings":
        """Refus au DÉMARRAGE si l'adaptateur hôte JWT est activé hors dev sans son secret.

        Contrairement au webhook (route désactivable), `MC_HOST_ADAPTER=jwt` est un choix explicite
        de l'opérateur : démarrer quand même signifierait accepter des JWT signés avec un secret
        public, donc laisser forger `role:admin` sur n'importe quel `company_id`. Il n'y a pas de
        mode dégradé acceptable — on refuse de démarrer.

        Le webhook, lui, n'est PAS traité ici : c'est une intégration optionnelle, bloquer tout le
        cockpit pour elle serait disproportionné (cf. `pont_sgi_configure`)."""
        # VIDE compte comme non posé, au même titre que le défaut : le compose de prod injecte
        # `${SGI_JWT_SECRET:-}` (chaîne vide quand l'opérateur n'a rien défini), et ne tester que
        # l'égalité au défaut laisserait passer ce cas — le plus probable en pratique.
        secret_absent = _secret_absent(self.sgi_jwt_secret)
        if (
            self.mc_host_adapter.strip().lower() == "jwt"
            and not self.est_environnement_dev
            and secret_absent
        ):
            raise ValueError(
                f"MC_HOST_ADAPTER=jwt en environnement '{self.environment}' sans SGI_JWT_SECRET "
                "réel (absent ou resté au défaut du dépôt) : n'importe qui pourrait forger un JWT "
                "hôte (role:admin, company_id arbitraire). Définis SGI_JWT_SECRET — la MÊME valeur "
                "que le JWT_SECRET de la plateforme hôte SGI."
            )
        return self

    # Ingest V1 (contrat V1 §8) : taille maximale d'un batch d'événements accepté
    # par POST /agent-control/v1/ingest/events. Au-delà → validation_error (422).
    mc_event_batch_max: int = 200

    # Contrôle P5 — file de commandes (contrat V1 §8, schéma solution §16).
    # Long poll borné de `GET /agent-control/v1/agent/commands` : durée maximale
    # d'attente serveur (secondes) quand aucune commande n'est livrable. Le client
    # peut demander moins via `?wait=`. Défaut 0 = réponse immédiate (les tests et
    # les producteurs bas-débit n'attendent pas). Surchargeable via l'env.
    mc_command_long_poll_seconds: int = 0
    # TTL par défaut d'une commande soumise (secondes) : au-delà, une commande
    # encore `queued|delivered` est marquée `expired` et n'est plus livrée.
    mc_command_default_ttl_seconds: int = 900
    # SLA par défaut d'une demande d'approbation (secondes) : au-delà, `expired`
    # (aucune décision positive possible — la commande liée est annulée).
    mc_approval_default_ttl_seconds: int = 3600
    # Effet appliqué quand AUCUNE politique ne correspond à `(agent, action)`.
    # `allow` (défaut) : la capacité `operate` gouverne déjà l'accès, les politiques
    # servent à restreindre/encadrer des actions ciblées. Basculer sur `deny` pour
    # un mode fail-closed strict (rien n'est autorisé sans politique explicite).
    mc_policy_default_effect: str = "allow"

    # Compatibilité Contract D (ADR-0002/0004) : autorise le secret global partagé
    # `MC_INGEST_TOKEN` pour l'enrôlement/heartbeat V0. True = compat maintenue (les
    # producteurs V0 fonctionnent inchangés). En production embarquée, désactiver
    # (fail-closed) pour n'accepter que les credentials individuels V1. N'affecte
    # PAS l'ingest V1, qui exige toujours un credential agent hashé.
    mc_global_ingest_enabled: bool = True

    # Rate-limit login (interne, hors CONTRACTS.md) : IP du peer TCP direct par défaut.
    # `X-Forwarded-For` n'est honoré que si ce peer figure ici (reverse proxy de
    # confiance placé devant l'API) — sinon un client peut forger l'en-tête pour
    # obtenir un nouveau compteur à chaque requête et contourner la limite. Vide par
    # défaut = ne jamais faire confiance à l'en-tête. Accepte des IP littérales ou des
    # noms résolus par DNS (ex. `["caddy"]` en prod co-hébergée, cf. auth._is_trusted_proxy
    # et docker-compose.prod-fronted.yml). Surchargeable via l'env TRUSTED_PROXIES (JSON).
    trusted_proxies: list[str] = []

    # Source des statuts du skill mission-control (fast-path lecture seule).
    # Alimente le dashboard tant que la pipeline DB/ingest (M3) n'est pas livrée.
    mc_status_dir: str = ".mission-control/status"
    mc_stale_seconds: int = 30

    # Intégration GitHub (optionnelle : augmente la limite de l'API GitHub).
    github_token: str | None = None

    # CORS (front Next.js). Plusieurs ports : Next bascule sur 3001/3002 si 3000
    # est occupé. Surchargeable via l'env CORS_ORIGINS (JSON).
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://localhost:3100",
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
