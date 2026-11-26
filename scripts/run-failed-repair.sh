#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")/.."
log_path="${LMM_LOG_PATH:?LMM_LOG_PATH is required}"
mkdir -p logs reports output
exec >> "$log_path" 2>&1
printf '[start] %s pid=%s session=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$$" "${LMM_SESSION:-unknown}"
.venv/bin/python translate.py --base-url http://192.168.1.141:11434 --model qwen3.8:latest --timeout 600 \
  repair-failed --backend ollama --max-retries 2
repair_rc=$?
printf '[repair-exit] %s status=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$repair_rc"
.venv/bin/python translate.py failed-report
.venv/bin/python - <<'PY'
from pathlib import Path
from book_translator.pipeline import rebuild_chapter_files
from book_translator.progress import ProgressStore
written = rebuild_chapter_files(ProgressStore(Path('work/progress.json'), recover_interrupted=False), Path('output'), Path('glossary.yaml'))
print(f'[chapters] rebuilt={len(written)}', flush=True)
PY
.venv/bin/python translate.py merge
.venv/bin/python translate.py audit
audit_rc=$?
printf '[finish] %s repair=%s audit=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$repair_rc" "$audit_rc"
export repair_rc audit_rc
.venv/bin/python - <<'PY'
import json, os
from datetime import datetime, timezone
from pathlib import Path
path = Path('logs/failed-repair-session.json')
if path.exists():
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('session') == os.getenv('LMM_SESSION'):
        data['finished_at_utc'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
        data['repair_exit_code'] = int(os.environ['repair_rc'])
        data['audit_exit_code'] = int(os.environ['audit_rc'])
        data['status'] = 'completed' if not (int(os.environ['repair_rc']) or int(os.environ['audit_rc'])) else 'completed_with_audit_issues'
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
PY
if (( repair_rc || audit_rc )); then exit 1; fi
