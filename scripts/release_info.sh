#!/usr/bin/env bash
# Legge la versione dal manifest, la valida e stampa le variabili per la release.
#   0.3.0    -> release stabile
#   0.3.0b1  -> beta (pre-release su GitHub, visibile in HACS solo con le beta attive)
set -euo pipefail
version=$(jq -r .version custom_components/nuvola/manifest.json)
if [[ ! "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+(b[0-9]+)?$ ]]; then
  echo "Versione '$version' non valida: usa 1.2.3 oppure 1.2.3b1 per una beta" >&2
  exit 1
fi
prerelease=false
[[ "$version" == *b* ]] && prerelease=true
echo "version=$version"
echo "tag=v$version"
echo "prerelease=$prerelease"
