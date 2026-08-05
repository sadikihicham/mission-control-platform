#!/usr/bin/env sh
# Lance la stack prod co-hébergée avec la combinaison exacte de fichiers Compose requise
# (base + prod + fronted) et refuse de démarrer sur une version Docker Compose trop ancienne
# pour supporter le tag de fusion `!override` (>= 2.24) — sans ce garde, un `!override` non
# reconnu est silencieusement ignoré et les ports/volumes/profiles dev réapparaissent en prod.
# Voir docs/DEPLOY_FRONTED.md.
set -e

cd "$(dirname "$0")/.."

REQUIRED="2.24.0"
ACTUAL="$(docker compose version --short)"
LOWEST="$(printf '%s\n%s\n' "$REQUIRED" "$ACTUAL" | sort -V | head -n1)"
if [ "$LOWEST" != "$REQUIRED" ]; then
	echo "refuse : Docker Compose >= $REQUIRED requis (tag !override), trouvé $ACTUAL" >&2
	exit 1
fi

if [ ! -f infra/.env.prod ]; then
	echo "refuse : infra/.env.prod introuvable (cp infra/.env.prod.example infra/.env.prod, puis remplir)" >&2
	exit 1
fi

docker network inspect caddy_net >/dev/null 2>&1 || docker network create caddy_net

# Compose prod (base + prod + fronted). La migration est une étape EXPLICITE, sauvegardée et annoncée,
# JAMAIS un effet de bord d'un démarrage de conteneur (incident 2026-08-05 : un `up`/redémarrage a
# migré la prod 0006→0016 en silence via l'entrypoint). Ordre : build → base saine → backup → migration → app.
DC="docker compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml -f infra/docker-compose.prod-fronted.yml --env-file infra/.env.prod"

# 1. Build des images app d'abord (la migration tourne dans l'image ag-api).
$DC build ag-api ag-web

# 2. Base d'abord, et ATTENDRE qu'elle soit saine (--wait, garanti par compose >= 2.24 exigé plus haut).
$DC up -d --wait postgres redis

# 3. Backup pré-migration (filet — l'incident du 05/08 a migré SANS backup). Échec = on n'avance pas.
#    ⚠️ à valider contre l'env prod réel (POSTGRES_USER/DB/PASSWORD du conteneur postgres).
mkdir -p "$HOME/mc-backups"
BACKUP="$HOME/mc-backups/mc-pre-migrate-$(date -u +%Y%m%d-%H%M%S).sql"
echo "→ backup pré-migration → $BACKUP"
$DC exec -T postgres sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$BACKUP" \
	|| { echo "refuse : backup pré-migration échoué — migration annulée" >&2; exit 1; }
[ -s "$BACKUP" ] || { echo "refuse : backup pré-migration VIDE — migration annulée" >&2; exit 1; }
# « non vide » ne prouve pas « complet » : un pg_dump interrompu (réseau, OOM) laisse un fichier tronqué
# mais non vide. Le format texte se termine par un marqueur — l'exiger ferme ce trou (filet, pas preuve absolue).
tail -n 5 "$BACKUP" | grep -q 'PostgreSQL database dump complete' \
	|| { echo "refuse : backup pré-migration INCOMPLET (marqueur de fin pg_dump absent) — migration annulée" >&2; exit 1; }

# 4. Migration EXPLICITE et ANNONCÉE (le cœur du correctif — plus jamais un effet de bord d'un boot).
echo "→ migrations (alembic upgrade head, étape explicite du deploy)"
$DC run --rm ag-api alembic upgrade head

# 5. Démarrer l'app (l'entrypoint prod vérifie seulement que le schéma est à head, ne migre pas).
#    `--wait` (compose >= 2.24, déjà exigé plus haut) : bloque jusqu'à healthy et retourne ≠0 si l'app
#    ne devient pas saine — sans lui, `up -d` sort 0 dès la CRÉATION du conteneur et un refus de boot
#    fail-closed (schéma désaligné, gate d'entrypoint) serait rapporté comme un deploy RÉUSSI.
exec $DC up -d --wait ag-api ag-web
