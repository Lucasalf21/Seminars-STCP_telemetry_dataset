# Collecting STCP bus telemetry

The collector requests live vehicle positions from Porto Digital's FIWARE broker and saves normalised gzip NDJSON snapshots. The [root README](../README.md) has an offline walkthrough of the processing pipeline.

## Run the collector locally

From the repository root, install the collector dependencies in a Python environment and choose a writable directory for the snapshots.

```bash
python -m pip install -r code/requirements.txt
STCP_DATA_DIR="$PWD/stcp-data" python code/ingest.py
```

This contacts the live feed every ten seconds. Stop it with Ctrl+C. Snapshots are written under `stcp-data/raw/year=YYYY/month=MM/day=DD/hour=HH/`.

## Run as a systemd service

On a Debian or Ubuntu VM, run the setup script from `code/`. It installs the collector under `/opt/stcp-ingestion`, creates a service account, and enables the service.

```bash
cd code
sudo bash setup.sh
sudo systemctl status stcp-ingestion
sudo journalctl -u stcp-ingestion -f
```

Stop collection with `sudo systemctl stop stcp-ingestion`. The VM writes its snapshots under `/opt/stcp-ingestion/data/raw/`. The optional [download script](scripts/download_from_vm.sh) uses `gcloud compute scp` and can also merge a date range. Edit its VM name and zone before use, and run it from `code/`.

## Process snapshots

For analysis, install the [full requirements](../requirements.txt) from the repository root. Run the [dataset builder](scripts/build_final_dataset.py) with the raw snapshot directory, the directory containing the GTFS files, and a fresh output directory. The raw input must retain its date and hour partitions.

The [merge script](scripts/merge_snapshots.py) is an alternative for inspecting one date range as a single NDJSON file. Its `--data-dir` argument points to the parent of `raw/`.
