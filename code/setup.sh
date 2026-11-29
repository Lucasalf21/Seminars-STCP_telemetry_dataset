#!/usr/bin/env bash
#
# setup.sh — One-shot setup script for the STCP ingestion service
#             Run this on the GCP e2-micro VM after cloning the repo.
#
# Usage:
#   chmod +x setup.sh && sudo ./setup.sh
#
set -euo pipefail

INSTALL_DIR="/opt/stcp-ingestion"
DATA_DIR="${INSTALL_DIR}/data"
SERVICE_USER="stcp"

echo "=== STCP Bus Ingestion — VM Setup ==="

# ── 1. System packages ──────────────────────────────────────────────
echo "[1/6] Installing system packages…"
apt-get update -qq
apt-get install -y -qq python3 python3-venv git > /dev/null

# ── 2. Create service user ──────────────────────────────────────────
echo "[2/6] Creating service user '${SERVICE_USER}'…"
if ! id -u "${SERVICE_USER}" &>/dev/null; then
  useradd -r -s /usr/sbin/nologin "${SERVICE_USER}"
fi

# ── 3. Copy project files ──────────────────────────────────────────
echo "[3/6] Installing to ${INSTALL_DIR}…"
mkdir -p "${INSTALL_DIR}" "${DATA_DIR}"
cp ingest.py requirements.txt "${INSTALL_DIR}/"

# ── 4. Python venv & dependencies ──────────────────────────────────
echo "[4/6] Setting up Python venv…"
python3 -m venv "${INSTALL_DIR}/venv"
"${INSTALL_DIR}/venv/bin/pip" install --quiet --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install --quiet -r "${INSTALL_DIR}/requirements.txt"

# ── 5. Permissions ──────────────────────────────────────────────────
echo "[5/6] Setting permissions…"
chown -R "${SERVICE_USER}:${SERVICE_USER}" "${INSTALL_DIR}"

# ── 6. Install & start systemd service ─────────────────────────────
echo "[6/6] Installing systemd service…"
cp stcp-ingestion.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now stcp-ingestion

echo ""
echo "=== Setup complete! ==="
echo ""
echo "Useful commands:"
echo "  sudo journalctl -u stcp-ingestion -f        # live logs"
echo "  sudo systemctl status stcp-ingestion         # service status"
echo "  sudo systemctl restart stcp-ingestion        # restart"
echo "  du -sh ${DATA_DIR}                           # disk usage"
echo ""
echo "Data is being written to: ${DATA_DIR}/raw/..."
