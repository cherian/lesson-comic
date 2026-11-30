#!/bin/bash
# Synthetic security regressions; no source books or school checkout required.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
python3 "$D/test_security.py"
node "$D/test_security.js"
echo "security tests: passed"
