#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SYSTEMD_DIR="${HOME}/.config/systemd/user"
mkdir -p "${SYSTEMD_DIR}"

sed "s|%h/campus-net|${ROOT_DIR}|g" "${ROOT_DIR}/systemd/campus-net.service" > "${SYSTEMD_DIR}/campus-net.service"
cp "${ROOT_DIR}/systemd/campus-net.timer" "${SYSTEMD_DIR}/campus-net.timer"

systemctl --user daemon-reload
systemctl --user enable --now campus-net.timer

echo "Enabled campus-net.timer for user ${USER}"
echo "Check status with: systemctl --user status campus-net.timer"
