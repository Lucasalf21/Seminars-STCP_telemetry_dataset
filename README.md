# Porto Bus Telemetry and Schedule Matching

A Seminars project at FEUP that builds a historical transit dataset by joining STCP bus GPS snapshots with scheduled trips and stops. The pipeline produces data for arrival-time prediction, delay forecasting, and service reliability analysis.

**Team** · Rui Borges, Francisco Sousa, Lucas Alfonsi, and Martim Moniz.

## Key Features

- **High-frequency collection** samples Porto Digital’s FIWARE bus feed every 10 seconds and stores compressed snapshots by date and hour. [Collector](code/ingest.py)
- **Two-stage trip matching** looks for matching trip identifiers first, then falls back to a nearby scheduled departure on the same route and direction. The pipeline infers stop arrivals from the closest GPS observations and corrects delay calculations that cross midnight. [Dataset builder](code/scripts/build_final_dataset.py)
- **Three dataset views** separate stop arrivals, trip summaries, and enriched GPS observations. The DuckDB pipeline processes one day at a time and exports Zstandard-compressed Parquet.

![Pipeline from the Porto Digital feed to the three analysis datasets](paper/fig1_architecture.png)

## Dataset and reported results

The [course paper](paper/conference_101719.pdf) reports 3.17 million enriched GPS observations, 2.11 million inferred stop arrivals, and 71,618 distinct trip executions across 71 routes. These figures describe the original observation period from 15 October to 5 November 2026. See the [dataset report](code/stcp-data/processed/DATASET_REPORT.md) and [metadata](code/stcp-data/processed/dataset_metadata.json) for the definitions and results.

This snapshot includes the code, the GTFS inputs, the paper, and the aggregate report and metadata. The historical dataset is distributed separately. The included [synthetic telemetry sample](examples/demo.jsonl) is enough to exercise the pipeline offline.

**Full dataset** · [Google Drive download (link pending)](https://drive.google.com/drive/folders/REPLACE_WITH_FOLDER_ID)

The static schedule comes from STCP’s GTFS feed. The [Porto Open Data catalogue](https://dadosabertos.cm-porto.pt/dataset/horarios-paragens-e-rotas-stcp) lists the schedule dataset under CC0. The original GPS observations came from Porto Digital’s FIWARE bus feed.

## Run the offline demo

Use Python 3.12 and run from the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

mkdir -p .demo/raw/year=2026/month=11/day=03/hour=10
gzip -c examples/demo.jsonl > .demo/raw/year=2026/month=11/day=03/hour=10/demo.ndjson.gz

python code/scripts/build_final_dataset.py \
  --data-dir .demo/raw \
  --gtfs-dir code/schedules_info \
  --output-dir .demo/processed

cat .demo/processed/stcp_stop_arrivals_sample.csv
```

The sample produces three inferred arrivals, one trip summary, and three enriched GPS observations. To process your own snapshots, use the same builder with your raw directory, matching GTFS export, and a fresh output directory. The [collector guide](code/README.md) describes how to collect new observations.
