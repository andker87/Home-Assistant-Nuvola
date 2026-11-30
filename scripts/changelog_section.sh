#!/usr/bin/env bash
# Stampa la sezione di CHANGELOG.md per la versione indicata; errore se manca.
set -euo pipefail
version="$1"
notes=$(awk -v v="$version" '
  /^## / { inside = index($0, "## [" v "]") == 1; next }
  inside
' CHANGELOG.md)
if [ -z "$(echo "$notes" | tr -d '[:space:]')" ]; then
  echo "CHANGELOG.md non ha una sezione per la versione $version" >&2
  exit 1
fi
echo "$notes"
