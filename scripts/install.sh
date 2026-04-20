#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required" >&2
  exit 1
fi

if ! command -v ip >/dev/null 2>&1; then
  echo "iproute2 is required (`ip` command not found)" >&2
  exit 1
fi

python3 -m venv --system-site-packages "${VENV_DIR}"
"${VENV_DIR}/bin/pip" install --no-build-isolation --no-deps -e "${ROOT_DIR}"

if ! "${VENV_DIR}/bin/python" -c "import requests, yaml" >/dev/null 2>&1; then
  "${VENV_DIR}/bin/pip" install requests PyYAML
fi

mkdir -p "${ROOT_DIR}/logs" "${ROOT_DIR}/config"
if [[ ! -f "${ROOT_DIR}/config/config.yaml" ]]; then
  cat > "${ROOT_DIR}/config/config.yaml" <<'EOF'
portal_base: "http://10.1.1.131"
ac_id: "1"
username: "21141050025022"
password: "ZhengYu20021014@#"
interface: "eno2"
n: "200"
type: "1"
os: "Linux"
name: "Linux"
timeout: 5
retries: 2
check_interval: 60
log_file: "logs/campus-net.log"
nas_ip: ""
double_stack: "0"
captchaVal: ""
ap_id: ""
ap_ip: ""
mac: ""
EOF
  echo "Created ${ROOT_DIR}/config/config.yaml with local default credentials."
fi

echo "Installed campus-net into ${VENV_DIR}"
echo "Run: ${VENV_DIR}/bin/campus-net status"
