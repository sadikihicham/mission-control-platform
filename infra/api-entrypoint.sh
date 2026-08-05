#!/usr/bin/env sh
# Entrypoint API : en DEV migre la base ; en PROD la migration est une étape EXPLICITE du deploy
# (`infra/deploy-prod.sh`), JAMAIS un effet de bord d'un démarrage de conteneur — un `docker compose up`
# / redémarrage a migré la prod 0006→0016 en silence le 2026-08-05. En prod l'entrypoint VÉRIFIE
# seulement que le schéma est à head et refuse de démarrer sinon. Puis seed (dev/test only) et uvicorn.
set -e

# Comparaison insensible à la casse + préfixe (aligné sur apps/api/routers/auth.py qui fait
# `.lower().startswith("prod")` côté Python) : évite qu'une future valeur "production"/"PROD"
# passe le check applicatif mais rate ce check shell (et réintroduise le seed démo + --reload).
is_prod() {
	case "$(printf '%s' "${ENVIRONMENT:-}" | tr '[:upper:]' '[:lower:]')" in
		prod*) return 0 ;;
		*) return 1 ;;
	esac
}

if is_prod; then
	# PROD : ne migre JAMAIS au boot (incident 2026-08-05). Vérifie que le schéma est déjà à head ;
	# refuse de démarrer sinon (schéma/code désalignés = fail-closed, bruyant). La migration prod est
	# une étape explicite et sauvegardée de `infra/deploy-prod.sh`.
	# La gate suppose un head UNIQUE. 0 head (alembic cassé / layout d'image refactoré → `head_rev`
	# vide des deux côtés = faux-vert) ou >1 (multi-head après un merge foireux → `head -1` non
	# déterministe) = config non fiable → refus explicite plutôt qu'un démarrage à l'aveugle.
	# `|| true` : `grep -c` sort code 1 quand le compte est 0 (aucun match) ; sans lui, `set -e`
	# tuerait le script sur l'assignation AVANT le refus explicite ci-dessous — fail-closed muet au
	# lieu de bruyant, précisément dans le cas (0 head) que le message vise. grep a déjà imprimé "0".
	head_count="$(alembic heads 2>/dev/null | grep -cE '[0-9]{4}_[0-9a-z_]+' || true)"
	if [ "$head_count" != 1 ]; then
		echo "🔴 [entrypoint] alembic heads = $head_count (attendu 1) — migrations non fiables, refus." >&2
		exit 1
	fi
	head_rev="$(alembic heads 2>/dev/null | grep -oE '[0-9]{4}_[0-9a-z_]+' | head -1)"
	# ⚠️ DISTINGUER « base injoignable » de « schéma en retard ». `alembic current` interroge la DB :
	# au boot (reboot du VPS, `docker start ag-api` qui ignore `depends_on`), Postgres peut n'être pas
	# encore prêt. Avaler cet échec (`2>/dev/null` → sortie vide) le ferait lire « migrations EN ATTENTE »
	# → exit 1 → api couchée (`RestartPolicy=no`) : on troquerait une migration silencieuse contre une
	# INDISPONIBILITÉ silencieuse (le symétrique du bug corrigé). On attend donc la base (borné, ~30 s),
	# puis on juge sur le CODE DE SORTIE : échec = injoignable (message distinct) ; succès = état réel du
	# schéma (DB joignable mais à AUCUNE révision = exit 0 + sortie vide = vraiment « en attente »).
	current_out=""
	reachable=0
	i=0
	while [ "$i" -lt 30 ]; do
		if current_out="$(alembic current 2>&1)"; then
			reachable=1
			break
		fi
		i=$((i + 1))
		sleep 1
	done
	if [ "$reachable" != 1 ]; then
		echo "🔴 [entrypoint] base INJOIGNABLE après ${i}s — impossible de juger le schéma. Refus." >&2
		echo "🔴 (Ce n'est PAS une migration en attente : vérifier Postgres / l'ordre de démarrage ;" >&2
		echo "🔴  NE PAS lancer de migration à l'aveugle.)" >&2
		exit 1
	fi
	current="$(printf '%s' "$current_out" | grep -oE '[0-9]{4}_[0-9a-z_]+' | head -1)"
	if [ "$current" != "$head_rev" ]; then
		echo "🔴 [entrypoint] migrations EN ATTENTE en prod (current='$current' head='$head_rev')." >&2
		echo "🔴 Le deploy doit migrer AVANT de démarrer l'app (alembic upgrade head, étape explicite)." >&2
		echo "🔴 Refus de démarrer sur un schéma désaligné." >&2
		exit 1
	fi
	echo "[entrypoint] prod : schéma déjà à head ($head_rev) — pas d'auto-migrate au boot."
else
	echo "[entrypoint] alembic upgrade head (dev/test)"
	alembic upgrade head
fi

if is_prod; then
	echo "[entrypoint] ENVIRONMENT=prod → seed démo sauté (aucun compte demo@infinity.ae en prod)"
else
	echo "[entrypoint] seed (idempotent)"
	python -m apps.api.seed || echo "[entrypoint] seed ignoré"
fi

if is_prod; then
	echo "[entrypoint] uvicorn (prod, sans --reload)"
	exec uvicorn apps.api.main:app --host 0.0.0.0 --port 8000
else
	echo "[entrypoint] uvicorn --reload (dev)"
	exec uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 --reload
fi
