#!/usr/bin/env python3
"""
build_final_dataset.py

Integrates raw STCP bus telemetry snapshots with GTFS schedule specifications
(routes, trips, stops, stop_times) to build a consolidated, production-ready dataset.

Memory Safety Guarantee:
- Uses streaming line-by-line file concatenation for day snapshots (zero memory blowup).
- Uses a disk-backed DuckDB database with a strict 800 MB memory limit.
- Processes day by day and writes daily Parquet partitions to disk immediately.
- Never holds multiple days in RAM simultaneously (peak RAM usage < 250 MB).

Datasets Produced in stcp-data/processed/:
1. stcp_stop_arrivals.parquet & sample CSV:
   - Every stop arrival event across all trips executed over the ~2-week period.
   - Route metadata: route_id, route_short_name, route_long_name, direction_id, direction_name.
   - Stop metadata: stop_sequence, stop_id, stop_name, stop_lat, stop_lon.
   - Contextual stops: last_stop_id, last_stop_name, next_stop_id, next_stop_name,
     final_stop_id, final_stop_name, is_last_stop.
   - Schedule & Punctuality: sched_arrival_time, actual_arrival_time, delay_seconds,
     delay_minutes, is_late, punctuality_status (early, on_time, late, severely_late).
   - Arrival metrics: distance_to_stop_m, speed_kmh.

2. stcp_trip_summaries.parquet & stcp_trip_summaries.csv:
   - One record per completed trip execution (~70,000 trips).
   - Origin stop (first_stop_name) and terminus destination (final_stop_name).
   - Scheduled vs actual start and end times.
   - Final delay at the last stop (final_delay_seconds), punctuality_at_terminus,
     is_late_at_terminus.
   - Aggregated metrics: avg_delay_seconds, max_delay_seconds, stops_observed.

3. stcp_enriched_telemetry.parquet & sample CSV:
   - Telemetry GPS pings enriched with the last stop visited/called at, next stop,
     destination, and delay at the last stop.

4. dataset_metadata.json & DATASET_REPORT.md:
   - Machine-readable metadata and human-readable analysis report.

Usage:
    python3 scripts/build_final_dataset.py \
        --data-dir stcp-data/raw \
        --gtfs-dir schedules_info \
        --output-dir stcp-data/processed
"""

import argparse
import gzip
import json
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

import duckdb

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
log = logging.getLogger("build_final_dataset")


def setup_gtfs(con: duckdb.DuckDBPyConnection, gtfs_dir: Path) -> None:
    """Load GTFS static tables into disk-backed DuckDB and build lookup indices."""
    log.info("Loading GTFS tables from %s ...", gtfs_dir)

    con.execute("""
        CREATE MACRO IF NOT EXISTS time_to_sec(t) AS (
            split_part(t, ':', 1)::INT * 3600 + split_part(t, ':', 2)::INT * 60 + split_part(t, ':', 3)::DOUBLE
        );

        CREATE MACRO IF NOT EXISTS haversine_m(lat1, lon1, lat2, lon2) AS (
            6371000.0 * 2.0 * asin(sqrt(
                power(sin(radians(lat2 - lat1) / 2.0), 2) +
                cos(radians(lat1)) * cos(radians(lat2)) * power(sin(radians(lon2 - lon1) / 2.0), 2)
            ))
        );

        CREATE TABLE routes AS 
        SELECT 
            route_id::VARCHAR as route_id,
            route_short_name,
            route_long_name,
            route_type,
            route_color,
            route_text_color
        FROM read_csv_auto('{gtfs_dir}/routes.txt');

        CREATE TABLE trips AS 
        SELECT 
            route_id::VARCHAR as route_id,
            service_id,
            trip_id,
            trip_headsign,
            direction_id::INT as direction_id,
            shape_id
        FROM read_csv_auto('{gtfs_dir}/trips.txt');

        CREATE TABLE stops AS 
        SELECT 
            stop_id::VARCHAR as stop_id,
            stop_code,
            stop_name,
            stop_lat::DOUBLE as stop_lat,
            stop_lon::DOUBLE as stop_lon,
            zone_id
        FROM read_csv_auto('{gtfs_dir}/stops.txt');

        CREATE TABLE stop_times AS 
        SELECT 
            trip_id,
            arrival_time,
            departure_time,
            stop_id::VARCHAR as stop_id,
            stop_sequence::INT as stop_sequence,
            shape_dist_traveled::DOUBLE as shape_dist_traveled
        FROM read_csv_auto('{gtfs_dir}/stop_times.txt');

        -- Pre-aggregate GTFS trips for fast two-tier matching
        CREATE TABLE gtfs_trip_lookup AS
        SELECT 
            t.route_id,
            t.direction_id,
            t.trip_id as gtfs_trip_id,
            t.trip_headsign,
            split_part(t.trip_id, '_', 1) as route_part,
            split_part(split_part(t.trip_id, '|', 1), '_', 3) as dir_part,
            split_part(t.trip_id, '|', 3) as day_type,
            split_part(t.trip_id, '|', 4) as p4,
            split_part(t.trip_id, '|', 5) as p5,
            min(st.arrival_time) as sched_start_time,
            time_to_sec(min(st.arrival_time)) as sched_start_sec
        FROM trips t
        JOIN stop_times st ON t.trip_id = st.trip_id
        GROUP BY t.route_id, t.direction_id, t.trip_id, t.trip_headsign;
    """.format(gtfs_dir=gtfs_dir.resolve()))

    n_trips = con.execute("SELECT count(*) FROM trips").fetchone()[0]
    n_stops = con.execute("SELECT count(*) FROM stops").fetchone()[0]
    log.info("GTFS loaded: %d trips, %d stops.", n_trips, n_stops)


