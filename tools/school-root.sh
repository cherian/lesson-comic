#!/bin/bash
# Print the configured content root, or discover it from the current git checkout.
set -eu
exec python3 "$(dirname "$0")/school_root.py" "$@"
