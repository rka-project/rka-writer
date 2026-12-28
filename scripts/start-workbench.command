#!/bin/sh
# Run from Finder or a terminal. The library is independent of the checkout.
set -eu
umask 077
cd "$(dirname "$0")/.."
if [ -x .venv/bin/python ]; then
    python=.venv/bin/python
else
    python=python3
fi
if ! "$python" -c 'import jsonschema, sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    echo "Set up Python 3.11 or later and requirements.txt in .venv first. See docs/research-workbench.md." >&2
    exit 1
fi
exec "$python" -B -m rka_writer.workbench --library "$PWD/../writer-workspaces" "$@"
