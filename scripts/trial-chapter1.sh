#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON=.venv/bin/python
"$PYTHON" -c 'import fitz, httpx, openai, yaml; print("runtime dependencies available")'
"$PYTHON" translate.py check-api --backend ollama
"$PYTHON" translate.py extract --pages 16-19
"$PYTHON" translate.py translate --chapter 1 --backend ollama --workers 1 --chunk-size 8000
"$PYTHON" translate.py audit --pages 16-19 --destination reports/chapter1-audit.md --semantic-destination reports/chapter1-semantic.md
"$PYTHON" translate.py status
