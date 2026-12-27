#!/usr/bin/env bash
set -euo pipefail

# Sharing: use absolute paths for a different printer_data layout. Point the
# Moonraker URL at the SAME printer; the idle check must not query another host.
CONFIG_DIR="${VORON_CONFIG_DIR:-${HOME}/printer_data/config}"
BACKUP_ROOT="${VORON_BACKUP_ROOT:-${HOME}/printer_data/config_backups}"
MOONRAKER_URL="${VORON_MOONRAKER_URL:-http://127.0.0.1:7125}"
DRY_RUN="${VORON_DEPLOY_DRY_RUN:-0}"
ALLOW_CALIBRATION_REPLACE="${VORON_ALLOW_CALIBRATION_REPLACE:-0}"
IDENTITIES_FILE="${VORON_IDENTITIES_FILE:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_CONFIG_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
TOOL_CRASH_SOURCE="${HOME}/klipper/klippy/extras/tool_crash.py"
TOOL_CRASH_PATCH="${SCRIPT_DIR}/patches/tool_crash-active-tool-validation.patch"
TOOL_CRASH_PATCH_MARKER="Every tool detection pin is registered with this same callback"
TOOL_CRASH_PATCH_NEEDED=0
TOOL_CRASH_PATCH_2="${SCRIPT_DIR}/patches/tool_crash-monotonic-and-multidetect.patch"
TOOL_CRASH_PATCH_2_MARKER="monotonic+multidetect patch v2"
TOOL_CRASH_PATCH_2_NEEDED=0
TOUCH_RETRY_SOURCE="${SCRIPT_DIR}/klippy_extras/touch_home_retry.py"
TOUCH_RETRY_DEST="${HOME}/klipper/klippy/extras/touch_home_retry.py"
TOUCH_RETRY_INSTALL_NEEDED=0
KTC_READONLY_DIR="${CONFIG_DIR}/toolchanger/readonly-configs"
KTC_READONLY_FILES=(
  "calibrate-offsets.cfg"
  "crash-detection.cfg"
  "homing.cfg"
  "toolchanger-include.cfg"
  "toolchanger-macros.cfg"
  "toolchanger.cfg"
)

if [[ ! -f "${SOURCE_CONFIG_DIR}/printer.cfg" ]]; then
  echo "ERROR: printer.cfg was not found in ${SOURCE_CONFIG_DIR}" >&2
  exit 1
fi

if [[ "${DRY_RUN}" != 0 && "${DRY_RUN}" != 1 ]]; then
  echo "ERROR: VORON_DEPLOY_DRY_RUN must be 0 or 1." >&2
  exit 1
fi
if [[ "${ALLOW_CALIBRATION_REPLACE}" != 0 && "${ALLOW_CALIBRATION_REPLACE}" != 1 ]]; then
  echo "ERROR: VORON_ALLOW_CALIBRATION_REPLACE must be 0 or 1." >&2
  exit 1
fi
CONFIG_DIR="$(realpath -m "${CONFIG_DIR}")"
BACKUP_ROOT="$(realpath -m "${BACKUP_ROOT}")"
if [[ "${CONFIG_DIR}" == / || "${CONFIG_DIR}" == "${HOME}" ||
      "${CONFIG_DIR}" == "${SOURCE_CONFIG_DIR}" ||
      "${BACKUP_ROOT}" == "${CONFIG_DIR}" ||
      "${BACKUP_ROOT}" == "${CONFIG_DIR}/"* ]]; then
  echo "ERROR: unsafe destination or backup path." >&2
  exit 1
fi
KTC_READONLY_DIR="${CONFIG_DIR}/toolchanger/readonly-configs"

