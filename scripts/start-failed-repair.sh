#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if tmux list-sessions -F '#S' 2>/dev/null | grep -Eq '^lmm-(full|repair)-[0-9]{8}T[0-9]{6}Z$'; then
  echo '已有全书翻译或失败块修复会话；请先检查现有任务。' >&2
  exit 1
fi
run_stamp="$(date -u +%Y%m%dT%H%M%SZ)"
lmm_session="lmm-repair-$run_stamp"
lmm_log="logs/$lmm_session.log"
mkdir -p logs
touch "$lmm_log"
tmux new-session -d -s "$lmm_session" -c "$PWD" \
  "env LMM_SESSION=$lmm_session LMM_LOG_PATH=$lmm_log bash scripts/run-failed-repair.sh"
lmm_pane_pid="$(tmux display-message -p -t "$lmm_session" '#{pane_pid}')"
export lmm_session lmm_log lmm_pane_pid
.venv/bin/python - <<'PY'
import json, os
from datetime import datetime, timezone
from pathlib import Path
data = {
    'session': os.environ['lmm_session'], 'log': os.environ['lmm_log'],
    'pane_pid': int(os.environ['lmm_pane_pid']),
    'started_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
    'model': 'qwen3.8:latest', 'backend': 'ollama',
    'workers': 1, 'temperature': 0.1, 'timeout_seconds': 600,
    'target': 'failed_chunks_only',
}
Path('logs/failed-repair-session.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
PY
printf 'session=%s pane_pid=%s log=%s\n' "$lmm_session" "$lmm_pane_pid" "$lmm_log"
