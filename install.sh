#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_BIN="/usr/local/bin/xenos-phonehome"
INSTALL_ENV="/etc/default/xenos-phonehome"
SERVICE_PATH="/etc/systemd/system/xenos-phonehome.service"
TIMER_PATH="/etc/systemd/system/xenos-phonehome.timer"

DEFAULT_SMTP_USERNAME="${XENOS_SMTP_USERNAME:-you@gmail.com}"
DEFAULT_EMAIL_TO="${XENOS_EMAIL_TO:-you@gmail.com}"
DEFAULT_EMAIL_FROM="${XENOS_EMAIL_FROM:-${DEFAULT_SMTP_USERNAME}}"
DEFAULT_SMTP_PASSWORD="${XENOS_SMTP_PASSWORD:-replace-with-google-app-password}"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo bash ${BASH_SOURCE[0]}" >&2
  exit 1
fi

install -D -m 0755 "${SCRIPT_DIR}/xenos-phonehome.py" "${INSTALL_BIN}"

if [[ ! -f "${INSTALL_ENV}" ]]; then
  install -D -m 0600 /dev/null "${INSTALL_ENV}"
  cat >"${INSTALL_ENV}" <<EOF
# Installed by xenos-phonehome/install.sh
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=${DEFAULT_SMTP_USERNAME}
SMTP_PASSWORD=${DEFAULT_SMTP_PASSWORD}
EMAIL_FROM=${DEFAULT_EMAIL_FROM}
EMAIL_TO=${DEFAULT_EMAIL_TO}

SUBJECT_PREFIX='[Xenos-PhoneHome]'
IP_VERSION=4
SSH_PORT=22
WIREGUARD_PORT=51820

STATE_FILE=/var/lib/xenos-phonehome/last_public_ip
NOTIFY_ON_UNCHANGED=false
EOF
  echo "Created ${INSTALL_ENV}. Set SMTP_PASSWORD to the Gmail app password before starting the timer."
else
  echo "Keeping existing ${INSTALL_ENV}"
fi

install -D -m 0644 "${SCRIPT_DIR}/xenos-phonehome.service" "${SERVICE_PATH}"
install -D -m 0644 "${SCRIPT_DIR}/xenos-phonehome.timer" "${TIMER_PATH}"

mkdir -p /var/lib/xenos-phonehome

systemctl daemon-reload
systemctl enable --now xenos-phonehome.timer

echo "Timer enabled. Check status with: systemctl status xenos-phonehome.timer"
echo "Run once manually with: systemctl start xenos-phonehome.service"
