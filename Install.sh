#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for py in python3.12 python3.11 python3; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -I -B -c 'import sys; sys.exit(sys.version_info[:2] not in ((3,11),(3,12)))'; then
        exec "$py" -B -X utf8 "$root/install.py" "$@"
    fi
done
printf '%s\n' 'Install Python 3.11 or 3.12 with venv and pip, then retry.' >&2
exit 1
