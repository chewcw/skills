#!/usr/bin/env bash
# scripts/dispatch_hc.sh
# Dispatches a task file to hc in the background and writes one JSON receipt.
set -uo pipefail
tmp_out=""
trap '[ -n "${tmp_out:-}" ] && rm -f -- "$tmp_out"' EXIT

# Append missing PATH entries in order, before any lookup.
path_entries=("/usr/local/bin" "/usr/bin" "/bin")
if [ -n "${HOME:-}" ]; then path_entries=("$HOME/.local/bin" "${path_entries[@]}"); fi
for entry in "${path_entries[@]}"; do
  case ":${PATH:-}:" in
    *":$entry:"*) ;;
    *) PATH="${PATH:+$PATH:}$entry" ;;
  esac
done
export PATH

task_file=""
receipt_file=""
flag_provider=""
flag_model=""
flag_thinking=""
name=""
cwd_dir=""
keep=0
provider=""
model=""
thinking=""

effective_receipt() {
  if [ -n "$receipt_file" ]; then
    printf '%s\n' "$receipt_file"
  elif [ -n "$task_file" ]; then
    printf '%s\n' "${task_file}.receipt.json"
  fi
}

write_receipt() {
  local r_status="$1" r_error="$2" r_hc_exit="$3" r_hc_output="$4"
  local r_receipt r_provider r_model r_thinking r_keep r_task_bytes="" r_started_at
  r_receipt=$(effective_receipt)
  [ -n "$r_receipt" ] || return 0
  r_provider="${provider:-${flag_provider:-${PI_PROVIDER:-}}}"
  r_model="${model:-${flag_model:-${PI_MODEL:-}}}"
  r_thinking="${thinking:-${flag_thinking:-${PI_REASONING_LEVEL:-}}}"
  if [ "$keep" -eq 1 ]; then r_keep="true"; else r_keep="false"; fi
  case "$r_receipt" in
    */*) mkdir -p -- "$(dirname -- "$r_receipt")" || return 1 ;;
  esac
  r_started_at=$(date -u '+%Y-%m-%dT%H:%M:%SZ')
  if [ -f "$task_file" ]; then
    r_task_bytes=$(wc -c < "$task_file")
    r_task_bytes="${r_task_bytes//[[:space:]]/}"
  fi
  RC_STATUS="$r_status" RC_ERROR="$r_error" RC_HC_EXIT_CODE="$r_hc_exit" \
  RC_HC_OUTPUT="$r_hc_output" RC_RECEIPT="$r_receipt" \
  RC_PROVIDER="$r_provider" RC_MODEL="$r_model" RC_THINKING="$r_thinking" \
  RC_KEEP="$r_keep" RC_NAME="$name" RC_CWD="$cwd_dir" RC_TASK_FILE="$task_file" \
  RC_TASK_BYTES="$r_task_bytes" RC_STARTED_AT="$r_started_at" \
  python3 - 2>/dev/null <<'PY'
import json
import os


def text(name):
    return os.environ.get(name, "")


def optional(name):
    value = text(name)
    return value if value != "" else None


cwd = text("RC_CWD")
data = {
    "version": 1,
    "task_bytes": int(text("RC_TASK_BYTES")) if text("RC_TASK_BYTES") else None,
    "started_at": text("RC_STARTED_AT"),
    "status": text("RC_STATUS"),
    "provider": optional("RC_PROVIDER"),
    "model": optional("RC_MODEL"),
    "thinking": optional("RC_THINKING"),
    "keep": text("RC_KEEP") == "true",
    "name": optional("RC_NAME"),
    "cwd": os.path.abspath(cwd) if cwd else None,
    "task_file": optional("RC_TASK_FILE"),
    "hc_exit_code": int(text("RC_HC_EXIT_CODE")) if text("RC_HC_EXIT_CODE") else None,
    "hc_output": text("RC_HC_OUTPUT"),
    "error": optional("RC_ERROR"),
}
path = text("RC_RECEIPT")
with open(path, "w", encoding="utf-8") as handle:
    json.dump(data, handle, indent=2)
    handle.write("\n")
PY
}

reject() {
  local message="$1"
  printf 'dispatch_hc: %s\n' "$message" >&2
  if ! write_receipt "rejected" "$message" "" ""; then
    printf 'dispatch_hc: failed to write receipt: %s\n' "$(effective_receipt)" >&2
  fi
  exit 2
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --task-file|--receipt|--provider|--model|--thinking|--name|--cwd)
      [ "$#" -ge 2 ] || reject "missing value for $1"
      case "$1" in
        --task-file) task_file="$2" ;;
        --receipt) receipt_file="$2" ;;
        --provider) flag_provider="$2" ;;
        --model) flag_model="$2" ;;
        --thinking) flag_thinking="$2" ;;
        --name) name="$2" ;;
        --cwd) cwd_dir="$2" ;;
      esac
      shift 2
      ;;
    --keep)
      keep=1
      shift
      ;;
    *)
      reject "unknown flag: $1"
      ;;
  esac
done

[ -n "$task_file" ] || reject "missing --task-file"

provider="${flag_provider:-${PI_PROVIDER:-}}"
if [ -n "$flag_provider" ] && [ -n "${PI_PROVIDER:-}" ] && [ "$flag_provider" != "$PI_PROVIDER" ]; then
  reject "provider mismatch: --provider does not match PI_PROVIDER"
fi
[ -n "$provider" ] || reject "provider not set: set PI_PROVIDER or pass --provider"

model="${flag_model:-${PI_MODEL:-}}"
if [ -n "$flag_model" ] && [ -n "${PI_MODEL:-}" ] && [ "$flag_model" != "$PI_MODEL" ]; then
  reject "model mismatch: --model does not match PI_MODEL"
fi
[ -n "$model" ] || reject "model not set: set PI_MODEL or pass --model"

thinking="${flag_thinking:-${PI_REASONING_LEVEL:-}}"
if [ -n "$flag_thinking" ] && [ -n "${PI_REASONING_LEVEL:-}" ] && [ "$flag_thinking" != "$PI_REASONING_LEVEL" ]; then
  reject "thinking mismatch: --thinking does not match PI_REASONING_LEVEL"
fi
[ -n "$thinking" ] || reject "thinking not set: set PI_REASONING_LEVEL or pass --thinking"

[ -f "$task_file" ] || reject "task file not found: $task_file"
task_text=$(cat -- "$task_file"; printf x)
task_text=${task_text%x}
[ -n "$task_text" ] || reject "task file is empty: $task_file"

if ! command -v hc >/dev/null 2>&1; then
  printf 'dispatch_hc: %s\n' "hc not found on PATH" >&2
  if ! write_receipt "failed" "hc not found on PATH" "" ""; then
    printf 'dispatch_hc: failed to write receipt: %s\n' "$(effective_receipt)" >&2
  fi
  exit 1
fi

argv=(run --bg)
[ "$keep" -eq 1 ] && argv+=(--keep)
[ -n "$name" ] && argv+=(--name "$name")
[ -n "$cwd_dir" ] && argv+=(--cwd "$cwd_dir")
argv+=(pi --provider "$provider" --model "$model" --thinking "$thinking" -- "$task_text")

tmp_out=$(mktemp)
hc "${argv[@]}" >"$tmp_out" 2>&1
hc_code=$?
hc_output=$(cat -- "$tmp_out")

if [ "$hc_code" -eq 0 ]; then
  status="dispatched"
  error=""
else
  status="failed"
  error="hc exited with code $hc_code"
fi

if ! write_receipt "$status" "$error" "$hc_code" "$hc_output"; then
  printf 'dispatch_hc: failed to write receipt: %s\n' "$(effective_receipt)" >&2
  exit 1
fi
cat -- "$tmp_out"
rm -f -- "$tmp_out"

if [ "$hc_code" -eq 0 ]; then
  exit 0
fi
exit 1
