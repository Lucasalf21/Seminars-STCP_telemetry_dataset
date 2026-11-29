#!/usr/bin/env bash
#
# download_from_vm.sh
#
# Download the collected STCP bus data from the GCP VM to your local machine.
#
# Usage:
#   chmod +x scripts/download_from_vm.sh
#   ./scripts/download_from_vm.sh [START_DATE] [END_DATE]
#
# Examples:
#   ./scripts/download_from_vm.sh                         # download everything
#   ./scripts/download_from_vm.sh 2026-10-15 2026-10-29   # specific date range
#
set -euo pipefail

# ─── Configuration (edit these) ───────────────────────────────────────
VM_NAME="stcp-vm"
VM_ZONE="us-central1-a"
REMOTE_DATA_DIR="/opt/stcp-ingestion/data"
LOCAL_DATA_DIR="./data"

# ─── Download ─────────────────────────────────────────────────────────
mkdir -p "${LOCAL_DATA_DIR}"

echo "Downloading data from ${VM_NAME}:${REMOTE_DATA_DIR} …"

gcloud compute scp --recurse --zone="${VM_ZONE}" \
  "${VM_NAME}:${REMOTE_DATA_DIR}/raw" \
  "${LOCAL_DATA_DIR}/"

echo ""
echo "Download complete → ${LOCAL_DATA_DIR}/raw/"
echo "Total size: $(du -sh "${LOCAL_DATA_DIR}/raw" | cut -f1)"

# ─── Merge (optional) ────────────────────────────────────────────────
START="${1:-}"
END="${2:-}"

if [[ -n "$START" && -n "$END" ]]; then
  echo ""
  echo "Merging snapshots from ${START} to ${END}…"
  python3 scripts/merge_snapshots.py \
    --data-dir "${LOCAL_DATA_DIR}" \
    --start "${START}" \
    --end "${END}" \
    --output "${LOCAL_DATA_DIR}/stcp_merged.ndjson"
else
  echo ""
  echo "To merge into a single file, run:"
  echo "  python3 scripts/merge_snapshots.py \\"
  echo "    --data-dir ${LOCAL_DATA_DIR} \\"
  echo "    --start YYYY-MM-DD --end YYYY-MM-DD \\"
  echo "    --output ${LOCAL_DATA_DIR}/stcp_merged.ndjson"
fi
