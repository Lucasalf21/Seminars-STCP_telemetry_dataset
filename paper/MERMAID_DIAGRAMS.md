# Mermaid Diagrams for the STCP Telemetry Benchmark Paper

These Mermaid diagrams correspond directly to the architecture, reconciliation pipeline, schema relationships, and empirical charts in [conference_101719.tex](file:///home/rui-borges/feup/seminars/seminars-a3/paper/conference_101719.tex). They can be rendered in GitHub Markdown, Mermaid Live Editor, or exported to PNG/SVG for direct inclusion in the paper.

---

## 1. End-to-End Collection & Day-by-Day GTFS Matching Architecture (Fig. 1)

```mermaid
flowchart LR
    subgraph S1["Stage I: Cloud Telemetry Collection (GCP e2-micro)"]
        B["Porto Digital FIWARE Broker\nNGSI-v2 vehicleType==bus"]
        D["10-Second Polling Service\n10 s loop + min(60, 10*err) s backoff"]
        R["UTC Date/Hour Raw Archive\nyear/month/day/hour gzip NDJSON"]
        B -- "10 s JSON" --> D
        D -- "gzip NDJSON" --> R
    end

    G["Static STCP GTFS Schedules\nv202609010910: 71 routes, 2,548 stops\n12,523 trips, 456,684 stop_times"]

    subgraph S2["Stage II: Day-by-Day DuckDB Pipeline (800 MB RAM Cap)"]
        I["Daily Stream Load & Cleaning\nDeduplicate, drop (0,0) / empty IDs\nUTC to Europe/Lisbon (+-2 h buffer)"]
        E["Out-of-Core DuckDB Matching\nTwo-Step Trip Match (D1 -> D6)\nClosest GPS Ping (<= 150 m)\nMidnight Fix (+-24 h rollover)"]
        I --> E
    end

    subgraph S3["Consolidated Benchmark Tables (Zstd Parquet)"]
        O1["stcp_stop_arrivals.parquet\n2,111,513 arrivals | 32 cols | 46.0 MB"]
        O2["stcp_trip_summaries.parquet\n71,901 rows (71,618 trips) | 24 cols | 3.0 MB"]
        O3["stcp_enriched_telemetry.parquet\n3,172,919 pings | 24 cols | 96.7 MB"]
    end

    R -- "Single UTC Day" --> I
    G -- "Static Schedule" --> E
    E --> O1
    E --> O2
    E --> O3
```

---

## 2. Two-Step GTFS Trip Matching & Stop-Arrival Detection (Fig. 2)

```mermaid
flowchart TD
    A["Live Bus Trip ID Parsing\ntrip_id = route_var_dir | block | day | tag1 | tag2\nMap weekday D1 -> GTFS D6"]
    B["Step 1: Exact Tag Match\nMatch route, dir, day, tag1, tag2\nFirst GPS ping within +-45 min of start"]
    C["Step 2: Nearest Start-Time Fallback\nMatch on (route, dir, day) only\nPick closest start time within +-45 min"]
    D["Stop-Arrival Detection\nHaversine distance to each stop <= 150.0 m\nPick closest ping per stop_sequence"]
    E["Delay Calculation & Midnight Fix\ndelay = actual - sched\nAdjust +-24 h if |delay| > 12 h"]
    F["Punctuality Labels & Stop Context\nEarly (< -1m) | On Time (-1 to +3m)\nLate (+3 to +10m) | Sev. Late (> +10m)\nAttach last_stop, next_stop, final_stop"]

    A -- "1st Pass" --> B
    B -- "Unmatched" --> C
    B -- "Matched" --> D
    C -- "Matched" --> D
    D --> E
    E --> F
```

---

## 3. Multi-Granular Benchmark Entity-Relationship Schema

```mermaid
erDiagram
    STCP_TRIP_SUMMARIES ||--o{ STCP_STOP_ARRIVALS : "trip_execution_id"
    STCP_TRIP_SUMMARIES ||--o{ STCP_ENRICHED_TELEMETRY : "date + fleet_id + trip_id"
    STCP_STOP_ARRIVALS ||--o{ STCP_ENRICHED_TELEMETRY : "as_of_last_stop"

    STCP_TRIP_SUMMARIES {
        varchar trip_execution_id PK
        date date
        varchar fleet_id
        varchar route_short_name
        varchar first_stop_name
        varchar final_stop_name
        double start_delay_seconds
        double final_delay_seconds
        varchar punctuality_at_terminus
        bigint stops_observed
    }

    STCP_STOP_ARRIVALS {
        varchar trip_execution_id FK
        integer stop_sequence
        varchar stop_id
        varchar stop_name
        varchar sched_arrival_time
        timestamp actual_timestamp
        double distance_to_stop_m
        double delay_seconds
        varchar punctuality_status
        varchar last_stop_id
        varchar next_stop_id
        boolean is_last_stop
    }

    STCP_ENRICHED_TELEMETRY {
        timestamp timestamp
        date date
        varchar fleet_id
        varchar trip_id
        varchar gtfs_trip_id
        double lat
        double lon
        double speed_kmh
        double bearing
        integer last_stop_sequence
        double delay_at_last_stop_seconds
        varchar punctuality_status
    }
```

---

## 4. Diurnal Mean & Median Arrival Delay Profile (Fig. 3)

```mermaid
xychart-beta
    title "Diurnal Schedule Deviation Across 24 Service Hours (Minutes)"
    x-axis "Local Hour (Europe/Lisbon)" [00, 01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23]
    y-axis "Arrival Delay (minutes)" -2 --> 8
    line "Mean Delay (min)" [1.68, 1.27, 1.61, 0.92, 0.55, -1.22, 0.78, 1.80, 5.39, 5.96, 5.33, 5.33, 4.57, 4.96, 5.34, 5.24, 5.60, 6.29, 7.39, 6.24, 3.20, 2.96, 2.17, 1.35]
    line "Median Delay (min)" [0.73, 0.82, 0.67, 0.28, 0.32, 0.75, 1.30, 1.72, 4.08, 4.30, 3.57, 3.20, 2.92, 3.33, 3.52, 3.42, 3.63, 4.55, 5.00, 3.50, 1.97, 2.18, 2.17, 1.60]
```

---

## 5. Top 10 Most Delayed STCP Routes (Fig. 4)

```mermaid
xychart-beta
    title "Top 10 Most Delayed STCP Routes (>= 100 Executed Trips)"
    x-axis "STCP Route Line" ["300", "302", "303", "301", "601", "401", "403", "801", "704", "500"]
    y-axis "Mean Arrival Delay (minutes)" 0 --> 20
    bar [18.48, 17.67, 15.25, 12.71, 11.42, 10.79, 10.21, 9.42, 9.26, 9.01]
```
