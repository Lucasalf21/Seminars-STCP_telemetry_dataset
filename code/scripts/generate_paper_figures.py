#!/usr/bin/env python3
"""
Generate high-contrast, print-legible IEEE publication figures for
paper/conference_101719.tex using Pillow and Ubuntu TrueType fonts
at full native resolution (300 DPI, no downsampling).
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

PAPER_DIR = Path(__file__).resolve().parents[2] / "paper" / "figures"
FONT_DIR = Path("/usr/share/fonts/truetype/ubuntu")

FONT_MED = str(FONT_DIR / "Ubuntu-M.ttf")
FONT_BOLD = str(FONT_DIR / "Ubuntu-B.ttf")
FONT_MONO = str(FONT_DIR / "UbuntuMono-B.ttf")

# High-contrast Palette
BG = "#FFFFFF"
TEXT_DARK = "#0F172A"
TEXT_MUTED = "#1E293B"
NAVY = "#13294B"
BLUE = "#1D4ED8"
BLUE_LIGHT = "#DBEAFE"
BLUE_BORDER = "#60A5FA"
TEAL = "#0F766E"
TEAL_LIGHT = "#CCFBF1"
TEAL_BORDER = "#2DD4BF"
AMBER = "#9A3412"
AMBER_LIGHT = "#FEF3C7"
AMBER_BORDER = "#F59E0B"
CRIMSON = "#B91C1C"
CRIMSON_LIGHT = "#FEE2E2"
CRIMSON_BORDER = "#F87171"
SLATE_BG = "#F8FAFC"
SLATE_BORDER = "#94A3B8"
GRID = "#CBD5E1"


def fnt(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    lines: list[tuple[str, ImageFont.FreeTypeFont, str]],
    line_spacing: int = 12,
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
    radius: int = 20,
    width: int = 4,
) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    p0: tuple[int, int],
    p1: tuple[int, int],
    color: str = NAVY,
    width: int = 6,
    head_len: int = 22,
    head_w: int = 13,
    label: str | None = None,
    label_font: ImageFont.FreeTypeFont | None = None,
    label_offset: tuple[int, int] = (0, -32),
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
        pad_x, pad_y = 10, 6
        draw.rounded_rectangle(
            [mx - tw // 2 - pad_x, my - th // 2 - pad_y, mx + tw // 2 + pad_x, my + th // 2 + pad_y],
            radius=8,
            fill="#FFFFFF",
            outline=color,
            width=3,
        )
        draw.text((mx - tw // 2 - bbox[0], my - th // 2 - bbox[1]), label, font=label_font, fill=color)


def draw_dashed_line(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[float, float]],
    color: str,
    width: int = 6,
    dash_len: float = 18,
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
    W, H = 2400, 1020
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    f_stage = fnt(FONT_BOLD, 36)
    f_box_t = fnt(FONT_BOLD, 33)
    f_box_s = fnt(FONT_MED, 28)
    f_mono = fnt(FONT_MONO, 27)
    f_lbl = fnt(FONT_BOLD, 26)

    # Outer Stage Containers
    draw_round_box(d, (16, 16, 1082, 1004), fill=SLATE_BG, outline=BLUE_BORDER, radius=24, width=4)
    d.text((44, 36), "STAGE I: CLOUD COLLECTION (GCP e2-micro)", font=f_stage, fill=NAVY)

    draw_round_box(d, (1118, 16, 2384, 1004), fill=SLATE_BG, outline=TEAL_BORDER, radius=24, width=4)
    d.text((1146, 36), "STAGE II: DAY-BY-DAY GTFS MATCHING (800 MB RAM)", font=f_stage, fill=TEAL)

    # Stage I Boxes
    b_broker = (42, 112, 510, 400)
    draw_round_box(d, b_broker, fill=BLUE_LIGHT, outline=BLUE, radius=18, width=4)
    draw_centered_text(d, b_broker, [
        ("Porto FIWARE Broker", f_box_t, NAVY),
        ("NGSI-v2 live bus feed", f_box_s, TEXT_DARK),
        ("~60 s refresh; no history", f_box_s, TEXT_MUTED),
    ], line_spacing=14)

    b_daemon = (42, 495, 510, 815)
    draw_round_box(d, b_daemon, fill="#FFFFFF", outline=BLUE, radius=18, width=4)
    draw_centered_text(d, b_daemon, [
        ("10 s Polling Service", f_box_t, NAVY),
        ("HTTP GET (8,640/day)", f_box_s, TEXT_DARK),
        ("Backoff on >= 5 errors", f_box_s, TEXT_MUTED),
        ("9 normalized bus fields", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    b_raw = (576, 190, 1056, 540)
    draw_round_box(d, b_raw, fill=AMBER_LIGHT, outline=AMBER, radius=18, width=4)
    draw_centered_text(d, b_raw, [
        ("Raw UTC Archive", f_box_t, AMBER),
        ("Gzip NDJSON (~35 MB/d)", f_box_s, TEXT_DARK),
        ("180,204 snapshots", f_box_s, TEXT_MUTED),
        ("Oct 15–Nov 5 (20 days)", f_box_s, TEXT_DARK),
    ], line_spacing=12)

    b_gtfs = (576, 615, 1056, 965)
    draw_round_box(d, b_gtfs, fill=AMBER_LIGHT, outline=AMBER, radius=18, width=4)
    draw_centered_text(d, b_gtfs, [
        ("Static STCP GTFS", f_box_t, AMBER),
        ("Feed v202609010910", f_mono, TEXT_DARK),
        ("71 routes | 2,548 stops", f_box_s, TEXT_MUTED),
        ("12.5k trips | 456k times", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    # Arrows inside Stage I
    draw_arrow(d, (276, 400), (276, 495), color=BLUE, label="10 s JSON", label_font=f_lbl, label_offset=(115, 0))
    draw_arrow(d, (510, 600), (576, 455), color=BLUE, label="gzip", label_font=f_lbl, label_offset=(-8, -42))

    # Stage II Boxes
    b_ingest = (1148, 112, 1742, 405)
    draw_round_box(d, b_ingest, fill="#FFFFFF", outline=TEAL, radius=18, width=4)
    draw_centered_text(d, b_ingest, [
        ("Daily Stream & Cleaning", f_box_t, TEAL),
        ("1 UTC day -> temp NDJSON", f_box_s, TEXT_DARK),
        ("Deduplicate & drop (0,0)", f_box_s, TEXT_MUTED),
        ("Europe/Lisbon (±2 h buf)", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    b_duck = (1148, 495, 1742, 965)
    draw_round_box(d, b_duck, fill=TEAL_LIGHT, outline=TEAL, radius=18, width=4)
    draw_centered_text(d, b_duck, [
        ("Out-of-Core DuckDB", f_box_t, TEAL),
        ("1. Two-Step GTFS Match", f_box_s, TEXT_DARK),
        ("Step 1: 56.7% | Step 2: 41.7%", f_mono, TEAL),
        ("2. Closest Ping (<= 150 m)", f_box_s, TEXT_DARK),
        ("3. Midnight Fix & Context", f_box_s, TEXT_DARK),
    ], line_spacing=16)

    # Output Parquet tables
    b_out1 = (1822, 118, 2360, 375)
    draw_round_box(d, b_out1, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=4)
    draw_centered_text(d, b_out1, [
        ("stcp_stop_arrivals", f_mono, NAVY),
        ("2,111,513 arrivals", f_box_t, TEXT_DARK),
        ("32 cols | 46.0 MB Zstd", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    b_out2 = (1822, 415, 2360, 672)
    draw_round_box(d, b_out2, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=4)
    draw_centered_text(d, b_out2, [
        ("stcp_trip_summaries", f_mono, NAVY),
        ("71,618 unique trips", f_box_t, TEXT_DARK),
        ("24 cols | 3.0 MB Zstd", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    b_out3 = (1822, 712, 2360, 965)
    draw_round_box(d, b_out3, fill=BLUE_LIGHT, outline=NAVY, radius=18, width=4)
    draw_centered_text(d, b_out3, [
        ("stcp_enriched_telemetry", f_mono, NAVY),
        ("3,172,919 GPS pings", f_box_t, TEXT_DARK),
        ("24 cols | 96.7 MB Zstd", f_box_s, TEXT_MUTED),
    ], line_spacing=12)

    # Cross-stage and internal arrows
    draw_arrow(d, (1056, 360), (1148, 260), color=AMBER, label="UTC Day", label_font=f_lbl, label_offset=(0, -38))
    draw_arrow(d, (1056, 790), (1148, 790), color=AMBER, label="GTFS", label_font=f_lbl, label_offset=(0, -38))
    draw_arrow(d, (1445, 405), (1445, 495), color=TEAL, label="day_telem", label_font=f_lbl, label_offset=(110, 0))

    draw_arrow(d, (1742, 600), (1822, 248), color=NAVY)
    draw_arrow(d, (1742, 680), (1822, 544), color=NAVY)
    draw_arrow(d, (1742, 775), (1822, 838), color=NAVY)

    img.save(PAPER_DIR / "fig1_architecture.png", dpi=(300, 300))


# ==============================================================================
# Figure 2: Two-Tier Trip Matching & CPA Stop-Arrival Workflow
# ==============================================================================
def make_fig2() -> None:
    W, H = 1520, 1360
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    f_title = fnt(FONT_BOLD, 42)
    f_sub = fnt(FONT_MED, 34)
    f_mono = fnt(FONT_MONO, 33)
    f_lbl = fnt(FONT_BOLD, 32)

    # Top input box
    b_in = (24, 24, 1496, 250)
    draw_round_box(d, b_in, fill=BLUE_LIGHT, outline=BLUE, radius=20, width=5)
    draw_centered_text(d, b_in, [
        ("Live Trip ID Parsing & Weekday Map", f_title, NAVY),
        ("107_0_1|291|D1|T1|N11 -> route, dir, D1->D6", f_mono, TEXT_DARK),
        ("Direct exact join = 0.0%; extract first GPS time", f_sub, TEXT_MUTED),
    ], line_spacing=14)

    # Step 1 box
    b_t1 = (24, 365, 725, 655)
    draw_round_box(d, b_t1, fill=TEAL_LIGHT, outline=TEAL, radius=20, width=5)
    draw_centered_text(d, b_t1, [
        ("Step 1: Exact Tag Match", f_title, TEAL),
        ("route, dir, day, tag1, tag2", f_mono, TEXT_DARK),
        ("Start diff <= ±45 min", f_sub, TEXT_MUTED),
        ("56.7% trips (56.1% pings)", f_title, TEAL),
    ], line_spacing=12)

    # Step 2 box
    b_t2 = (795, 365, 1496, 655)
    draw_round_box(d, b_t2, fill=AMBER_LIGHT, outline=AMBER, radius=20, width=5)
    draw_centered_text(d, b_t2, [
        ("Step 2: Nearest Fallback", f_title, AMBER),
        ("route, dir, day only", f_mono, TEXT_DARK),
        ("Closest start <= ±45 min", f_sub, TEXT_MUTED),
        ("41.7% trips (42.9% pings)", f_title, AMBER),
    ], line_spacing=12)

    # Arrows from top
    draw_arrow(d, (510, 250), (375, 365), color=TEAL, width=6, label="1st Pass", label_font=f_lbl, label_offset=(-95, -8))
    draw_arrow(d, (1010, 250), (1145, 365), color=AMBER, width=6, label="Fallback", label_font=f_lbl, label_offset=(95, -8))
    draw_arrow(d, (725, 510), (795, 510), color=CRIMSON, width=6, label="Miss", label_font=f_lbl, label_offset=(0, -48))

    # Stop Detection Box
    b_cpa = (24, 765, 1496, 1005)
    draw_round_box(d, b_cpa, fill="#FFFFFF", outline=NAVY, radius=20, width=5)
    draw_centered_text(d, b_cpa, [
        ("Stop-Arrival Detection (Closest Ping)", f_title, NAVY),
        ("Haversine <= 150.0 m to scheduled stop", f_mono, BLUE),
        ("Single closest ping per (date, fleet, trip, seq)", f_sub, TEXT_MUTED),
    ], line_spacing=14)

    draw_arrow(d, (375, 655), (510, 765), color=TEAL, width=6, label="Matched", label_font=f_lbl, label_offset=(-95, 0))
    draw_arrow(d, (1145, 655), (1010, 765), color=AMBER, width=6, label="Matched", label_font=f_lbl, label_offset=(95, 0))

    # Delay & Punctuality Box
    b_del = (24, 1110, 1496, 1336)
    draw_round_box(d, b_del, fill=CRIMSON_LIGHT, outline=CRIMSON, radius=20, width=5)
    draw_centered_text(d, b_del, [
        ("Delay & Punctuality Labeling", f_title, CRIMSON),
        ("delay = t_act - t_sched (±24 h if |delay|>12 h)", f_mono, TEXT_DARK),
        ("Early <-1m | OnTime [-1,+3m] | Late | Sev >+10m", f_sub, TEXT_MUTED),
    ], line_spacing=14)

    draw_arrow(d, (760, 1005), (760, 1110), color=NAVY, width=6, label="2.11M Arrivals", label_font=f_lbl, label_offset=(160, 0))

    img.save(PAPER_DIR / "fig2_matching_arrival.png", dpi=(300, 300))


# ==============================================================================
# Figure 3: Diurnal Delay & Arrival Volume Profile
# ==============================================================================
def make_fig3() -> None:
    W, H = 1600, 1140
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    hours = list(range(24))
    arrivals = [11106, 8550, 8236, 8545, 9026, 18115, 97031, 142321, 143099, 140534, 117471, 112494,
                114985, 122557, 126438, 126695, 129359, 133543, 139629, 136707, 112025, 67884, 42577, 42586]
    mean_delay = [1.68, 1.27, 1.61, 0.92, 0.55, -1.22, 0.78, 1.80, 5.39, 5.96, 5.33, 5.33,
                  4.57, 4.96, 5.34, 5.24, 5.60, 6.29, 7.39, 6.24, 3.20, 2.96, 2.17, 1.35]
    med_delay = [0.73, 0.82, 0.67, 0.28, 0.32, 0.75, 1.30, 1.72, 4.08, 4.30, 3.57, 3.20,
                 2.92, 3.33, 3.52, 3.42, 3.63, 4.55, 5.00, 3.50, 1.97, 2.18, 2.17, 1.60]

    f_title = fnt(FONT_BOLD, 40)
    f_ax = fnt(FONT_BOLD, 36)
    f_tick = fnt(FONT_BOLD, 32)
    f_ann = fnt(FONT_BOLD, 32)
    f_leg = fnt(FONT_BOLD, 30)

    ml, mr, mt, mb = 155, 175, 105, 140
    pw = W - ml - mr
    ph = H - mt - mb

    t_str = "Diurnal Delay & Stop-Arrival Volume (00:00–23:59)"
    tb = d.textbbox((0, 0), t_str, font=f_title)
    d.text(((W - (tb[2] - tb[0])) // 2, 24), t_str, font=f_title, fill=NAVY)

    y_min, y_max = -2.0, 10.0
    v_max = 180000.0

    def x_pos(h: int) -> float:
        return ml + (h + 0.5) * (pw / 24.0)

    def y_delay(val: float) -> float:
        return mt + ph * (1.0 - (val - y_min) / (y_max - y_min))

    def y_vol(val: float) -> float:
        return mt + ph * (1.0 - val / v_max)

    # Horizontal gridlines
    for yv in [-2, 0, 2, 4, 6, 8, 10]:
        yy = y_delay(yv)
        col = "#64748B" if yv == 0 else GRID
        w_line = 4 if yv == 0 else 2
        d.line([(ml, yy), (ml + pw, yy)], fill=col, width=w_line)
        lbl = f"{yv:+d}" if yv != 0 else "0"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((ml - 18 - (lb[2] - lb[0]), yy - (lb[3] - lb[1]) // 2 - lb[1]), lbl, font=f_tick, fill=TEXT_DARK)

    # Right axis ticks
    for vv in [0, 45000, 90000, 135000, 180000]:
        yy = y_vol(vv)
        lbl = f"{vv // 1000}k"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((ml + pw + 18, yy - (lb[3] - lb[1]) // 2 - lb[1]), lbl, font=f_tick, fill=BLUE)

    # Volume bars
    bar_w = (pw / 24.0) * 0.66
    y_bottom = mt + ph
    for h, vol in zip(hours, arrivals):
        cx = x_pos(h)
        yt = y_vol(vol)
        d.rectangle([cx - bar_w / 2, yt, cx + bar_w / 2, y_bottom], fill="#BFDBFE", outline="#60A5FA", width=2)

    d.line([(ml, y_delay(0)), (ml + pw, y_delay(0))], fill="#475569", width=4)

    # Median & Mean lines (thicker & bolder)
    med_pts = [(x_pos(h), y_delay(m)) for h, m in zip(hours, med_delay)]
    draw_dashed_line(d, med_pts, color=TEAL, width=7, dash_len=18, gap_len=10)

    mean_pts = [(x_pos(h), y_delay(m)) for h, m in zip(hours, mean_delay)]
    d.line(mean_pts, fill=CRIMSON, width=9)

    for x, y in med_pts:
        d.rectangle([x - 8, y - 8, x + 8, y + 8], fill=TEAL, outline="#FFFFFF", width=2)
    for x, y in mean_pts:
        d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=CRIMSON, outline="#FFFFFF", width=2)

    # Plot frame
    d.rectangle([ml, mt, ml + pw, mt + ph], outline=TEXT_DARK, width=4)

    # X ticks (every 3 hours + 23 for generous legibility)
    for h in hours:
        cx = x_pos(h)
        d.line([(cx, mt + ph), (cx, mt + ph + 12)], fill=TEXT_DARK, width=4)
        if h % 3 == 0 or h == 23:
            lbl = f"{h:02d}"
            lb = d.textbbox((0, 0), lbl, font=f_tick)
            d.text((cx - (lb[2] - lb[0]) // 2, mt + ph + 20), lbl, font=f_tick, fill=TEXT_DARK)

    # Axis labels
    xl = "Hour of Day (Europe/Lisbon)"
    xb = d.textbbox((0, 0), xl, font=f_ax)
    d.text((ml + (pw - (xb[2] - xb[0])) // 2, H - 62), xl, font=f_ax, fill=TEXT_DARK)

    yl_txt = "Delay (minutes)"
    ylb = d.textbbox((0, 0), yl_txt, font=f_ax)
    yl_w, yl_h = ylb[2] - ylb[0] + 20, ylb[3] - ylb[1] + 20
    yl_img = Image.new("RGBA", (yl_w, yl_h), (255, 255, 255, 0))
    yd = ImageDraw.Draw(yl_img)
    yd.text((10 - ylb[0], 10 - ylb[1]), yl_txt, font=f_ax, fill=TEXT_DARK)
    yl_rot = yl_img.rotate(90, expand=True)
    img.paste(yl_rot, (16, mt + (ph - yl_rot.height) // 2), yl_rot)

    yr_txt = "Stop Arrivals"
    yrb = d.textbbox((0, 0), yr_txt, font=f_ax)
    yr_w, yr_h = yrb[2] - yrb[0] + 20, yrb[3] - yrb[1] + 20
    yr_img = Image.new("RGBA", (yr_w, yr_h), (255, 255, 255, 0))
    yrd = ImageDraw.Draw(yr_img)
    yrd.text((10 - yrb[0], 10 - yrb[1]), yr_txt, font=f_ax, fill=BLUE)
    yr_rot = yr_img.rotate(90, expand=True)
    img.paste(yr_rot, (W - 68, mt + (ph - yr_rot.height) // 2), yr_rot)

    # Peak annotations (bigger, bold)
    x9, y9 = x_pos(9), y_delay(5.96)
    bx9, by9 = x_pos(11.7), y_delay(8.85)
    d.line([(x9 + 8, y9 - 8), (bx9 - 60, by9 + 30)], fill=CRIMSON, width=4)
    d.rounded_rectangle([bx9 - 155, by9 - 28, bx9 + 155, by9 + 30], radius=10, fill="#FFFFFF", outline=CRIMSON, width=3)
    am_lbl = "AM: +5.96 min"
    amb = d.textbbox((0, 0), am_lbl, font=f_ann)
    d.text((bx9 - (amb[2] - amb[0]) // 2 - amb[0], by9 - (amb[3] - amb[1]) // 2 - amb[1]), am_lbl, font=f_ann, fill=CRIMSON)

    x18, y18 = x_pos(18), y_delay(7.39)
    bx18, by18 = x_pos(19.2), y_delay(9.2)
    d.line([(x18 + 4, y18 - 10), (bx18 - 10, by18 + 30)], fill=CRIMSON, width=4)
    d.rounded_rectangle([bx18 - 155, by18 - 28, bx18 + 155, by18 + 30], radius=10, fill="#FFFFFF", outline=CRIMSON, width=3)
    pm_lbl = "PM: +7.39 min"
    pmb = d.textbbox((0, 0), pm_lbl, font=f_ann)
    d.text((bx18 - (pmb[2] - pmb[0]) // 2 - pmb[0], by18 - (pmb[3] - pmb[1]) // 2 - pmb[1]), pm_lbl, font=f_ann, fill=CRIMSON)

    # Legend box top-left
    lx0, ly0, lx1, ly1 = ml + 18, mt + 18, ml + 420, mt + 195
    d.rounded_rectangle([lx0, ly0, lx1, ly1], radius=12, fill="#FFFFFF", outline=TEXT_DARK, width=3)
    d.line([(lx0 + 18, ly0 + 40), (lx0 + 74, ly0 + 40)], fill=CRIMSON, width=8)
    d.ellipse([lx0 + 38, ly0 + 32, lx0 + 54, ly0 + 48], fill=CRIMSON)
    d.text((lx0 + 90, ly0 + 22), "Mean Delay", font=f_leg, fill=TEXT_DARK)

    draw_dashed_line(d, [(lx0 + 18, ly0 + 92), (lx0 + 74, ly0 + 92)], color=TEAL, width=7, dash_len=14, gap_len=8)
    d.rectangle([lx0 + 40, ly0 + 86, lx0 + 52, ly0 + 98], fill=TEAL)
    d.text((lx0 + 90, ly0 + 74), "Median Delay", font=f_leg, fill=TEXT_DARK)

    d.rectangle([lx0 + 24, ly0 + 132, lx0 + 68, ly0 + 160], fill="#BFDBFE", outline="#60A5FA", width=3)
    d.text((lx0 + 90, ly0 + 128), "Stop Arrivals", font=f_leg, fill=TEXT_DARK)

    img.save(PAPER_DIR / "fig3_diurnal_delay.png", dpi=(300, 300))


# ==============================================================================
# Figure 4: Top 10 Most Delayed Routes Horizontal Bar Chart
# ==============================================================================
def make_fig4() -> None:
    W, H = 1600, 1140
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    routes = [
        ("300  Circ. S. João–Aliados", 18.48, 87.5, True),
        ("302  Circ. Aliados–D. Góis", 17.67, 91.9, True),
        ("303  Circ. Lib.–Constituição", 15.25, 87.2, True),
        ("301  Circ. S. João–S. Band.", 12.71, 78.2, True),
        ("601  Cordoaria–Aeroporto", 11.42, 95.7, False),
        ("401  Bolhão–S. Roque", 10.79, 90.2, False),
        ("403  Boavista–Campanhã", 10.21, 81.7, False),
        ("801  Cordoaria–S. P. Cova", 9.42, 91.3, False),
        ("704  Boavista–Codiceira", 9.26, 79.4, False),
        ("500  Pç. Lib.–Matosinhos", 9.01, 84.9, False),
    ]

    f_title = fnt(FONT_BOLD, 40)
    f_ax = fnt(FONT_BOLD, 35)
    f_tick = fnt(FONT_BOLD, 32)
    f_lbl = fnt(FONT_BOLD, 32)
    f_val = fnt(FONT_BOLD, 30)

    ml, mr, mt, mb = 525, 36, 150, 130
    pw = W - ml - mr
    ph = H - mt - mb

    t_str = "Top 10 Most Delayed Routes (>= 100 Trips)"
    tb = d.textbbox((0, 0), t_str, font=f_title)
    d.text(((W - (tb[2] - tb[0])) // 2, 22), t_str, font=f_title, fill=NAVY)

    x_max = 29.0

    def x_val(v: float) -> float:
        return ml + (v / x_max) * pw

    for xv in [0, 5, 10, 15, 20, 25]:
        xx = x_val(xv)
        d.line([(xx, mt), (xx, mt + ph)], fill=GRID, width=2)
        lbl = f"{xv}"
        lb = d.textbbox((0, 0), lbl, font=f_tick)
        d.text((xx - (lb[2] - lb[0]) // 2, mt + ph + 16), lbl, font=f_tick, fill=TEXT_DARK)

    # Corpus average reference line
    x_avg = x_val(4.66)
    draw_dashed_line(d, [(x_avg, mt), (x_avg, mt + ph)], color=TEAL, width=5, dash_len=16, gap_len=10)
    d.rounded_rectangle([x_avg - 165, mt - 56, x_avg + 165, mt - 10], radius=8, fill=TEAL_LIGHT, outline=TEAL, width=3)
    avg_lbl = "Corpus Mean: 4.66 m"
    ab = d.textbbox((0, 0), avg_lbl, font=fnt(FONT_BOLD, 28))
    d.text((x_avg - (ab[2] - ab[0]) // 2 - ab[0], mt - 47), avg_lbl, font=fnt(FONT_BOLD, 28), fill=TEAL)

    n = len(routes)
    row_h = ph / n
    bar_h = row_h * 0.66

    for i, (name, avg_m, late_p, is_circ) in enumerate(routes):
        cy = mt + (i + 0.5) * row_h
        y0 = cy - bar_h / 2
        y1 = cy + bar_h / 2
        xr = x_val(avg_m)

        fill_col = "#DC2626" if is_circ else "#2563EB"
        edge_col = "#991B1B" if is_circ else "#1E40AF"
        d.rectangle([ml, y0, xr, y1], fill=fill_col, outline=edge_col, width=3)

        nb = d.textbbox((0, 0), name, font=f_lbl)
        d.text((ml - 16 - (nb[2] - nb[0]), cy - (nb[3] - nb[1]) // 2 - nb[1]), name, font=f_lbl, fill=TEXT_DARK)

        v_txt = f"+{avg_m:.2f}m ({late_p:.1f}%)"
        vb = d.textbbox((0, 0), v_txt, font=f_val)
        d.text((xr + 14, cy - (vb[3] - vb[1]) // 2 - vb[1]), v_txt, font=f_val, fill=TEXT_DARK)

    d.rectangle([ml, mt, ml + pw, mt + ph], outline=TEXT_DARK, width=4)

    xl = "Mean Stop-Arrival Delay (minutes)"
    xb = d.textbbox((0, 0), xl, font=f_ax)
    d.text((ml + (pw - (xb[2] - xb[0])) // 2, H - 58), xl, font=f_ax, fill=TEXT_DARK)

    # Legend inside bottom-right
    lx0, ly0, lx1, ly1 = ml + pw - 420, mt + ph - 142, ml + pw - 16, mt + ph - 16
    d.rounded_rectangle([lx0, ly0, lx1, ly1], radius=12, fill="#FFFFFF", outline=TEXT_DARK, width=3)
    d.rectangle([lx0 + 18, ly0 + 22, lx0 + 54, ly0 + 52], fill="#DC2626", outline="#991B1B", width=3)
    d.text((lx0 + 68, ly0 + 20), "Circular (300–303)", font=fnt(FONT_BOLD, 28), fill=TEXT_DARK)
    d.rectangle([lx0 + 18, ly0 + 74, lx0 + 54, ly0 + 104], fill="#2563EB", outline="#1E40AF", width=3)
    d.text((lx0 + 68, ly0 + 72), "Radial / Inter-Mun.", font=fnt(FONT_BOLD, 28), fill=TEXT_DARK)

    img.save(PAPER_DIR / "fig4_route_delays.png", dpi=(300, 300))


if __name__ == "__main__":
    PAPER_DIR.mkdir(parents=True, exist_ok=True)
    make_fig1()
    make_fig2()
    make_fig3()
    make_fig4()
    print("Generated 4 high-contrast figures in", PAPER_DIR)
