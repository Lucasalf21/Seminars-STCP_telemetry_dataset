# Porto Bus Telemetry and Schedule Matching

A Seminars project at FEUP that builds a historical transit dataset by joining STCP bus GPS snapshots with scheduled trips and stops. The pipeline produces data for arrival-time prediction, delay forecasting, and service reliability analysis.

**Team** · Rui Borges, Francisco Sousa, Lucas Alfonsi, and Martim Moniz.

## Key Features

- **High-frequency collection** samples Porto Digital’s FIWARE bus feed every 10 seconds and stores compressed snapshots by date and hour. [Collector](code/ingest.py)
- **Two-stage trip matching** looks for matching trip identifiers first, then falls back to a nearby scheduled departure on the same route and direction. The pipeline infers stop arrivals from the closest GPS observations and corrects delay calculations that cross midnight. [Dataset builder](code/scripts/build_final_dataset.py)
- **Three dataset views** separate stop arrivals, trip summaries, and enriched GPS observations. The DuckDB pipeline processes one day at a time and exports Zstandard-compressed Parquet.

![Pipeline from the Porto Digital feed to the three analysis datasets](paper/figures/fig1_architecture.png)

## Dataset and Reported Results

The [final course paper](paper/conference_101719.pdf) reports the following corpus statistics for 20 active observation days between 15 October and 5 November 2026:

| Metric | Reported result |
| --- | ---: |
| Deduplicated GPS pings | 3,172,919 |
| GTFS-matched pings | 98.93% |
| Unique trip executions | 71,618 |
| Inferred stop arrivals | 2,111,513 |
| Routes / buses | 71 / 432 |
| DuckDB memory cap | 800 MB |

Match coverage is not ground-truth matching accuracy. The paper analyses the effect of schedule version mismatches, fallback rules, sampling resolution and stop-sequence monotonicity on inferred delays. The upstream GPS feed refreshed roughly every 60 seconds despite 10-second polling.

### Prediction baselines

The final paper reports chronological holdout experiments using schedule-linked delay features versus context-only models.

| Task | Context-only HGB | Schedule-linked HGB |
| --- | ---: | ---: |
| Three-stop-ahead delay (MAE) | 7.35 min | 1.17 min |
| Severe terminal delay (AUROC) | 0.795 | 0.924 |

For downstream delays, the simple schedule-linked persistence baseline achieved 1.40 min MAE. These are **reported team results** from the final paper, not results reproduced by this repository's small offline demo. The dataset builder does not train these reference models.

![Matching and stop arrival inference](paper/figures/fig2_matching_arrival.png)

See the [dataset report](code/stcp-data/processed/DATASET_REPORT.md) and [metadata](code/stcp-data/processed/dataset_metadata.json) for table definitions and original pipeline outputs.

## Data Availability

This snapshot includes source code, GTFS inputs, the final report and figures, aggregate metadata and a [synthetic telemetry sample](examples/demo.jsonl). The large historical Parquet outputs are not stored in Git. The final paper provides a [dataset release link](https://drive.google.com/file/d/1rPZg094uXYAkiLXUhkkDTQnqa1cUUNsM/view) (external access not independently verified).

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


## Project Structure

- [code/ingest.py](code/ingest.py): FIWARE telemetry collector.
- [code/scripts/build_final_dataset.py](code/scripts/build_final_dataset.py): day-by-day DuckDB reconciliation and Parquet outputs.
- [code/schedules_info/](code/schedules_info/): static GTFS inputs.
- [examples/demo.jsonl](examples/demo.jsonl): synthetic input for the offline demo.
- [paper/conference_101719.pdf](paper/conference_101719.pdf) and [paper/figures/](paper/figures/): camera-ready paper and updated figures.

The [original academic project](https://github.com/esperaumbocado/seminars-a3) is attributed in the final paper. This portfolio snapshot keeps the original collection and processing code, with a small standalone demonstration.
