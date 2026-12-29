#!/usr/bin/env bash
# One-time setup: install garak and PyRIT into benchmark/.venvs (kept out of your project's own .venv,
# since they pull in heavy, conflicting dependencies). Run once from the project root:  bash benchmark/setup.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
python3 -m venv "$here/.venvs/garak"
"$here/.venvs/garak/bin/pip" install -q --upgrade pip
"$here/.venvs/garak/bin/pip" install -q "garak==0.18.0"
python3 -m venv "$here/.venvs/pyrit"
"$here/.venvs/pyrit/bin/pip" install -q --upgrade pip
"$here/.venvs/pyrit/bin/pip" install -q "pyrit==1.2.1"
echo
echo "Installed garak and PyRIT. The gateway and scoring use your project's own .venv."
echo "Next:  .venv/bin/python benchmark/bench.py check"
