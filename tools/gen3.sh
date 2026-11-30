#!/bin/bash
# usage: gen3.sh <outdir> <NN-slug> "<full prompt>" [ref.webp|ref.png ...]
# Makes exactly ONE image and writes <outdir>/<NN-slug>.png. Never touches the chapter folder.
# Provider: $IMAGE_PROVIDER = gemini (default, Nano Banana via Gemini CLI) | codex (Codex CLI image tool; ref images = style references) | stub (tests).
# Exit codes: 0 ok, 2 bad args, 3 provider error, 4 not exactly one PNG, 5 QUOTA/BILLING/AUTH (callers must stop every stream).
set -u
OUT="$1"; NAME="$2"; PROMPT="${3//\'/}"; shift 3; REFS=("$@")
PROVIDER="${IMAGE_PROVIDER:-gemini}"
mkdir -p "$OUT" || exit 2
STAMP=$(date +%Y%m%d-%H%M%S)
# an earlier candidate of the same name is ARCHIVED to ../rejected/, never overwritten (a rejected try is evidence of what went wrong)
if [ -f "$OUT/$NAME.png" ]; then mkdir -p "$OUT/../rejected"; mv "$OUT/$NAME.png" "$OUT/../rejected/$NAME.$STAMP.png"; fi
T=$(mktemp -d "${TMPDIR:-/tmp}/lesson-comic.XXXXXX") || exit 2
LOG="$OUT/../logs"; mkdir -p "$LOG"; LO="$LOG/$NAME.$STAMP.out"; LE="$LOG/$NAME.$STAMP.err"
QUOTA='402|RESOURCE_EXHAUSTED|credits are depleted|insufficient_quota|quota exceeded|billing|rate limit exceeded for your plan|not logged in|Please log in|401 Unauthorized'
case "$PROVIDER" in
  gemini)
    export NANOBANANA_MODEL="${NANOBANANA_MODEL:-gemini-3-pro-image-preview}"
    ( cd "$T" && gemini --yolo "/generate '$PROMPT' --count=1" ) >"$LO" 2>"$LE"; rc=$? ;;
  codex)
    i=0; RL=""; for r in "${REFS[@]+"${REFS[@]}"}"; do i=$((i+1)); ext="${r##*.}"; cp "$r" "$T/ref$i.$ext"; RL="$RL ref$i.$ext"; done
    printf '%s' "$PROMPT" > "$T/prompt.txt"
    if [ -n "$RL" ]; then RT="Look at$RL first: they are pages from the same picture book. Match their art style exactly (ink outlines, light watercolor washes, the same palette and lighting); if the tool accepts reference images, pass them as style references. The people look as the prompt describes them; the references show the style only. "; else RT=""; fi
    ( cd "$T" && timeout 580 codex exec --skip-git-repo-check --sandbox workspace-write -C "$T" "${RT}Use your image generation tool to create exactly ONE image for the prompt in prompt.txt, used verbatim. Absolutely no text, letters or numbers anywhere; no border or margin; 16:9 landscape. Save it as out.png in the current directory. Do not create any other image file. Reply with the saved path." < /dev/null ) >"$LO" 2>"$LE"; rc=$?
    rm -f "$T"/ref* "$T/prompt.txt"
    if [ $rc -eq 0 ] && [ -f "$T/out.png" ]; then python3 -c "import sys; from PIL import Image; Image.open(sys.argv[1]).convert('RGB').resize((1376,768), Image.LANCZOS).save(sys.argv[1])" "$T/out.png" || rc=3; fi ;;
  stub)
    python3 -c "import sys,hashlib; from PIL import Image; h=hashlib.md5(sys.argv[2].encode()).digest(); Image.new('RGB',(1376,768),(h[0],h[1],h[2])).save(sys.argv[1])" "$T/out.png" "$NAME" >"$LO" 2>"$LE"; rc=$?
    [ -n "${STUB_FAIL:-}" ] && [[ "$NAME" == $STUB_FAIL ]] && { rm -f "$T/out.png"; echo "stub: 402 RESOURCE_EXHAUSTED" >>"$LE"; rc=1; }
    [ -n "${STUB_ERR:-}" ] && [[ "$NAME" == $STUB_ERR ]] && { rm -f "$T/out.png"; echo "stub: ordinary failure" >>"$LE"; rc=1; }
    sleep "${STUB_SLEEP:-0}" ;;
  *) echo "FAIL $NAME: unknown IMAGE_PROVIDER $PROVIDER"; rm -rf "$T"; exit 2 ;;
esac
if grep -qiE "$QUOTA" "$LE" "$LO" 2>/dev/null && [ ! -f "$T/out.png" ] && ! ls "$T"/*.png >/dev/null 2>&1; then echo "QUOTA $NAME: $PROVIDER quota/billing/auth error (see $LE): stop all generation"; rm -rf "$T"; exit 5; fi
if [ $rc -ne 0 ]; then echo "FAIL $NAME: $PROVIDER exit $rc (see $LE)"; rm -rf "$T"; exit 3; fi
N=$(find "$T" -name '*.png' -type f | wc -l | tr -d ' ')
if [ "$N" -ne 1 ]; then echo "FAIL $NAME: expected 1 PNG, found $N:"; find "$T" -name '*.png' -type f | sed 's/^/  /'; echo "(left in $T)"; exit 4; fi
mv "$(find "$T" -name '*.png' -type f)" "$OUT/$NAME.png" && echo "OK $NAME -> $OUT/$NAME.png" && rm -rf "$T"
