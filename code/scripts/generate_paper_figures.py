#!/usr/bin/env python3
"""
Generate high-resolution IEEE publication figures for paper/conference_101719.tex
using Pillow with 2x supersampling and Ubuntu TrueType fonts.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PAPER_DIR = Path(__file__).resolve().parents[2] / "paper"
FONT_DIR = Path("/usr/share/fonts/truetype/ubuntu")

FONT_REG = str(FONT_DIR / "Ubuntu-R.ttf")
FONT_BOLD = str(FONT_DIR / "Ubuntu-B.ttf")
FONT_ITAL = str(FONT_DIR / "Ubuntu-RI.ttf")
FONT_MONO = str(FONT_DIR / "UbuntuMono-R.ttf")
FONT_MONO_B = str(FONT_DIR / "UbuntuMono-B.ttf")

# Palette
BG = "#FFFFFF"
TEXT_DARK = "#1A202C"
TEXT_MUTED = "#4A5568"
NAVY = "#1B365D"
BLUE = "#2B6CB0"
BLUE_LIGHT = "#EBF4FF"
BLUE_BORDER = "#90CDF4"
TEAL = "#0F766E"
TEAL_LIGHT = "#F0FDFA"
TEAL_BORDER = "#5EEAD4"
AMBER = "#B45309"
AMBER_LIGHT = "#FFFBEB"
AMBER_BORDER = "#FCD34D"
CRIMSON = "#B91C1C"
CRIMSON_LIGHT = "#FEF2F2"
CRIMSON_BORDER = "#FCA5A5"
SLATE_BG = "#F8FAFC"
SLATE_BORDER = "#CBD5E1"
GRID = "#E2E8F0"


def fnt(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    lines: list[tuple[str, ImageFont.FreeTypeFont, str]],
    line_spacing: int = 8,
) -> None:
    x0, y0, x1, y1 = box
    cx = (x0 + x1) // 2
    heights = []
    widths = []
    for text, font, _ in lines:
        bbox = draw.textbbox((0, 0), text, font=font)
        widths.append(bbox[2] - bbox[0])
        heights.append(bbox[3] - bbox[1])
    total_h = sum(heights) + line_spacing * max(0, len(lines) - 1)
    y = y0 + (y1 - y0 - total_h) // 2
    for (text, font, color), w, h in zip(lines, widths, heights):
        bbox = draw.textbbox((0, 0), text, font=font)
        draw.text((cx - w // 2 - bbox[0], y - bbox[1]), text, font=font, fill=color)
        y += h + line_spacing


def draw_round_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: str,
    outline: str,
    radius: int = 18,
    width: int = 3,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    p0: tuple[int, int],
    p1: tuple[int, int],
    color: str = NAVY,
    width: int = 4,
    head_len: int = 18,
    head_w: int = 11,
    label: str | None = None,
    label_font: ImageFont.FreeTypeFont | None = None,
    label_offset: tuple[int, int] = (0, -28),
) -> None:
    x0, y0 = p0
    x1, y1 = p1
    dx = x1 - x0
    dy = y1 - y0
    dist = (dx * dx + dy * dy) ** 0.5
    if dist < 1:
        return
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux

    # Line ends at base of arrowhead
    bx, by = x1 - ux * head_len, y1 - uy * head_len
    draw.line([(x0, y0), (bx, by)], fill=color, width=width)
    p_left = (bx + px * head_w, by + py * head_w)
    p_right = (bx - px * head_w, by - py * head_w)
    draw.polygon([(x1, y1), p_left, p_right], fill=color)

    if label and label_font:
        mx = (x0 + x1) // 2 + label_offset[0]
        my = (y0 + y1) // 2 + label_offset[1]
        bbox = draw.textbbox((0, 0), label, font=label_font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = 8, 4
        draw.rounded_rectangle(
            [mx - tw // 2 - pad_x, my - th // 2 - pad_y, mx + tw // 2 + pad_x, my + th // 2 + pad_y],
            radius=6,
            fill="#FFFFFF",
            outline="#CBD5E1",
            width=2,
        )
        draw.text((mx - tw // 2 - bbox[0], my - th // 2 - bbox[1]), label, font=label_font, fill=color)


def draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[float, float]],
    color: str,
    width: int = 4,
    dash_len: float = 16,
    gap_len: float = 10,
) -> None:
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        dx = x1 - x0
        dy = y1 - y0
        seg_len = (dx * dx + dy * dy) ** 0.5
        if seg_len < 1e-6:
            continue
        ux, uy = dx / seg_len, dy / seg_len
        pos = 0.0
        while pos < seg_len:
            end_pos = min(pos + dash_len, seg_len)
            sx, sy = x0 + ux * pos, y0 + uy * pos
            ex, ey = x0 + ux * end_pos, y0 + uy * end_pos
            draw.line([(sx, sy), (ex, ey)], fill=color, width=width)
            pos += dash_len + gap_len


# ==============================================================================
# Figure 1: End-to-End Telemetry Acquisition & Out-of-Core Reconciliation
# ==============================================================================
def make_fig1() -> None:
    W, H = 2400, 920  # 2x supersampled -> saved at 1200x460
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    f_stage = fnt(FONT_BOLD, 28)
    f_box_t = fnt(FONT_BOLD, 25)
    f_box_s = fnt(FONT_REG, 21)
    f_mono = fnt(FONT_MONO, 20)
    f_lbl = fnt(FONT_BOLD, 19)

    # Outer Stage Containers
    draw_round_box(d, (36, 30, 1080, 886), fill=SLATE_BG, outline=BLUE_BORDER, radius=24, width=3)
    d.text((64, 52), "STAGE I: CONTINUOUS CLOUD COLLECTION (GCP e2-micro)", font=f_stage, fill=NAVY)

    draw_round_box(d, (1130, 30, 2364, 886), fill=SLATE_BG, outline=TEAL_BORDER, radius=24, width=3)
    d.text((1158, 52), "STAGE II: DAY-BY-DAY GTFS MATCHING (800 MB RAM CAP)", font=f_stage, fill=TEAL)

    # Stage I Boxes
    b_broker = (76, 130, 500, 360)
    draw_round_box(d, b_broker, fill=BLUE_LIGHT, outline=BLUE, radius=18, width=3)
    draw_centered_text(d, b_broker, [
        ("Porto Digital FIWARE", f_box_t, NAVY),
        ("NGSI-v2 Context Broker", f_box_t, NAVY),
        ("vehicleType==bus (limit=1000)", f_mono, TEXT_MUTED),
        ("Live state only (no history)", f_box_s, TEXT_MUTED),
    ])

    b_daemon = (76, 430, 500, 680)
    draw_round_box(d, b_daemon, fill="#FFFFFF", outline=BLUE, radius=18, width=3)
    draw_centered_text(d, b_daemon, [
        ("10-Second Polling Service", f_box_t, NAVY),
        ("HTTP GET every 10 s (8,640/day)", f_box_s, TEXT_DARK),
        ("Backoff: min(60, 10*err) s (>= 5)", f_mono, TEXT_MUTED),
        ("Extract 9 core bus fields", f_box_s, TEXT_MUTED),
    ])

    b_raw = (590, 270, 1040, 560)
    draw_round_box(d, b_raw, fill=AMBER_LIGHT, outline=AMBER, radius=18, width=3)
    draw_centered_text(d, b_raw, [
        ("UTC Date/Hour Raw Archive", f_box_t, AMBER),
        ("year=YYYY/month=MM/day=DD/hour=HH", f_mono, TEXT_DARK),
        ("Gzipped NDJSON snapshots", f_box_s, TEXT_MUTED),
        ("~35 MB/day compressed", f_box_s, TEXT_MUTED),
        ("Oct 15 - Nov 5, 2026 (20 active days)", f_box_s, TEXT_DARK),
    ])

    b_gtfs = (590, 630, 1040, 845)
    draw_round_box(d, b_gtfs, fill=AMBER_LIGHT, outline=AMBER, radius=18, width=3)
    draw_centered_text(d, b_gtfs, [
        ("Static STCP GTFS Schedules", f_box_t, AMBER),
        ("Feed v202609010910", f_mono, TEXT_DARK),
        ("71 routes | 2,548 stops", f_box_s, TEXT_MUTED),
        ("12,523 trips | 456,684 stop_times", f_box_s, TEXT_MUTED),
    ])

    # Arrows inside Stage I
    draw_arrow(d, (288, 360), (288, 430), color=BLUE, label="10 s JSON", label_font=f_lbl, label_offset=(95, 0))
    draw_arrow(d, (500, 540), (590, 440), color=BLUE, label="gzip", label_font=f_lbl, label_offset=(-10, -32))

    # Stage II Boxes
    b_ingest = (1170, 150, 1730, 385)
    draw_round_box(d, b_ingest, fill="#FFFFFF", outline=TEAL, radius=18, width=3)
    draw_centered_text(d, b_ingest, [
        ("Daily Stream Load & Cleaning", f_box_t, TEAL),
        ("Unpack 1 UTC day to temp NDJSON", f_box_s, TEXT_DARK),
        ("Deduplicate & drop (0,0) / empty IDs", f_box_s, TEXT_MUTED),
        ("UTC -> Europe/Lisbon (±2 h buffer)", f_mono, TEXT_MUTED),
    ])

    b_duck = (1170, 460, 1730, 845)
    draw_round_box(d, b_duck, fill=TEAL_LIGHT, outline=TEAL, radius=18, width=3)
    draw_centered_text(d, b_duck, [
        ("Out-of-Core DuckDB Pipeline", f_box_t, TEAL),
        ("1. Two-Step GTFS Trip Matching", f_box_s, TEXT_DARK),
        ("   D1 -> D6 map; start diff <= 45 min", f_mono, TEXT_MUTED),
        ("   (98.93% of GPS pings matched)", f_box_s, TEAL),
        ("2. Closest-Ping Stop Detection", f_box_s, TEXT_DARK),
        ("   Haversine <= 150 m; closest ping", f_mono, TEXT_MUTED),
        ("3. Midnight Fix & Stop Context", f_box_s, TEXT_DARK),
        ("   ±24 h rollover; prev/next/last stop", f_mono, TEXT_MUTED),
    ])

    # Output Parquet tables
    b_out1 = (1825, 160, 2325, 360)
    draw_round_box(d, b_out1, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=3)
    draw_centered_text(d, b_out1, [
        ("stcp_stop_arrivals.parquet", f_mono, NAVY),
        ("2,111,513 stop-arrival events", f_box_t, TEXT_DARK),
        ("32 cols | Zstd (46.0 MB)", f_box_s, TEXT_MUTED),
    ])

    b_out2 = (1825, 415, 2325, 615)
    draw_round_box(d, b_out2, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=3)
    draw_centered_text(d, b_out2, [
        ("stcp_trip_summaries.parquet", f_mono, NAVY),
        ("71,901 rows (71,618 unique trips)", f_box_t, TEXT_DARK),
        ("24 cols | Zstd (3.0 MB)", f_box_s, TEXT_MUTED),
    ])

    b_out3 = (1825, 670, 2325, 860)
    draw_round_box(d, b_out3, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=3)
    draw_centered_text(d, b_out3, [
        ("stcp_enriched_telemetry.parquet", f_mono, NAVY),
        ("3,172,919 GPS observations", f_box_t, TEXT_DARK),
        ("24 cols | Zstd (96.7 MB)", f_box_s, TEXT_MUTED),
    ])

    # Cross-stage and internal arrows
    draw_arrow(d, (1040, 390), (1170, 270), color=AMBER, label="UTC Day", label_font=f_lbl, label_offset=(0, -28))
    draw_arrow(d, (1040, 735), (1170, 735), color=AMBER, label="GTFS", label_font=f_lbl, label_offset=(0, -28))
    draw_arrow(d, (1450, 385), (1450, 460), color=TEAL, label="day_telem", label_font=f_lbl, label_offset=(82, 0))

    draw_arrow(d, (1730, 550), (1825, 260), color=NAVY)
    draw_arrow(d, (1730, 620), (1825, 515), color=NAVY)
    draw_arrow(d, (1730, 700), (1825, 765), color=NAVY)

    out_img = img.resize((1200, 460), Image.Resampling.LANCZOS)
    out_img.save(PAPER_DIR / "fig1_architecture.png", dpi=(300, 300))


# ==============================================================================
# Figure 2: Two-Tier Trip Matching & CPA Stop-Arrival Workflow
# ==============================================================================
def make_fig2() -> None:
    W, H = 1500, 1280  # 2x supersampled -> saved at 750x640
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    f_title = fnt(FONT_BOLD, 26)
    f_sub = fnt(FONT_REG, 22)
    f_mono = fnt(FONT_MONO, 21)
    f_lbl = fnt(FONT_BOLD, 20)

    # Top input box
    b_in = (150, 36, 1350, 215)
    draw_round_box(d, b_in, fill=BLUE_LIGHT, outline=BLUE, radius=18, width=3)
    draw_centered_text(d, b_in, [
        ("Live Bus Trip ID Parsing & Weekday Mapping", f_title, NAVY),
        ("Live trip_id = route_var_dir | block | day | tag1 | tag2   (e.g., 107_0_1|291|D1|T1|N11)", f_mono, TEXT_DARK),
        ("Replace live weekday code D1 -> GTFS D6; get bus's first observed GPS timestamp", f_sub, TEXT_MUTED),
    ])

    # Step 1 box
    b_t1 = (90, 310, 710, 560)
    draw_round_box(d, b_t1, fill=TEAL_LIGHT, outline=TEAL, radius=18, width=3)
    draw_centered_text(d, b_t1, [
        ("Step 1: Exact Tag Match", f_title, TEAL),
        ("Match route, dir, day, tag1, tag2", f_mono, TEXT_DARK),
        ("Keep if first GPS ping is within", f_sub, TEXT_MUTED),
        ("±45 min (2,700 s) of scheduled start", f_mono, TEAL),
    ])

    # Step 2 box
    b_t2 = (790, 310, 1410, 560)
    draw_round_box(d, b_t2, fill=AMBER_LIGHT, outline=AMBER, radius=18, width=3)
    draw_centered_text(d, b_t2, [
        ("Step 2: Nearest Start-Time Fallback", f_title, AMBER),
        ("For trips unmatched in Step 1:", f_sub, TEXT_MUTED),
        ("Match on (route, dir, day) only", f_mono, TEXT_DARK),
        ("Pick closest start time within ±45 min", f_mono, AMBER),
    ])

    # Merge arrows from top
    draw_arrow(d, (540, 215), (400, 310), color=TEAL, label="1st Pass", label_font=f_lbl, label_offset=(-65, -8))
    draw_arrow(d, (960, 215), (1100, 310), color=AMBER, label="Fallback", label_font=f_lbl, label_offset=(65, -8))
    draw_arrow(d, (710, 435), (790, 435), color=CRIMSON, label="Unmatched", label_font=f_lbl, label_offset=(0, -34))

    # Stop Detection Box
    b_cpa = (150, 665, 1350, 920)
    draw_round_box(d, b_cpa, fill="#FFFFFF", outline=NAVY, radius=18, width=3)
    draw_centered_text(d, b_cpa, [
        ("Stop-Arrival Detection (Closest GPS Ping)", f_title, NAVY),
        ("Join trip GPS pings with GTFS stop_times & stops; compute Haversine distance", f_sub, TEXT_DARK),
        ("Keep candidate pings within 150.0 m of each stop", f_mono, BLUE),
        ("Pick the single closest ping per (date, fleet_id, trip_id, stop_sequence)", f_sub, TEXT_MUTED),
    ])

    draw_arrow(d, (400, 560), (540, 665), color=TEAL, label="Matched", label_font=f_lbl, label_offset=(-65, 0))
    draw_arrow(d, (1100, 560), (960, 665), color=AMBER, label="Matched", label_font=f_lbl, label_offset=(65, 0))

    # Delay & Punctuality Box
    b_del = (150, 1020, 1350, 1245)
    draw_round_box(d, b_del, fill=CRIMSON_LIGHT, outline=CRIMSON, radius=18, width=3)
    draw_centered_text(d, b_del, [
        ("Delay Calculation & Punctuality Labeling", f_title, CRIMSON),
        ("delay = actual_time - sched_time; adjust ±24 h when |delay| > 12 h (midnight)", f_mono, TEXT_DARK),
        ("Early (< -1 min) | On Time (-1 to +3 min) | Late (+3 to +10 min) | Sev. Late (> +10 min)", f_sub, TEXT_DARK),
        ("Attach previous stop (last_stop), next stop (next_stop), and terminus (final_stop)", f_sub, TEXT_MUTED),
    ])

    draw_arrow(d, (750, 920), (750, 1020), color=NAVY, label="Closest Pings", label_font=f_lbl, label_offset=(110, 0))

    out_img = img.resize((750, 640), Image.Resampling.LANCZOS)
    out_img.save(PAPER_DIR / "fig2_matching_arrival.png", dpi=(300, 300))


# ==============================================================================
# Figure 3: Diurnal Delay & Arrival Volume Profile
# ==============================================================================
def make_fig3() -> None:
    W, H = 1600, 1060  # 2x supersampled -> 800x530
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    hours = list(range(24))
    arrivals = [11106, 8550, 8236, 8545, 9026, 18115, 97031, 142321, 143099, 140534, 117471, 112494,
                114985, 122557, 126438, 126695, 129359, 133543, 139629, 136707, 112025, 67884, 42577, 42586]
    mean_delay = [1.68, 1.27, 1.61, 0.92, 0.55, -1.22, 0.78, 1.80, 5.39, 5.96, 5.33, 5.33,
                  4.57, 4.96, 5.34, 5.24, 5.60, 6.29, 7.39, 6.24, 3.20, 2.96, 2.17, 1.35]
    med_delay = [0.73, 0.82, 0.67, 0.28, 0.32, 0.75, 1.30, 1.72, 4.08, 4.30, 3.57, 3.20,
                 2.92, 3.33, 3.52, 3.42, 3.63, 4.55, 5.00, 3.50, 1.97, 2.18, 2.17, 1.60]

    f_title = fnt(FONT_BOLD, 28)
    f_ax = fnt(FONT_BOLD, 22)
    f_tick = fnt(FONT_REG, 20)
    f_ann = fnt(FONT_BOLD, 18)
    f_leg = fnt(FONT_REG, 19)

    # Margins
    ml, mr, mt, mb = 145, 160, 110, 125
    pw = W - ml - mr
    ph = H - mt - mb

    # Title
    t_str = "Diurnal Schedule Deviation and Stop-Arrival Volume (00:00–23:59 WET)"
    tb = d.textbbox((0, 0), t_str, font=f_title)
    d.text(((W - (tb[2] - tb[0])) // 2, 32), t_str, font=f_title, fill=NAVY)

    # Coordinate mappers
    y_min, y_max = -2.0, 10.0
    v_max = 180000.0

    def x_pos(h: int) -> float:
        return ml + (h + 0.5) * (pw / 24.0)

    def y_delay(val: float) -> float:
        return mt + ph * (1.0 - (val - y_min) / (y_max - y_min))

    def y_vol(val: float) -> float:
        return mt + ph * (1.0 - val / v_max)

    # Horizontal gridlines for delay (-2, 0, 2, 4, 6, 8, 10)
    for yv in [-2, 0, 2, 4, 6, 8, 10]:
        yy = y_delay(yv)
        col = "#94A3B8" if yv == 0 else GRID
        w_line = 3 if yv == 0 else 2
        d.line([(ml, yy), (ml + pw, yy)], fill=col, width=w_line)
        lbl = f"{yv:+d}" if yv != 0 else "0"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((ml - 16 - (lb[2] - lb[0]), yy - (lb[3] - lb[1]) // 2 - lb[1]), lbl, font=f_tick, fill=TEXT_DARK)

    # Right axis ticks for arrivals volume (0k, 45k, 90k, 135k, 180k)
    for vv in [0, 45000, 90000, 135000, 180000]:
        yy = y_vol(vv)
        lbl = f"{vv // 1000}k"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((ml + pw + 18, yy - (lb[3] - lb[1]) // 2 - lb[1]), lbl, font=f_tick, fill=BLUE)

    # Volume bars (background)
    bar_w = (pw / 24.0) * 0.64
    y_bottom = mt + ph
    for h, vol in zip(hours, arrivals):
        cx = x_pos(h)
        yt = y_vol(vol)
        d.rectangle([cx - bar_w / 2, yt, cx + bar_w / 2, y_bottom], fill="#DBEAFE", outline="#93C5FD", width=2)

    # Re-draw zero line subtly over bars
    d.line([(ml, y_delay(0)), (ml + pw, y_delay(0))], fill="#64748B", width=3)

    # Median delay dashed line
    med_pts = [(x_pos(h), y_delay(m)) for h, m in zip(hours, med_delay)]
    draw_dashed_line(d, med_pts, color=TEAL, width=5, dash_len=16, gap_len=10)

    # Mean delay solid line
    mean_pts = [(x_pos(h), y_delay(m)) for h, m in zip(hours, mean_delay)]
    d.line(mean_pts, fill=CRIMSON, width=6)

    # Markers
    for x, y in med_pts:
        d.rectangle([x - 6, y - 6, x + 6, y + 6], fill=TEAL, outline="#FFFFFF", width=2)
    for x, y in mean_pts:
        d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=CRIMSON, outline="#FFFFFF", width=2)

    # Plot frame
    d.rectangle([ml, mt, ml + pw, mt + ph], outline=TEXT_DARK, width=3)

    # X ticks
    for h in hours:
        cx = x_pos(h)
        d.line([(cx, mt + ph), (cx, mt + ph + 10)], fill=TEXT_DARK, width=3)
        if h % 2 == 0 or h == 23:
            lbl = f"{h:02d}"
            lb = d.textbbox((0, 0), lbl, font=f_tick)
            d.text((cx - (lb[2] - lb[0]) // 2, mt + ph + 18), lbl, font=f_tick, fill=TEXT_DARK)

    # Axis labels
    xl = "Hour of Day (Europe/Lisbon Local Time)"
    xb = d.textbbox((0, 0), xl, font=f_ax)
    d.text((ml + (pw - (xb[2] - xb[0])) // 2, H - 56), xl, font=f_ax, fill=TEXT_DARK)

    # Rotated Left Y label (measure exact bbox)
    yl_txt = "Schedule Delay (minutes)"
    ylb = d.textbbox((0, 0), yl_txt, font=f_ax)
    yl_w, yl_h = ylb[2] - ylb[0] + 20, ylb[3] - ylb[1] + 20
    yl_img = Image.new("RGBA", (yl_w, yl_h), (255, 255, 255, 0))
    yd = ImageDraw.Draw(yl_img)
    yd.text((10 - ylb[0], 10 - ylb[1]), yl_txt, font=f_ax, fill=TEXT_DARK)
    yl_rot = yl_img.rotate(90, expand=True)
    img.paste(yl_rot, (28, mt + (ph - yl_rot.height) // 2), yl_rot)

    # Rotated Right Y label
    yr_txt = "Observed Stop Arrivals"
    yrb = d.textbbox((0, 0), yr_txt, font=f_ax)
    yr_w, yr_h = yrb[2] - yrb[0] + 20, yrb[3] - yrb[1] + 20
    yr_img = Image.new("RGBA", (yr_w, yr_h), (255, 255, 255, 0))
    yrd = ImageDraw.Draw(yr_img)
    yrd.text((10 - yrb[0], 10 - yrb[1]), yr_txt, font=f_ax, fill=BLUE)
    yr_rot = yr_img.rotate(90, expand=True)
    img.paste(yr_rot, (W - 64, mt + (ph - yr_rot.height) // 2), yr_rot)

    # Annotations for Peaks (placed cleanly above data, away from legend)
    # Morning peak h=9 (+5.96) -> place box to the right over h=10..13 at y~8.5
    x9, y9 = x_pos(9), y_delay(5.96)
    bx9, by9 = x_pos(11.6), y_delay(8.7)
    d.line([(x9 + 6, y9 - 6), (bx9 - 60, by9 + 24)], fill=CRIMSON, width=3)
    d.rounded_rectangle([bx9 - 125, by9 - 22, bx9 + 125, by9 + 24], radius=8, fill="#FFFFFF", outline=CRIMSON, width=2)
    am_lbl = "AM Peak: +5.96 min"
    amb = d.textbbox((0, 0), am_lbl, font=f_ann)
    d.text((bx9 - (amb[2] - amb[0]) // 2 - amb[0], by9 - (amb[3] - amb[1]) // 2 - amb[1]), am_lbl, font=f_ann, fill=CRIMSON)

    # Evening peak h=18 (+7.39) -> place box above h=18..20 at y~9.1
    x18, y18 = x_pos(18), y_delay(7.39)
    bx18, by18 = x_pos(19.0), y_delay(9.2)
    d.line([(x18 + 3, y18 - 8), (bx18 - 10, by18 + 24)], fill=CRIMSON, width=3)
    d.rounded_rectangle([bx18 - 130, by18 - 22, bx18 + 130, by18 + 24], radius=8, fill="#FFFFFF", outline=CRIMSON, width=2)
    pm_lbl = "PM Peak: +7.39 min"
    pmb = d.textbbox((0, 0), pm_lbl, font=f_ann)
    d.text((bx18 - (pmb[2] - pmb[0]) // 2 - pmb[0], by18 - (pmb[3] - pmb[1]) // 2 - pmb[1]), pm_lbl, font=f_ann, fill=CRIMSON)

    # Legend box top-left (over hours 00..05 where bars and curves are low!)
    lx0, ly0, lx1, ly1 = ml + 20, mt + 18, ml + 360, mt + 158
    d.rounded_rectangle([lx0, ly0, lx1, ly1], radius=12, fill="#FFFFFF", outline=SLATE_BORDER, width=2)
    # Mean
    d.line([(lx0 + 18, ly0 + 34), (lx0 + 66, ly0 + 34)], fill=CRIMSON, width=6)
    d.ellipse([lx0 + 35, ly0 + 27, lx0 + 49, ly0 + 41], fill=CRIMSON)
    d.text((lx0 + 82, ly0 + 21), "Mean Arrival Delay (min)", font=f_leg, fill=TEXT_DARK)
    # Median
    draw_dashed_line(d, [(lx0 + 18, ly0 + 74), (lx0 + 66, ly0 + 74)], color=TEAL, width=5, dash_len=12, gap_len=8)
    d.rectangle([lx0 + 37, ly0 + 69, lx0 + 47, ly0 + 79], fill=TEAL)
    d.text((lx0 + 82, ly0 + 61), "Median Arrival Delay (min)", font=f_leg, fill=TEXT_DARK)
    # Volume
    d.rectangle([lx0 + 26, ly0 + 102, lx0 + 58, ly0 + 124], fill="#DBEAFE", outline="#93C5FD", width=2)
    d.text((lx0 + 82, ly0 + 100), "Observed Stop Arrivals", font=f_leg, fill=TEXT_DARK)

    out_img = img.resize((800, 530), Image.Resampling.LANCZOS)
    out_img.save(PAPER_DIR / "fig3_diurnal_delay.png", dpi=(300, 300))


# ==============================================================================
# Figure 4: Top 10 Most Delayed Routes Horizontal Bar Chart
# ==============================================================================
def make_fig4() -> None:
    W, H = 1600, 1040  # 2x supersampled -> 800x520
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    routes = [
        ("300  Circular S. João – Aliados", 18.48, 87.5, 461, True),
        ("302  Circular Aliados – D. Góis", 17.67, 91.9, 464, True),
        ("303  Circular Liberdade – Constituição", 15.25, 87.2, 421, True),
        ("301  Circular S. João – Sá da Bandeira", 12.71, 78.2, 472, True),
        ("601  Cordoaria – Aeroporto", 11.42, 95.7, 1002, False),
        ("401  Bolhão – S. Roque", 10.79, 90.2, 1243, False),
        ("403  Boavista – Campanhã", 10.21, 81.7, 476, False),
        ("801  Cordoaria – S. Pedro da Cova", 9.42, 91.3, 1513, False),
        ("704  Boavista – Codiceira", 9.26, 79.4, 1519, False),
        ("500  Pç. Liberdade – Matosinhos", 9.01, 84.9, 1827, False),
    ]

    f_title = fnt(FONT_BOLD, 27)
    f_ax = fnt(FONT_BOLD, 22)
    f_tick = fnt(FONT_REG, 20)
    f_lbl = fnt(FONT_BOLD, 20)
    f_val = fnt(FONT_BOLD, 18)

    ml, mr, mt, mb = 470, 55, 138, 115
    pw = W - ml - mr
    ph = H - mt - mb

    t_str = "Top 10 Most Delayed STCP Routes (≥ 100 Executed Trips)"
    tb = d.textbbox((0, 0), t_str, font=f_title)
    d.text(((W - (tb[2] - tb[0])) // 2, 30), t_str, font=f_title, fill=NAVY)

    x_max = 31.0

    def x_val(v: float) -> float:
        return ml + (v / x_max) * pw

    # Vertical gridlines (0, 5, 10, 15, 20, 25, 30)
    for xv in [0, 5, 10, 15, 20, 25, 30]:
        xx = x_val(xv)
        d.line([(xx, mt), (xx, mt + ph)], fill=GRID, width=2)
        lbl = f"{xv}"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((xx - (lb[2] - lb[0]) // 2, mt + ph + 16), lbl, font=f_tick, fill=TEXT_DARK)

    # Corpus average reference line (4.66 min)
    x_avg = x_val(4.66)
    draw_dashed_line(d, [(x_avg, mt), (x_avg, mt + ph)], color=TEAL, width=4, dash_len=14, gap_len=10)
    d.rounded_rectangle([x_avg - 110, mt - 44, x_avg + 110, mt - 10], radius=6, fill=TEAL_LIGHT, outline=TEAL, width=2)
    avg_lbl = "Corpus Mean: 4.66 min"
    ab = d.textbbox((0, 0), avg_lbl, font=fnt(FONT_BOLD, 17))
    d.text((x_avg - (ab[2] - ab[0]) // 2 - ab[0], mt - 36), avg_lbl, font=fnt(FONT_BOLD, 17), fill=TEAL)

    # Bars
    n = len(routes)
    row_h = ph / n
    bar_h = row_h * 0.62

    for i, (name, avg_m, late_p, trips, is_circ) in enumerate(routes):
        cy = mt + (i + 0.5) * row_h
        y0 = cy - bar_h / 2
        y1 = cy + bar_h / 2
        xr = x_val(avg_m)

        fill_col = "#DC2626" if is_circ else "#2563EB"
        edge_col = "#991B1B" if is_circ else "#1E40AF"
        d.rectangle([ml, y0, xr, y1], fill=fill_col, outline=edge_col, width=2)

        # Y label
        nb = d.textbbox((0, 0), name, font=f_lbl)
        d.text((ml - 16 - (nb[2] - nb[0]), cy - (nb[3] - nb[1]) // 2 - nb[1]), name, font=f_lbl, fill=TEXT_DARK)

        # Value annotation right of bar (guaranteed inside frame)
        v_txt = f"+{avg_m:.2f} min ({late_p:.1f}% late, n={trips:,})"
        vb = d.textbbox((0, 0), v_txt, font=f_val)
        d.text((xr + 14, cy - (vb[3] - vb[1]) // 2 - vb[1]), v_txt, font=f_val, fill=TEXT_DARK)

    # Frame
    d.rectangle([ml, mt, ml + pw, mt + ph], outline=TEXT_DARK, width=3)

    # X axis label
    xl = "Mean Arrival Delay Across All Route Stops (minutes)"
    xb = d.textbbox((0, 0), xl, font=f_ax)
    d.text((ml + (pw - (xb[2] - xb[0])) // 2, H - 54), xl, font=f_ax, fill=TEXT_DARK)

    # Legend inside bottom-right (in empty space x > 21)
    lx0, ly0, lx1, ly1 = ml + pw - 360, mt + ph - 118, ml + pw - 16, mt + ph - 16
    d.rounded_rectangle([lx0, ly0, lx1, ly1], radius=10, fill="#FFFFFF", outline=SLATE_BORDER, width=2)
    d.rectangle([lx0 + 18, ly0 + 20, lx0 + 48, ly0 + 42], fill="#DC2626", outline="#991B1B", width=2)
    d.text((lx0 + 62, ly0 + 20), "Circular Urban Lines (300–303)", font=fnt(FONT_BOLD, 17), fill=TEXT_DARK)
    d.rectangle([lx0 + 18, ly0 + 58, lx0 + 48, ly0 + 80], fill="#2563EB", outline="#1E40AF", width=2)
    d.text((lx0 + 62, ly0 + 58), "Radial / Inter-Municipal Lines", font=fnt(FONT_BOLD, 17), fill=TEXT_DARK)

    out_img = img.resize((800, 520), Image.Resampling.LANCZOS)
    out_img.save(PAPER_DIR / "fig4_route_delays.png", dpi=(300, 300))


if __name__ == "__main__":
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    print("Generated 4 figures in", PAPER_DIR)