# Fail before backup, rsync, or runtime patching if printer state cannot be
# verified. No G-code is sent. Recheck immediately before the first write.
check_printer_idle() {
  python3 - "${MOONRAKER_URL}" <<'PY'
import json, sys, urllib.request
url = sys.argv[1].rstrip('/') + '/printer/objects/query?print_stats&pause_resume&toolchanger&idle_timeout&gcode_macro%20_PRINT_STATE&gcode_macro%20_DRYER_STATUS&gcode_macro%20_TOOL_HEATUP_VARS'
try:
    with urllib.request.urlopen(url, timeout=5) as response:
        state = json.load(response)['result']['status']
    required = ('print_stats', 'pause_resume', 'toolchanger', 'idle_timeout')
    if any(name not in state for name in required):
        raise ValueError('required printer state is unavailable')
    if state['print_stats'].get('state') not in ('standby', 'complete', 'cancelled', 'error', 'printing', 'paused'):
        raise ValueError('print state is unknown')
    if not isinstance(state['pause_resume'].get('is_paused'), bool):
        raise ValueError('pause state is unknown')
    if state['idle_timeout'].get('state') not in ('Idle', 'Ready', 'Printing'):
        raise ValueError('motion/idle state is unknown')
    if state['toolchanger'].get('status') not in ('uninitialized', 'initializing', 'ready', 'changing', 'error'):
        raise ValueError('toolchanger state is unknown')
    busy = (state['print_stats'].get('state') in ('printing', 'paused')
            or state['pause_resume']['is_paused']
            or state['idle_timeout'].get('state') == 'Printing'
            or state['toolchanger'].get('status') in ('changing', 'initializing')
            or state.get('gcode_macro _PRINT_STATE', {}).get('state', 'idle') != 'idle'
            or state.get('gcode_macro _DRYER_STATUS', {}).get('is_drying', 0)
            or state.get('gcode_macro _TOOL_HEATUP_VARS', {}).get('is_running', 0))
    if busy:
        raise ValueError('printer is moving, printing, paused, changing tools, drying, or benchmarking')
except Exception as error:
    sys.exit('ERROR: deployment requires a verified idle printer: ' + str(error))
PY
}
check_printer_idle

# Public payloads carry only the printer.cfg body. Keep the local autosave
# block byte-for-byte in staging. Private payloads can explicitly carry a
# reviewed replacement, subject to the existing calibration guard.
prepare_saved_config() {
  python3 - "${CONFIG_DIR}/printer.cfg" "${SOURCE_CONFIG_DIR}/printer.cfg" "${ALLOW_CALIBRATION_REPLACE}" "${1:-}" <<'PY'
from pathlib import Path
import sys

header = b'#*# <---------------------- SAVE_CONFIG ---------------------->'
live, source = map(Path, sys.argv[1:3])
allow_replace, staged = sys.argv[3:5]

def saved(data):
    _, marker, block = data.partition(b'\n' + header)
    return header + block if marker else b''

live_exists = live.is_file()
live_saved = saved(live.read_bytes()) if live_exists else b''
payload = Path(staged) if staged else source
payload_bytes = payload.read_bytes()
source_saved = saved(payload_bytes)
if source_saved:
    if live_exists and live_saved.replace(b'\r\n', b'\n').strip() != source_saved.replace(b'\r\n', b'\n').strip():
        if allow_replace != '1':
            sys.exit('ERROR: live SAVE_CONFIG differs from the payload. Review/preserve live calibration before deployment; explicitly set VORON_ALLOW_CALIBRATION_REPLACE=1 only for a reviewed replacement.')
        if staged:
            print('Reviewed calibration replacement explicitly enabled; live configuration will be backed up first.')
elif not live_saved:
    sys.exit('ERROR: the public payload requires a local SAVE_CONFIG block. Prepare the machine calibration in a private printer.cfg before deployment.')
elif staged:
    payload.write_bytes(payload_bytes.rstrip(b'\r\n') + b'\n\n' + live_saved)
    print('Preserved the machine-local SAVE_CONFIG block in the staged payload.')
PY
}
prepare_saved_config

