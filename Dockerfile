# ---------- Étape 1 : build (installation des dépendances) ----------
FROM python:3.12-slim AS build
WORKDIR /app
# On copie d'abord requirements.txt seul : tant qu'il ne change pas,
# Docker réutilise la couche des dépendances (cache des couches).
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- Étape 2 : image finale ----------
FROM python:3.12-slim

# Correctifs de sécurité Debian publiés après la construction de l'image de base
# (ex. CVE-2026-124851 sur libzstd1), puis nettoyage du cache apt pour garder l'image légère
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

# Utilisateur non root (UID 10001)
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
# On ne récupère que le résultat de l'étape build
COPY --from=build /install /usr/local
COPY app ./app
COPY wsgi.py .

# Version injectée au build (placée tard pour ne pas invalider le cache des dépendances)
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    VINCITASKS_DB=/tmp/vincitasks.db \
    PYTHONUNBUFFERED=1

USER 10001
EXPOSE 8000

# curl n'existe pas dans l'image slim : on interroge /health avec Python
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1

CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]
