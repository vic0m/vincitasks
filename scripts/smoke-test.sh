#!/usr/bin/env bash
set -euo pipefail
EXPECTED="$1"
for i in $(seq 1 20); do
  # -s sans -S : pas d'erreur brute de curl pendant que l'application démarre
  if BODY=$(curl -fs http://localhost:8000/health); then
    if echo "$BODY" | grep -q "\"version\":\"${EXPECTED}\""; then
      echo "OK : version ${EXPECTED} en ligne (essai $i)"; exit 0
    fi
    echo "Version inattendue : $BODY"; exit 1
  fi
  echo "Essai $i/20 : l'application démarre, nouvel essai dans 2 s..."
  sleep 2
done
echo "L'application ne répond pas"; exit 1
