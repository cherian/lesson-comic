#!/bin/bash
# Verifies everything the lesson-comic tools need. Exits 1 if anything is missing.
# usage: check-prereqs.sh [--provider gemini|codex|stub]   (default gemini; a unit's provider is style.imageProvider in unit.json)
T="$(cd "$(dirname "$0")" && pwd)"; bad=0; PROVIDER=gemini
[ "${1:-}" = "--provider" ] && PROVIDER="$2"
chk() { if eval "$2" >/dev/null 2>&1; then echo "ok    $1"; else echo "MISSING $1 -> $3"; bad=1; fi; }
chk "Claude Code" "command -v claude" "install Claude Code"
chk "Codex CLI (content reviews)" "command -v codex" "install the Codex CLI"
for tool in git bash zip unzip cpio; do chk "$tool" "command -v $tool" "install $tool"; done
if [ "$PROVIDER" = gemini ]; then
  chk "gemini CLI" "command -v gemini" "install the Gemini CLI"
  chk "nanobanana extension" "ls ~/.gemini/extensions/nanobanana" "gemini extensions install https://github.com/gemini-cli-extensions/nanobanana"
  chk "GEMINI_API_KEY" '[ -n "$GEMINI_API_KEY" ]' "export GEMINI_API_KEY=..."
elif [ "$PROVIDER" = codex ]; then
  chk "codex CLI" "command -v codex" "install the Codex CLI"
  chk "codex image_generation feature" "codex features list | grep -E '^image_generation +[a-z ]+ +true'" "codex features enable image_generation"
fi
chk "pdftotext" "command -v pdftotext" "brew install poppler"
chk "timeout" "command -v timeout" "brew install coreutils; add its gnubin directory to PATH if needed"
chk "cwebp" "command -v cwebp" "brew install webp"
chk "python3 + Pillow" 'python3 -c "import PIL"' "pip3 install pillow"
chk "node" "command -v node" "install Node.js"
chk "npm" "command -v npm" "install npm with Node.js"
chk "map packages" "[ -d '$T/node_modules/world-atlas' ]" "cd '$T' && npm ci"
chk "Playwright" "node -e \"require('$T/pw.js')\"" "cd '$T' && npm install --no-save playwright@1.58.2 && npx playwright install chromium"
chk "Chromium launches" "node -e \"(async()=>{const {playwright:p}=require('$T/pw.js'); const b=await p.chromium.launch(); await b.close();})().catch(()=>process.exit(1))\"" "npx playwright install chromium"
[ $bad -eq 0 ] && echo "ALL PREREQUISITES OK" || { echo "SOME PREREQUISITES MISSING"; exit 1; }
