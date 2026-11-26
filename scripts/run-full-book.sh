#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
log_path="${LMM_LOG_PATH:?LMM_LOG_PATH is required}"
mkdir -p logs reports output
exec >> "$log_path" 2>&1
printf '[start] %s pid=%s session=%s log=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$$" "${LMM_SESSION:-unknown}" "$log_path"
export NO_PROXY="${NO_PROXY:+$NO_PROXY,}192.168.1.141"
export no_proxy="${no_proxy:+$no_proxy,}192.168.1.141"
.venv/bin/python translate.py --base-url http://192.168.1.141:11434 --model qwen3.8:latest --timeout 600 \
  resume --backend ollama --workers 1 --chunk-size 8000 --max-retries 3
translation_rc=$?
printf '[translation-exit] %s status=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$translation_rc"
.venv/bin/python translate.py failed-report
failed_report_rc=$?
.venv/bin/python translate.py merge
merge_rc=$?
.venv/bin/python translate.py audit
full_audit_rc=$?
.venv/bin/python translate.py status
printf '[finish] %s translation=%s failed-report=%s merge=%s audit=%s\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$translation_rc" "$failed_report_rc" "$merge_rc" "$full_audit_rc"
if (( translation_rc || failed_report_rc || merge_rc || full_audit_rc )); then
  exit 1
fi