# KTC-Easy is the sole owner of readonly-configs. All-Config deploys only the
# user-owned toolchanger-config.cfg and tools/T*.cfg files. Refuse deployment
# when the official installer-managed links are missing or have broken targets.
KTC_INVALID_LINKS=()
for file in "${KTC_READONLY_FILES[@]}"; do
  path="${KTC_READONLY_DIR}/${file}"
  if [[ ! -L "${path}" || ! -e "${path}" ]]; then
    KTC_INVALID_LINKS+=("${path}")
  fi
done
if (( ${#KTC_INVALID_LINKS[@]} )); then
  echo "ERROR: KTC-Easy readonly links are missing, not symlinks, or broken:" >&2
  printf '  - %s\n' "${KTC_INVALID_LINKS[@]}" >&2
  echo "Run bash ~/klipper-toolchanger-easy/install.sh while the printer is idle," >&2
  echo "then retry this deployment. No configuration was changed." >&2
  exit 1
fi

# Preflight the machine-local tool_crash runtime before deploying config. The
# upstream plugin is an independent checkout/copy, so All-Config stores only a
# minimal downstream patch and reapplies it after a future upstream reinstall.
if [[ ! -f "${TOOL_CRASH_PATCH}" || ! -f "${TOOL_CRASH_PATCH_2}" ]]; then
  echo "ERROR: reviewed tool_crash patch is missing; no configuration was changed." >&2
  exit 1
fi
if [[ ! -f "${TOOL_CRASH_SOURCE}" ]]; then
  echo "ERROR: tool_crash.py is required by this payload; install the runtime first." >&2
  exit 1
fi
if grep -Fq "${TOOL_CRASH_PATCH_MARKER}" "${TOOL_CRASH_SOURCE}"; then
  echo "tool_crash active-tool validation patch is already installed."
elif patch --dry-run --fuzz=0 --forward --batch \
    -d "$(dirname "${TOOL_CRASH_SOURCE}")" -p1 \
    < "${TOOL_CRASH_PATCH}" >/dev/null; then
  TOOL_CRASH_PATCH_NEEDED=1
else
  echo "ERROR: installed tool_crash.py does not match the reviewed upstream source." >&2
  echo "Refusing to deploy configuration without a valid crash-detector patch." >&2
  exit 1
fi
if grep -Fq "${TOOL_CRASH_PATCH_2_MARKER}" "${TOOL_CRASH_SOURCE}"; then
  echo "tool_crash monotonic/multidetect patch is already installed."
elif (( TOOL_CRASH_PATCH_NEEDED )); then
  TC_TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/voron-tc-preflight.XXXXXXXX")"
  cp -a "${TOOL_CRASH_SOURCE}" "${TC_TMP_DIR}/tool_crash.py"
  if patch --fuzz=0 --forward --batch -d "${TC_TMP_DIR}" -p1 < "${TOOL_CRASH_PATCH}" >/dev/null \
      && patch --dry-run --fuzz=0 --forward --batch -d "${TC_TMP_DIR}" -p1 < "${TOOL_CRASH_PATCH_2}" >/dev/null; then
    TOOL_CRASH_PATCH_2_NEEDED=1
    rm -rf -- "${TC_TMP_DIR}"
  else
    rm -rf -- "${TC_TMP_DIR}"
    echo "ERROR: tool_crash monotonic/multidetect patch cannot apply cleanly after patch 1." >&2
    exit 1
  fi
elif patch --dry-run --fuzz=0 --forward --batch \
    -d "$(dirname "${TOOL_CRASH_SOURCE}")" -p1 \
    < "${TOOL_CRASH_PATCH_2}" >/dev/null; then
  TOOL_CRASH_PATCH_2_NEEDED=1
else
  echo "ERROR: tool_crash monotonic/multidetect patch cannot apply cleanly to installed tool_crash.py." >&2
  exit 1
fi

if [[ ! -f "${TOUCH_RETRY_SOURCE}" ]]; then
  echo "ERROR: touch_home_retry.py extra is missing from payload; no configuration was changed." >&2
  exit 1
fi
if [[ ! -d "$(dirname "${TOUCH_RETRY_DEST}")" ]]; then
  echo "ERROR: Klipper extras directory was not found at $(dirname "${TOUCH_RETRY_DEST}")." >&2
  exit 1
fi
if [[ ! -f "${TOUCH_RETRY_DEST}" ]] || ! cmp -s "${TOUCH_RETRY_SOURCE}" "${TOUCH_RETRY_DEST}"; then
  TOUCH_RETRY_INSTALL_NEEDED=1
else
  echo "touch_home_retry.py Klipper extra is already up to date."
fi

# Render machine-specific CAN identities only into a private temporary payload.
# The public source remains safe to publish. A first installation requires an
# explicit private JSON file; an existing printer can supply its live CFGs.
TEMP_PARENT="${TMPDIR:-/tmp}"
TEMP_PARENT="${TEMP_PARENT%/}"
STAGING_ROOT="$(mktemp -d "${TEMP_PARENT}/voron-public-payload.XXXXXXXX")"
cleanup_staging() {
  case "${STAGING_ROOT}" in
    "${TEMP_PARENT}"/voron-public-payload.*) rm -rf -- "${STAGING_ROOT}" ;;
    *) echo "WARNING: refusing unexpected staging path." >&2 ;;
  esac
}
trap cleanup_staging EXIT HUP INT TERM
STAGED_CONFIG="${STAGING_ROOT}/config"
mkdir -p "${STAGED_CONFIG}"
rsync -a \
  --exclude ".codex-backups/" \
  --exclude "Generated-Data/" \
  --exclude "ShakeTune_results/" \
  --exclude "toolchanger/readonly-configs/" \
  --exclude "moonraker.conf" \
  --exclude "machine-identities.local.json" \
  --exclude "*.var*" \
  --exclude "*.env" \
  --exclude "*.secrets" \
  --exclude "*.md" \
  "${SOURCE_CONFIG_DIR}/" "${STAGED_CONFIG}/"
IDENTITY_ARGS=()
if [[ -n "${IDENTITIES_FILE}" ]]; then
  IDENTITY_ARGS=(--identities "${IDENTITIES_FILE}")
fi
python3 "${SCRIPT_DIR}/render-identities.py" \
  --payload "${STAGED_CONFIG}" --live "${CONFIG_DIR}" "${IDENTITY_ARGS[@]}"

RSYNC_MODE=()
if [[ "${DRY_RUN}" == 0 ]]; then
  check_printer_idle
fi
prepare_saved_config "${STAGED_CONFIG}/printer.cfg"
if [[ "${DRY_RUN}" == 1 ]]; then
  RSYNC_MODE+=(--dry-run)
  echo "Dry run: no config, backup, or runtime files will be written."
else
  mkdir -p "${BACKUP_ROOT}"
  BACKUP_DIR="$(mktemp -d "${BACKUP_ROOT}/config-install-$(date +%Y%m%d-%H%M%S)-XXXXXX")"
  mkdir -p "${CONFIG_DIR}"
  if [[ -d "${CONFIG_DIR}" ]]; then
    rsync -a "${CONFIG_DIR}/" "${BACKUP_DIR}/"
  fi
fi

# Deploy only repository-owned configuration. On-printer backups, calibration
# state/results, ShakeTune output, downloaded snapshots, and printer-local
# files remain untouched. KTC-Easy owns readonly-configs and external Git
# runtimes live outside CONFIG_DIR.
rsync -a "${RSYNC_MODE[@]}" --itemize-changes \
  --exclude ".codex-backups/" \
  --exclude ".moonraker.conf.bkp" \
  --exclude "Generated-Data/" \
  --exclude "ShakeTune_results/" \
  --exclude "Nhat-ky-chinh-sua/" \
  --exclude "config-*.zip" \
  --exclude "moonraker.conf.pre-*" \
  --exclude "toolchanger/readonly-configs/" \
  --exclude "moonraker.conf" \
  --exclude "machine-identities.local.json" \
  --exclude "*.var*" \
  --exclude "*.env" \
  --exclude "*.secrets" \
  --exclude "README.md" \
  --exclude "*.md" \
  "${STAGED_CONFIG}/" "${CONFIG_DIR}/"

# Preserve destination-only files and every existing backup. Removing retired
# includes/configuration is a separate reviewed migration, never rsync --delete.

if (( TOOL_CRASH_PATCH_NEEDED || TOOL_CRASH_PATCH_2_NEEDED )) && [[ "${DRY_RUN}" == 0 ]]; then
  mkdir -p "${BACKUP_DIR}/runtime"
  cp -a "${TOOL_CRASH_SOURCE}" "${BACKUP_DIR}/runtime/tool_crash.py"
  if (( TOOL_CRASH_PATCH_NEEDED )); then
    patch --fuzz=0 --forward --batch \
      -d "$(dirname "${TOOL_CRASH_SOURCE}")" -p1 \
      < "${TOOL_CRASH_PATCH}" >/dev/null
    grep -Fq "${TOOL_CRASH_PATCH_MARKER}" "${TOOL_CRASH_SOURCE}" || {
      echo "ERROR: tool_crash patch 1 marker missing after apply." >&2
      exit 1
    }
    echo "Installed tool_crash active-tool validation patch."
  fi
  if (( TOOL_CRASH_PATCH_2_NEEDED )); then
    patch --fuzz=0 --forward --batch \
      -d "$(dirname "${TOOL_CRASH_SOURCE}")" -p1 \
      < "${TOOL_CRASH_PATCH_2}" >/dev/null
    grep -Fq "${TOOL_CRASH_PATCH_2_MARKER}" "${TOOL_CRASH_SOURCE}" || {
      echo "ERROR: tool_crash patch 2 marker missing after apply." >&2
      exit 1
    }
    echo "Installed tool_crash monotonic/multidetect patch."
  fi
fi

if (( TOUCH_RETRY_INSTALL_NEEDED )) && [[ "${DRY_RUN}" == 0 ]]; then
  if [[ -f "${TOUCH_RETRY_DEST}" ]]; then
    mkdir -p "${BACKUP_DIR}/runtime"
    cp -a "${TOUCH_RETRY_DEST}" "${BACKUP_DIR}/runtime/touch_home_retry.py"
  fi
  cp -a "${TOUCH_RETRY_SOURCE}" "${TOUCH_RETRY_DEST}"
  echo "Installed touch_home_retry.py Klipper extra."
fi


if [[ "${DRY_RUN}" == 1 ]]; then
  echo "Dry run complete. Runtime patch 1 required: ${TOOL_CRASH_PATCH_NEEDED}; patch 2 required: ${TOOL_CRASH_PATCH_2_NEEDED}; touch_home_retry update required: ${TOUCH_RETRY_INSTALL_NEEDED}"
else
  echo "Installed configuration from ${SOURCE_CONFIG_DIR}"
  echo "Backup: ${BACKUP_DIR}"
fi
if (( TOOL_CRASH_PATCH_NEEDED || TOOL_CRASH_PATCH_2_NEEDED || TOUCH_RETRY_INSTALL_NEEDED )); then
  echo "NOTE: Python extra(s) changed/pending. Use a FULL klipper service restart (POST /machine/services/restart?service=klipper or sudo systemctl restart klipper), NOT soft /printer/restart, so Python modules reload from disk."
fi
echo "KTC-Easy readonly symlinks were verified and preserved."
echo "Axiscope is externally managed and was not modified by this deployment."
echo "Machine-local Moonraker network/authorization settings were preserved."
echo "Review changes, then restart Moonraker and Klipper only while the printer is idle."
