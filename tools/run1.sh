#!/bin/bash
# usage: run1.sh <chapter-dir> <NN-slug>      (scene text comes from work/chNN/scenes.tsv: "<NN-slug><TAB><scene>")
# Output goes to work/chNN/candidates/ . Review it (images.py), then accept/promote.
# The prompt is built by style.py --prompt: style prefix + "Scene: " + scene ({KEY} tokens from work/characters.json expanded) + work/chNN/picfix.json[slug].
# Provider = $IMAGE_PROVIDER, else unit.json style.imageProvider, else gemini; codex style references = unit.json style.refs (paths relative to the unit).
set -eu
CH="$(cd "$1" && pwd)"; NAME="$2"; T="$(cd "$(dirname "$0")" && pwd)"
NN="$(basename "$CH" | cut -c1-4)"; WORK="$(dirname "$CH")/work/$NN"
prompt=$(python3 "$T/style.py" "$CH" --prompt "$NAME") || exit 2
cfg=$(python3 "$T/style.py" "$CH" --config) || exit 2
export IMAGE_PROVIDER="${IMAGE_PROVIDER:-$(echo "$cfg" | head -1)}"
refs=(); while IFS= read -r r; do [ -n "$r" ] && refs+=("$r"); done < <(echo "$cfg" | tail -n +2)
"$T/gen3.sh" "$WORK/candidates" "$NAME" "$prompt" "${refs[@]+"${refs[@]}"}"
