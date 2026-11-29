# STCP Final Integrated Dataset Report

Generated: 2026-11-05T16:01:51.351120
Date Range: **2026-10-15 00:00:00** to **2026-11-05 00:00:00** (~3 weeks of telemetry)

## High-Level Overview

| Metric | Value |
|---|---|
| **Total Stop Arrivals Observed** | **2,111,513** |
| **Total Trips Executed** | **71,618** |
| **Distinct Routes Active** | **71** |
| **Active Bus Fleet Count** | **432** buses |
| **Overall Average Delay** | **4.66 min** |
| **Overall Median Delay** | **2.88 min** |
| **Terminus Average Delay** | **5.66 min** |
| **Terminus On-Time Rate** | **20.7%** |

## Punctuality Breakdown

- **Early (< -1 min)**: 21.6%
- **On Time (-1 to +3 min)**: 29.2%
- **Late (+3 to +10 min)**: 29.0%
- **Severely Late (> +10 min)**: 20.1%

## Top Most Delayed Lines

| Line | Name | Trips Executed | Avg Delay | Late % |
|---|---|---|---|---|
| **300** | CIRCULAR HOSPITAL DE S.JOÃO-ALIADOS | 461 | +18.48 min | 87.5% |
| **302** | CIRCULAR ALIADOS-DAMIÃO DE GOIS | 464 | +17.67 min | 91.9% |
| **303** | CIRCULAR PRAÇA DA LIBERDADE-CONSTITUIÇÃO | 421 | +15.25 min | 87.2% |
| **301** | CIRCULAR HOSPITAL S.JOÃO-SÁ DA BANDEIRA | 472 | +12.71 min | 78.2% |
| **601** | CORDOARIA-AEROPORTO (Via MAR Shopping) | 1,002 | +11.42 min | 95.7% |
| **401** | BOLHÃO-S.ROQUE | 1,243 | +10.79 min | 90.2% |
| **403** | BOAVISTA (CASA MÚSICA)-CAMPANHÃ | 476 | +10.21 min | 81.7% |
| **801** | CORDOARIA-S.PEDRO DA COVA | 1,513 | +9.42 min | 91.3% |
| **704** | BOAVISTA - CODICEIRA | 1,519 | +9.26 min | 79.4% |
| **500** | PRAÇA LIBERDADE-MATOSINHOS (MERCADO) | 1,827 | +9.01 min | 84.9% |

## Datasets Structure

### 1. `stcp_stop_arrivals.parquet` (Stop Arrival Events)
Key columns:
- `trip_execution_id`: `<date>_<fleet_id>_<trip_id>`
- `route_id`, `route_short_name`, `route_long_name`, `direction_name`
- `stop_sequence`, `stop_id`, `stop_name`, `stop_lat`, `stop_lon`
- `last_stop_id`, `last_stop_name`: Previous stop along the route
- `next_stop_id`, `next_stop_name`: Upcoming stop
- `final_stop_name`: Destination terminus of the trip
- `is_last_stop`: `True` if this is the final stop / terminus
- `sched_arrival_time`, `actual_arrival_time`
- `delay_seconds`, `delay_minutes`
- `is_late` (`True` if delay > 0)
- `punctuality_status`: `'early'`, `'on_time'`, `'late'`, `'severely_late'`

### 2. `stcp_trip_summaries.parquet` & `.csv` (Trip Executions)
Key columns:
- `trip_execution_id`, `date`, `route_short_name`, `direction_name`, `fleet_id`
- `first_stop_name`, `final_stop_name` (last stop of the trip)
- `scheduled_start_time`, `actual_start_time`, `start_delay_seconds`
- `scheduled_end_time`, `actual_end_time`, `final_delay_seconds`
- `is_late_at_terminus`, `punctuality_at_terminus`
- `avg_delay_seconds`, `max_delay_seconds`, `stops_observed`

### 3. `stcp_enriched_telemetry.parquet` (Vehicle Positions)
- Every GPS ping annotated with `last_stop_name`, `next_stop_name`, `final_stop_name`, `delay_at_last_stop_minutes`, and `is_late`.
