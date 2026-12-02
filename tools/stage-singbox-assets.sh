#!/bin/sh
set -eu
mkdir -p dist/assets
while IFS= read -r tag; do
  [ -z "$tag" ] && continue
  case "$tag" in
    '#'*) continue ;;
  esac
  kind=$(printf '%s\n' "$tag" | cut -d- -f1)
  rest=$(printf '%s\n' "$tag" | cut -d- -f2-)
  if [ "$kind" = "geosite" ]; then
    src="dist/singbox/$rest.domain.srs"
  else
    src="dist/singbox/$rest.ip.srs"
  fi
  cp "$src" "dist/assets/$tag.srs"
done < tools/singbox-asset-tags.txt
echo "staged: $(ls -1 dist/assets | wc -l)"