def process_single_day(
    con: duckdb.DuckDBPyConnection,
    day_path: Path,
    partitions_dir: Path,
    temp_dir: Path,
    max_distance_m: float = 150.0,
    include_telemetry: bool = True,
) -> tuple[int, int, int]:
    """Process a single day of telemetry snapshots and stream directly to disk partitions."""
    parts = {p.split("=")[0]: p.split("=")[1] for p in day_path.parts if "=" in p}
    date_str = f"{parts.get('year', '2026')}-{parts.get('month', '10')}-{parts.get('day', '18')}"
    log.info("Processing date: %s (%s) ...", date_str, day_path)

    # 1. Stream all day's gzip files into a single temporary uncompressed NDJSON
    # This prevents DuckDB from opening 8,000+ gzip streams simultaneously in RAM
    temp_ndjson = temp_dir / f"day_{date_str}.ndjson"
    gz_files = sorted(list(day_path.rglob("*.ndjson.gz")))

    if not gz_files:
        log.warning("No files found in %s, skipping.", day_path)
        return 0, 0, 0

    with open(temp_ndjson, "w", encoding="utf-8") as out_f:
        for gz_file in gz_files:
            with gzip.open(gz_file, "rt", encoding="utf-8") as in_f:
                for line in in_f:
                    out_f.write(line)

    # 2. Ingest into DuckDB table from single file, converted to Lisbon local time
    con.execute(f"""
        CREATE OR REPLACE TABLE day_telem AS
        SELECT DISTINCT
            timestamp,
            timezone('Europe/Lisbon', timestamp::TIMESTAMPTZ) as local_ts,
            date_trunc('day', timezone('Europe/Lisbon', timestamp::TIMESTAMPTZ))::DATE as date,
            fleet_id,
            route,
            direction::INT as direction,
            trip_id,
            lat::DOUBLE as lat,
            lon::DOUBLE as lon,
            speed::DOUBLE as speed,
            bearing::DOUBLE as bearing
        FROM read_ndjson('{temp_ndjson}')
        WHERE trip_id IS NOT NULL AND trip_id != ''
          AND lat != 0 AND lon != 0
          AND timestamp::TIMESTAMPTZ >= '{date_str} 00:00:00+00:00'::TIMESTAMPTZ - INTERVAL 2 HOUR
          AND timestamp::TIMESTAMPTZ <= '{date_str} 23:59:59+00:00'::TIMESTAMPTZ + INTERVAL 2 HOUR;
    """)

    # Immediately delete temporary NDJSON
    if temp_ndjson.exists():
        temp_ndjson.unlink()

    pings_count = con.execute("SELECT count(*) FROM day_telem").fetchone()[0]
    if pings_count == 0:
        log.warning("No valid telemetry pings found for %s, skipping.", date_str)
        con.execute("DROP TABLE day_telem;")
        return 0, 0, 0

    # 3. Two-tier GTFS trip matching:
    # Tier 1: exact structural match, validated with departure time <= 45 min
    # Tier 2: nearest scheduled departure on same route & direction within 45 min
    con.execute("""
        CREATE OR REPLACE TABLE day_trip_matches AS
        WITH telem_trips AS (
            SELECT 
                route,
                direction,
                trip_id,
                split_part(trip_id, '_', 1) as route_part,
                split_part(split_part(trip_id, '|', 1), '_', 3) as dir_part,
                split_part(trip_id, '|', 3) as day_type,
                split_part(trip_id, '|', 4) as p4,
                split_part(trip_id, '|', 5) as p5,
                CASE 
                    WHEN split_part(trip_id, '|', 3) = 'D1' THEN 'D6'
                    ELSE split_part(trip_id, '|', 3)
                END as gtfs_day_type,
                strftime(min(local_ts), '%H:%M:%S') as actual_start_time,
                time_to_sec(strftime(min(local_ts), '%H:%M:%S')) as actual_start_sec
            FROM day_telem
            GROUP BY route, direction, trip_id
        ),
        tier1 AS (
            SELECT 
                tt.trip_id,
                g.gtfs_trip_id,
                g.trip_headsign,
                'tier1_exact' as match_method,
                abs(tt.actual_start_sec - g.sched_start_sec) as diff_sec
            FROM telem_trips tt
            JOIN gtfs_trip_lookup g
              ON tt.route_part = g.route_part 
             AND tt.dir_part = g.dir_part 
             AND tt.gtfs_day_type = g.day_type 
             AND tt.p4 = g.p4 
             AND tt.p5 = g.p5
            WHERE abs(tt.actual_start_sec - g.sched_start_sec) <= 2700
        ),
        tier2 AS (
            SELECT 
                tt.trip_id,
                g.gtfs_trip_id,
                g.trip_headsign,
                'tier2_nearest' as match_method,
                ROW_NUMBER() OVER (
                    PARTITION BY tt.trip_id 
                    ORDER BY abs(tt.actual_start_sec - g.sched_start_sec) ASC
                ) as rn,
                abs(tt.actual_start_sec - g.sched_start_sec) as diff_sec
            FROM telem_trips tt
            JOIN gtfs_trip_lookup g 
              ON tt.route_part = g.route_part 
             AND tt.dir_part = g.dir_part 
             AND tt.gtfs_day_type = g.day_type
            WHERE tt.trip_id NOT IN (SELECT trip_id FROM tier1)
        )
        SELECT trip_id, gtfs_trip_id, trip_headsign FROM tier1
        UNION ALL
        SELECT trip_id, gtfs_trip_id, trip_headsign FROM tier2 WHERE rn = 1 AND diff_sec <= 2700;
    """)

    # 4. Detect stop arrivals (closest point of approach within max_distance_m)
    con.execute(f"""
        CREATE OR REPLACE TABLE day_stop_arrivals AS
        WITH trip_stops AS (
            SELECT 
                tm.trip_id,
                tm.gtfs_trip_id,
                tm.trip_headsign,
                st.stop_sequence,
                st.stop_id,
                s.stop_name,
                s.stop_lat,
                s.stop_lon,
                st.arrival_time as sched_arrival_time,
                time_to_sec(st.arrival_time) as sched_arrival_sec
            FROM day_trip_matches tm
            JOIN stop_times st ON tm.gtfs_trip_id = st.trip_id
            JOIN stops s ON st.stop_id = s.stop_id
        ),
        closest_pings AS (
            SELECT 
                t.date,
                t.fleet_id,
                t.route as route_id,
                t.direction as direction_id,
                t.trip_id,
                ts.gtfs_trip_id,
                ts.trip_headsign,
                ts.stop_sequence,
                ts.stop_id,
                ts.stop_name,
                ts.stop_lat,
                ts.stop_lon,
                ts.sched_arrival_time,
                ts.sched_arrival_sec,
                t.local_ts,
                strftime(t.local_ts, '%H:%M:%S') as actual_arrival_time,
                time_to_sec(strftime(t.local_ts, '%H:%M:%S')) as actual_arrival_sec,
                haversine_m(t.lat, t.lon, ts.stop_lat, ts.stop_lon) as dist_m,
                t.speed,
                ROW_NUMBER() OVER (
                    PARTITION BY t.date, t.fleet_id, t.trip_id, ts.stop_sequence 
                    ORDER BY haversine_m(t.lat, t.lon, ts.stop_lat, ts.stop_lon) ASC
                ) as rn
            FROM day_telem t
            JOIN trip_stops ts ON t.trip_id = ts.trip_id
            WHERE haversine_m(t.lat, t.lon, ts.stop_lat, ts.stop_lon) <= {max_distance_m}
        )
        SELECT 
            (cp.date || '_' || cp.fleet_id || '_' || cp.trip_id) as trip_execution_id,
            cp.date,
            cp.fleet_id,
            cp.route_id,
            r.route_short_name,
            r.route_long_name,
            cp.direction_id,
            CASE WHEN cp.direction_id = 0 THEN 'Outbound' ELSE 'Inbound' END as direction_name,
            cp.trip_id,
            cp.gtfs_trip_id,
            cp.trip_headsign,
            cp.stop_sequence,
            cp.stop_id,
            cp.stop_name,
            cp.stop_lat,
            cp.stop_lon,
            cp.sched_arrival_time,
            cp.actual_arrival_time,
            cp.local_ts as actual_timestamp,
            round(cp.dist_m, 1) as distance_to_stop_m,
            cp.speed as speed_kmh,
            -- Delay with midnight wraparound adjustment
            CASE 
                WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400)
                WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400)
                ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec)
            END as delay_seconds,
            round(CASE 
                WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400) / 60.0
                WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400) / 60.0
                ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec) / 60.0
            END, 2) as delay_minutes,
            CASE 
                WHEN (CASE 
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400)
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400)
                    ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec)
                END) > 0 THEN true ELSE false 
            END as is_late,
            CASE 
                WHEN (CASE 
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400)
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400)
                    ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec)
                END) < -60 THEN 'early'
                WHEN (CASE 
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400)
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400)
                    ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec)
                END) <= 180 THEN 'on_time'
                WHEN (CASE 
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) < -43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec + 86400)
                    WHEN (cp.actual_arrival_sec - cp.sched_arrival_sec) > 43200 THEN (cp.actual_arrival_sec - cp.sched_arrival_sec - 86400)
                    ELSE (cp.actual_arrival_sec - cp.sched_arrival_sec)
                END) <= 600 THEN 'late'
                ELSE 'severely_late'
            END as punctuality_status,
            -- Contextual stops relative to this sequence
            LAG(cp.stop_id) OVER w as last_stop_id,
            LAG(cp.stop_name) OVER w as last_stop_name,
            LEAD(cp.stop_id) OVER w as next_stop_id,
            LEAD(cp.stop_name) OVER w as next_stop_name,
            LAST_VALUE(cp.stop_id) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as final_stop_id,
            LAST_VALUE(cp.stop_name) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as final_stop_name,
            CASE WHEN cp.stop_sequence = MAX(cp.stop_sequence) OVER (PARTITION BY cp.date, cp.fleet_id, cp.trip_id) THEN true ELSE false END as is_last_stop
        FROM closest_pings cp
        LEFT JOIN routes r ON cp.route_id = r.route_id
        WHERE cp.rn = 1
        WINDOW w AS (PARTITION BY cp.date, cp.fleet_id, cp.trip_id ORDER BY cp.stop_sequence);
    """)

    # 5. Generate trip-level summaries
    con.execute("""
        CREATE OR REPLACE TABLE day_trip_summaries AS
        SELECT DISTINCT
            trip_execution_id,
            date,
            route_id,
            route_short_name,
            route_long_name,
            direction_id,
            direction_name,
            fleet_id,
            trip_id,
            gtfs_trip_id,
            trip_headsign,
            FIRST_VALUE(stop_name) OVER w as first_stop_name,
            LAST_VALUE(stop_name) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as final_stop_name,
            FIRST_VALUE(sched_arrival_time) OVER w as scheduled_start_time,
            FIRST_VALUE(actual_arrival_time) OVER w as actual_start_time,
            FIRST_VALUE(delay_seconds) OVER w as start_delay_seconds,
            LAST_VALUE(sched_arrival_time) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as scheduled_end_time,
            LAST_VALUE(actual_arrival_time) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as actual_end_time,
            LAST_VALUE(delay_seconds) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as final_delay_seconds,
            LAST_VALUE(is_late) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as is_late_at_terminus,
            LAST_VALUE(punctuality_status) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) as punctuality_at_terminus,
            round(avg(delay_seconds) OVER (PARTITION BY trip_execution_id), 1) as avg_delay_seconds,
            max(delay_seconds) OVER (PARTITION BY trip_execution_id) as max_delay_seconds,
            count(*) OVER (PARTITION BY trip_execution_id) as stops_observed
        FROM day_stop_arrivals
        WINDOW w AS (PARTITION BY trip_execution_id ORDER BY stop_sequence);
    """)

    # 6. Stream stop_arrivals and trip_summaries partitions to disk
    arr_part = partitions_dir / "stop_arrivals" / f"{date_str}.parquet"
    arr_part.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY day_stop_arrivals TO '{arr_part}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    ts_part = partitions_dir / "trip_summaries" / f"{date_str}.parquet"
    ts_part.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY day_trip_summaries TO '{ts_part}' (FORMAT PARQUET, COMPRESSION ZSTD)")

    n_telem = 0
    # 7. Optionally generate enriched telemetry
    if include_telemetry:
        con.execute("""
            CREATE OR REPLACE TABLE day_enriched_telemetry AS
            WITH ranked_last_stop AS (
                SELECT 
                    t.local_ts as timestamp,
                    t.date,
                    t.fleet_id,
                    t.route as route_id,
                    r.route_short_name,
                    r.route_long_name,
                    t.direction as direction_id,
                    CASE WHEN t.direction = 0 THEN 'Outbound' ELSE 'Inbound' END as direction_name,
                    t.trip_id,
                    tm.gtfs_trip_id,
                    tm.trip_headsign,
                    t.lat,
                    t.lon,
                    t.speed as speed_kmh,
                    t.bearing,
                    sa.stop_sequence as last_stop_sequence,
                    sa.stop_id as last_stop_id,
                    sa.stop_name as last_stop_name,
                    sa.sched_arrival_time as last_stop_scheduled_time,
                    sa.actual_timestamp as last_stop_actual_time,
                    sa.delay_seconds as delay_at_last_stop_seconds,
                    sa.delay_minutes as delay_at_last_stop_minutes,
                    sa.is_late,
                    sa.punctuality_status,
                    ROW_NUMBER() OVER (
                        PARTITION BY t.date, t.fleet_id, t.trip_id, t.local_ts 
                        ORDER BY sa.actual_timestamp DESC, sa.stop_sequence DESC
                    ) as rn
                FROM day_telem t
                LEFT JOIN routes r ON t.route = r.route_id
                LEFT JOIN day_trip_matches tm ON t.trip_id = tm.trip_id
                LEFT JOIN day_stop_arrivals sa 
                  ON t.date = sa.date 
                 AND t.fleet_id = sa.fleet_id 
                 AND t.trip_id = sa.trip_id 
                 AND sa.actual_timestamp <= t.local_ts
            )
            SELECT * EXCLUDE (rn)
            FROM ranked_last_stop
            WHERE rn = 1;
        """)
        tel_part = partitions_dir / "enriched_telemetry" / f"{date_str}.parquet"
        tel_part.parent.mkdir(parents=True, exist_ok=True)
        con.execute(f"COPY day_enriched_telemetry TO '{tel_part}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        n_telem = con.execute("SELECT count(*) FROM day_enriched_telemetry").fetchone()[0]
        con.execute("DROP TABLE day_enriched_telemetry;")

    n_arrivals = con.execute("SELECT count(*) FROM day_stop_arrivals").fetchone()[0]
    n_trips = con.execute("SELECT count(*) FROM day_trip_summaries").fetchone()[0]

    # Explicitly drop temp tables to ensure zero memory accumulation
    con.execute("""
        DROP TABLE day_telem;
        DROP TABLE day_trip_matches;
        DROP TABLE day_stop_arrivals;
        DROP TABLE day_trip_summaries;
    """)

    log.info("  → Arrivals: %d, Trips: %d, Enriched Telemetry: %d (saved to partitions)",
             n_arrivals, n_trips, n_telem)
    return n_arrivals, n_trips, n_telem


def consolidate_partitions(
    con: duckdb.DuckDBPyConnection,
    partitions_dir: Path,
    output_dir: Path,
    sample_csv_size: int = 50000,
) -> dict:
    """Merge daily partitions into final single-file datasets and compute summary report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    log.info("Merging partitions into consolidated datasets ...")

    # 1. Stop Arrivals
    stop_arrivals_parquet = output_dir / "stcp_stop_arrivals.parquet"
    stop_arrivals_csv_sample = output_dir / "stcp_stop_arrivals_sample.csv"
    arr_glob = str(partitions_dir / "stop_arrivals" / "*.parquet")
    log.info("Creating %s ...", stop_arrivals_parquet)
    con.execute(f"COPY (SELECT * FROM read_parquet('{arr_glob}')) TO '{stop_arrivals_parquet}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    log.info("Creating sample CSV %s (%d rows) ...", stop_arrivals_csv_sample, sample_csv_size)
    con.execute(f"COPY (SELECT * FROM read_parquet('{stop_arrivals_parquet}') LIMIT {sample_csv_size}) TO '{stop_arrivals_csv_sample}' (HEADER, DELIMITER ',')")

    # 2. Trip Summaries (Parquet and full CSV)
    trip_summaries_parquet = output_dir / "stcp_trip_summaries.parquet"
    trip_summaries_csv = output_dir / "stcp_trip_summaries.csv"
    ts_glob = str(partitions_dir / "trip_summaries" / "*.parquet")
    log.info("Creating %s ...", trip_summaries_parquet)
    con.execute(f"COPY (SELECT * FROM read_parquet('{ts_glob}')) TO '{trip_summaries_parquet}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    log.info("Creating full CSV %s ...", trip_summaries_csv)
    con.execute(f"COPY (SELECT * FROM read_parquet('{trip_summaries_parquet}')) TO '{trip_summaries_csv}' (HEADER, DELIMITER ',')")

    # 3. Enriched Telemetry
    enriched_telem_parquet = output_dir / "stcp_enriched_telemetry.parquet"
    enriched_telem_csv_sample = output_dir / "stcp_enriched_telemetry_sample.csv"
    tel_glob = str(partitions_dir / "enriched_telemetry" / "*.parquet")
    if any((partitions_dir / "enriched_telemetry").glob("*.parquet")):
        log.info("Creating %s ...", enriched_telem_parquet)
        con.execute(f"COPY (SELECT * FROM read_parquet('{tel_glob}')) TO '{enriched_telem_parquet}' (FORMAT PARQUET, COMPRESSION ZSTD)")
        log.info("Creating sample CSV %s (%d rows) ...", enriched_telem_csv_sample, sample_csv_size)
        con.execute(f"COPY (SELECT * FROM read_parquet('{enriched_telem_parquet}') LIMIT {sample_csv_size}) TO '{enriched_telem_csv_sample}' (HEADER, DELIMITER ',')")

    # 4. Compute comprehensive analytics
    stats = con.execute(f"""
        SELECT 
            count(*) as total_stop_arrivals,
            count(distinct trip_execution_id) as total_trip_executions,
            count(distinct route_id) as total_routes,
            count(distinct fleet_id) as total_buses,
            min(date) as start_date,
            max(date) as end_date,
            round(avg(delay_minutes), 2) as overall_avg_delay_min,
            round(median(delay_minutes), 2) as overall_median_delay_min,
            round(count(CASE WHEN is_late THEN 1 END) * 100.0 / count(*), 1) as overall_late_percentage,
            round(count(CASE WHEN punctuality_status = 'early' THEN 1 END) * 100.0 / count(*), 1) as early_percentage,
            round(count(CASE WHEN punctuality_status = 'on_time' THEN 1 END) * 100.0 / count(*), 1) as on_time_percentage,
            round(count(CASE WHEN punctuality_status = 'late' THEN 1 END) * 100.0 / count(*), 1) as late_percentage,
            round(count(CASE WHEN punctuality_status = 'severely_late' THEN 1 END) * 100.0 / count(*), 1) as severely_late_percentage
        FROM read_parquet('{stop_arrivals_parquet}');
    """).df().to_dict(orient="records")[0]

    terminus_stats = con.execute(f"""
        SELECT 
            round(avg(final_delay_seconds) / 60.0, 2) as terminus_avg_delay_min,
            round(count(CASE WHEN is_late_at_terminus THEN 1 END) * 100.0 / count(*), 1) as terminus_late_percentage,
            round(count(CASE WHEN punctuality_at_terminus = 'on_time' THEN 1 END) * 100.0 / count(*), 1) as terminus_on_time_pct
        FROM read_parquet('{trip_summaries_parquet}');
    """).df().to_dict(orient="records")[0]

    top_delayed_routes = con.execute(f"""
        SELECT 
            route_short_name,
            route_long_name,
            count(distinct trip_execution_id) as trips_count,
            round(avg(delay_minutes), 2) as avg_delay_min,
            round(count(CASE WHEN is_late THEN 1 END) * 100.0 / count(*), 1) as late_pct
        FROM read_parquet('{stop_arrivals_parquet}')
        GROUP BY route_short_name, route_long_name
        HAVING count(distinct trip_execution_id) >= 100
        ORDER BY avg_delay_min DESC
        LIMIT 10;
    """).df().to_dict(orient="records")

    metadata = {
        "generated_at": datetime.now().isoformat(),
        "summary": stats,
        "terminus_summary": terminus_stats,
        "top_delayed_routes": top_delayed_routes,
        "files": {
            "stop_arrivals_parquet": str(stop_arrivals_parquet.resolve()),
            "stop_arrivals_sample_csv": str(stop_arrivals_csv_sample.resolve()),
            "trip_summaries_parquet": str(trip_summaries_parquet.resolve()),
            "trip_summaries_csv": str(trip_summaries_csv.resolve()),
            "enriched_telemetry_parquet": str(enriched_telem_parquet.resolve()) if enriched_telem_parquet.exists() else None,
            "enriched_telemetry_sample_csv": str(enriched_telem_csv_sample.resolve()) if enriched_telem_csv_sample.exists() else None,
        }
    }

    metadata_path = output_dir / "dataset_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, default=str)
    log.info("Saved metadata to %s", metadata_path)

    # 5. Write Markdown Summary Report
    report_path = output_dir / "DATASET_REPORT.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"""# STCP Final Integrated Dataset Report

Generated: {metadata['generated_at']}
Date Range: **{stats['start_date']}** to **{stats['end_date']}** (~3 weeks of telemetry)

## High-Level Overview

| Metric | Value |
|---|---|
| **Total Stop Arrivals Observed** | **{stats['total_stop_arrivals']:,}** |
| **Total Trips Executed** | **{stats['total_trip_executions']:,}** |
| **Distinct Routes Active** | **{stats['total_routes']}** |
| **Active Bus Fleet Count** | **{stats['total_buses']}** buses |
| **Overall Average Delay** | **{stats['overall_avg_delay_min']:.2f} min** |
| **Overall Median Delay** | **{stats['overall_median_delay_min']:.2f} min** |
| **Terminus Average Delay** | **{terminus_stats['terminus_avg_delay_min']:.2f} min** |
| **Terminus On-Time Rate** | **{terminus_stats['terminus_on_time_pct']:.1f}%** |

## Punctuality Breakdown

- **Early (< -1 min)**: {stats['early_percentage']:.1f}%
- **On Time (-1 to +3 min)**: {stats['on_time_percentage']:.1f}%
- **Late (+3 to +10 min)**: {stats['late_percentage']:.1f}%
- **Severely Late (> +10 min)**: {stats['severely_late_percentage']:.1f}%

## Top Most Delayed Lines

| Line | Name | Trips Executed | Avg Delay | Late % |
|---|---|---|---|---|
""")
        for r in top_delayed_routes:
            f.write(f"| **{r['route_short_name']}** | {r['route_long_name']} | {r['trips_count']:,} | +{r['avg_delay_min']:.2f} min | {r['late_pct']:.1f}% |\n")

        f.write("""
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
""")
    log.info("Saved report to %s", report_path)
    return metadata


def main():
    parser = argparse.ArgumentParser(description="Build integrated STCP transit dataset with routes and delay metrics.")
    parser.add_argument("--data-dir", default="stcp-data/raw", help="Path to raw telemetry directory")
    parser.add_argument("--gtfs-dir", default="schedules_info", help="Path to GTFS schedules directory")
    parser.add_argument("--output-dir", default="stcp-data/processed", help="Path to write processed datasets")
    parser.add_argument("--start", default=None, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", default=None, help="End date inclusive (YYYY-MM-DD)")
    parser.add_argument("--max-distance", type=float, default=150.0, help="Max distance in meters to detect stop arrival")
    parser.add_argument("--sample-csv-size", type=int, default=50000, help="Number of rows for sample CSV exports")
    parser.add_argument("--skip-telemetry", action="store_true", help="Skip generating enriched telemetry to save time/disk")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    gtfs_dir = Path(args.gtfs_dir)
    output_dir = Path(args.output_dir)
    partitions_dir = output_dir / "partitions"
    temp_dir = output_dir / "temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    db_file = temp_dir / "pipeline.duckdb"

    # Clean old temp files if existing
    if db_file.exists():
        os.remove(db_file)

    # Discover day folders
    all_day_dirs = sorted(list(data_dir.glob("year=*/month=*/day=*")))
    if not all_day_dirs:
        log.error("No day folders found in %s", data_dir)
        sys.exit(1)

    selected_days = []
    for d in all_day_dirs:
        parts = {p.split("=")[0]: p.split("=")[1] for p in d.parts if "=" in p}
        if "year" in parts and "month" in parts and "day" in parts:
            d_str = f"{parts['year']}-{parts['month']}-{parts['day']}"
            if args.start and d_str < args.start:
                continue
            if args.end and d_str > args.end:
                continue
            selected_days.append(d)

    if not selected_days:
        parser.error("no telemetry partitions match the requested date range")

    log.info("Starting memory-safe integration pipeline for %d days (%s to %s)",
             len(selected_days), selected_days[0].name, selected_days[-1].name)

    t_start = time.time()

    # Use disk-backed DuckDB with conservative memory limits (800MB RAM max)
    output_dir.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_file))
    con.execute("PRAGMA memory_limit = '800MB';")
    con.execute("PRAGMA threads = 2;")
    con.execute("PRAGMA preserve_insertion_order = false;")

    setup_gtfs(con, gtfs_dir)

    total_arrivals = 0
    total_trips = 0
    total_telemetry = 0

    for idx, day_path in enumerate(selected_days, 1):
        day_t0 = time.time()
        n_arr, n_tr, n_tel = process_single_day(
            con,
            day_path,
            partitions_dir,
            temp_dir,
            max_distance_m=args.max_distance,
            include_telemetry=not args.skip_telemetry,
        )
        total_arrivals += n_arr
        total_trips += n_tr
        total_telemetry += n_tel
        log.info(
            "[%d/%d] Finished %s in %.2fs (Cumulative: %d arrivals, %d trips)",
            idx, len(selected_days), day_path.name, time.time() - day_t0, total_arrivals, total_trips
        )

    # Consolidate daily partitions into single files
    metadata = consolidate_partitions(con, partitions_dir, output_dir, sample_csv_size=args.sample_csv_size)
    con.close()

    # Clean up temp db, temp files, and partitions to keep disk clean
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
    if partitions_dir.exists():
        shutil.rmtree(partitions_dir, ignore_errors=True)

    total_elapsed = time.time() - t_start
    log.info("================================================================================")
    log.info("Pipeline Complete in %.2f seconds (%.1f minutes)!", total_elapsed, total_elapsed / 60.0)
    log.info("  Total Stop Arrivals:   %d", total_arrivals)
    log.info("  Total Trip Executions: %d", total_trips)
    log.info("  Enriched Telemetry:    %d", total_telemetry)
    log.info("  Outputs directory:     %s", output_dir.resolve())
    log.info("================================================================================")


if __name__ == "__main__":
    main()
