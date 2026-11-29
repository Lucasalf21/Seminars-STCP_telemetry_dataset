#!/usr/bin/env python3
"""
STCP Bus Telemetry Ingestion Service

Fetches real-time FIWARE NGSI-v2 Vehicle entities from Porto Digital's
broker every 10 seconds and persists normalised, gzip-compressed NDJSON
snapshots to local disk with Hive-style partitioning.

Storage layout:
    data/raw/year=YYYY/month=MM/day=DD/hour=HH/stcp_buses_YYYYMMDD_HHmmss.ndjson.gz

Designed to run as a systemd service on a Google Cloud Platform (GCP)
Always Free e2-micro VM.
"""

import gzip
import json
import logging
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

# ─── Configuration ────────────────────────────────────────────────────

UPSTREAM_URL = (
    "https://broker.fiware.urbanplatform.portodigital.pt"
    "/v2/entities?q=vehicleType==bus&limit=1000"
)

FETCH_TIMEOUT_S = 10          # HTTP request timeout
FETCH_INTERVAL_S = 10         # seconds between fetches
DATA_DIR = Path(os.environ.get("STCP_DATA_DIR", "/opt/stcp-ingestion/data"))

# ─── Logging ──────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S%z",
    stream=sys.stdout,
)
log = logging.getLogger("stcp-ingestion")

# ─── Graceful Shutdown ────────────────────────────────────────────────

_running = True


def _handle_signal(signum: int, _frame: Any) -> None:
    global _running
    log.info("Received signal %d, shutting down gracefully…", signum)
    _running = False


signal.signal(signal.SIGTERM, _handle_signal)
signal.signal(signal.SIGINT, _handle_signal)

# ─── Helpers ──────────────────────────────────────────────────────────


def extract_tag(annotations: Any, prefix: str) -> str:
    """Extract a tag value from the annotations field.

    Tags look like ``stcp:route:204`` — match on prefix and return the rest.
    """
    if isinstance(annotations, list):
        tags = annotations
    elif isinstance(annotations, str):
        tags = [t.strip() for t in annotations.split(",")]
    else:
        return ""

    for tag in tags:
        if tag.startswith(prefix):
            return tag[len(prefix):]
    return ""


def extract_fleet_id(urn: str) -> str:
    """``urn:ngsi-ld:Vehicle:porto:stcp:bus:1837`` → ``1837``"""
    return urn.rsplit(":", 1)[-1]


def normalise(entity: dict[str, Any], fallback_ts: str) -> dict[str, Any]:
    """Flatten a FIWARE entity into a compact bus record."""
    annotations = (entity.get("annotations") or {}).get("value", "")
    coords = (
        (entity.get("location") or {}).get("value", {}).get("coordinates", [0, 0])
    )

    return {
        "timestamp": (entity.get("observationDateTime") or {}).get("value", fallback_ts),
        "fleet_id": extract_fleet_id(entity.get("id", "")),
        "route": extract_tag(annotations, "stcp:route:"),
        "direction": int(extract_tag(annotations, "stcp:sentido:") or 0),
        "trip_id": extract_tag(annotations, "stcp:nr_viagem:"),
        "lon": coords[0] if len(coords) > 0 else 0,
        "lat": coords[1] if len(coords) > 1 else 0,
        "speed": (entity.get("speed") or {}).get("value", 0),
        "bearing": (
            (entity.get("bearing") or {}).get("value")
            or (entity.get("heading") or {}).get("value", 0)
        ),
    }


def build_object_path(now: datetime) -> Path:
    """Build a Hive-style partitioned file path.

    Example:
        data/raw/year=2026/month=10/day=15/hour=14/stcp_buses_20261015_143012.ndjson.gz
    """
    return (
        DATA_DIR
        / "raw"
        / f"year={now.year}"
        / f"month={now.month:02d}"
        / f"day={now.day:02d}"
        / f"hour={now.hour:02d}"
        / f"stcp_buses_{now.strftime('%Y%m%d_%H%M%S')}.ndjson.gz"
    )


# ─── Core Ingestion ──────────────────────────────────────────────────


def ingest_once() -> tuple[int, Path]:
    """Fetch → normalise → gzip → write.  Returns (record_count, path)."""
    now = datetime.now(timezone.utc)
    fallback_ts = now.isoformat()

    # 1. Fetch upstream
    resp = requests.get(
        UPSTREAM_URL,
        timeout=FETCH_TIMEOUT_S,
        headers={"Accept": "application/json"},
    )
    resp.raise_for_status()
    entities: list[dict[str, Any]] = resp.json()

    if not isinstance(entities, list) or len(entities) == 0:
        raise ValueError(f"Unexpected payload: expected non-empty array, got {type(entities).__name__}")

    # 2. Normalise
    records = [normalise(e, fallback_ts) for e in entities]

    # 3. Serialise as NDJSON
    ndjson = "\n".join(json.dumps(r, separators=(",", ":")) for r in records) + "\n"

    # 4. Gzip compress & write
    out_path = build_object_path(now)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        f.write(ndjson)

    return len(records), out_path


# ─── Main Loop ────────────────────────────────────────────────────────


def main() -> None:
    log.info("Starting STCP bus ingestion service")
    log.info("  Upstream:  %s", UPSTREAM_URL)
    log.info("  Interval:  %ds", FETCH_INTERVAL_S)
    log.info("  Data dir:  %s", DATA_DIR)

    consecutive_errors = 0

    while _running:
        loop_start = time.monotonic()

        try:
            count, path = ingest_once()
            log.info("OK — %d records → %s", count, path)
            consecutive_errors = 0
        except Exception:
            consecutive_errors += 1
            log.exception("Fetch failed (consecutive: %d)", consecutive_errors)

            # Back off if upstream is persistently down (max 60s)
            if consecutive_errors >= 5:
                backoff = min(60, FETCH_INTERVAL_S * consecutive_errors)
                log.warning("Backing off for %ds", backoff)
                time.sleep(backoff)
                continue

        # Sleep the remaining time to maintain the interval
        elapsed = time.monotonic() - loop_start
        sleep_for = max(0, FETCH_INTERVAL_S - elapsed)
        if sleep_for > 0 and _running:
            time.sleep(sleep_for)

    log.info("Shutdown complete.")


if __name__ == "__main__":
    main()
