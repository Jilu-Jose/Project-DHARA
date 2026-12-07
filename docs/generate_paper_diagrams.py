"""Generate publication-quality vector SVGs + high-DPI PNGs for DHARA paper figures.

Produces locally:
  - Fig 1 (vector study area map from real backend/app/data/beas_subbasins.geojson + ml/events/hiflo_dat.csv)
  - Fig 2 (real HiFlo-DAT event statistics 2001-2024 from ml/events/hiflo_dat.csv)
  - Fig 3, 4, 6, 7, 8, 9, 10 (all system architecture, fusion, UML, ER, DFD, and Gantt figures)
"""
from __future__ import annotations

import html
import json
import math
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "paper_figures"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

# Colorblind-friendly IEEE palette
NAVY = "#1B365D"
BLUE = "#2563EB"
TEAL = "#0F766E"
AMBER = "#D97706"
CRIMSON = "#B91C1C"
SLATE = "#334155"
MUTED = "#64748B"
BORDER = "#CBD5E1"
BG_SOFT = "#F8FAFC"
BG_BLUE = "#EFF6FF"
BG_TEAL = "#F0FDFA"
BG_AMBER = "#FFFBEB"
BG_RED = "#FEF2F2"


class SVGCanvas:
    def __init__(self, width: int, height: int, bg: str = "#FFFFFF"):
        self.w = width
        self.h = height
        self.defs: list[str] = []
        self.body: list[str] = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="{bg}"/>']
        self.add_arrow_marker("arrow", SLATE)
        self.add_arrow_marker("arrow-blue", BLUE)
        self.add_arrow_marker("arrow-teal", TEAL)
        self.add_arrow_marker("arrow-red", CRIMSON)
        self.add_arrow_marker("arrow-amber", AMBER)

    def add_arrow_marker(self, mid: str, color: str):
        self.defs.append(
            f'<marker id="{mid}" viewBox="0 0 10 10" refX="8.5" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="{color}"/></marker>'
        )

    def esc(self, txt: str) -> str:
        return html.escape(str(txt), quote=True)

    def title(self, title: str, subtitle: str = ""):
        self.text(self.w / 2, 32, title, size=18, weight="700", fill=NAVY, anchor="middle")
        if subtitle:
            self.text(self.w / 2, 54, subtitle, size=12, fill=MUTED, anchor="middle")

    def rect(self, x, y, w, h, fill="#FFFFFF", stroke=SLATE, sw=1.5, rx=8, dash="", opacity=1.0):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        op = f' fill-opacity="{opacity}"' if opacity < 1 else ""
        self.body.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}{op}/>'
        )

    def circle(self, cx, cy, r, fill="#FFFFFF", stroke=SLATE, sw=1.5):
        self.body.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def ellipse(self, cx, cy, rx, ry, fill="#FFFFFF", stroke=SLATE, sw=1.5):
        self.body.append(
            f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
        )

    def line(self, x1, y1, x2, y2, stroke=SLATE, sw=1.5, dash="", marker_end="", marker_start=""):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker_end})"' if marker_end else ""
        ms = f' marker-start="url(#{marker_start})"' if marker_start else ""
        self.body.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}{ms}{me}/>'
        )

    def polyline(self, pts: list[tuple[float, float]], stroke=SLATE, sw=1.5, fill="none", dash="", marker_end=""):
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        d = f' stroke-dasharray="{dash}"' if dash else ""
        me = f' marker-end="url(#{marker_end})"' if marker_end else ""
        self.body.append(
            f'<polyline points="{pstr}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"{d}{me}/>'
        )

    def polygon(self, pts: list[tuple[float, float]], fill="#FFFFFF", stroke=SLATE, sw=1.0, opacity=1.0):
        pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.body.append(
            f'<polygon points="{pstr}" fill="{fill}" fill-opacity="{opacity}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>'
        )

    def text(self, x, y, txt: str, size=12, weight="400", fill=SLATE, anchor="start", style="normal", rotate=0.0):
        rot = f' transform="rotate({rotate:.1f} {x:.1f} {y:.1f})"' if rotate else ""
        st = f' font-style="{style}"' if style != "normal" else ""
        self.body.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="Segoe UI, Arial, Helvetica, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{st}{rot}>{self.esc(txt)}</text>'
        )

    def multiline(self, x, y, lines: list[str], size=11, line_h=15, weight="400", fill=SLATE, anchor="middle"):
        start_y = y - ((len(lines) - 1) * line_h) / 2.0
        for i, ln in enumerate(lines):
            self.text(x, start_y + i * line_h, ln, size=size, weight=weight, fill=fill, anchor=anchor)

    def box(self, x, y, w, h, title: str, lines: list[str], fill="#FFFFFF", header_fill=NAVY, stroke=SLATE, title_color="#FFFFFF"):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.5, rx=7)
        hh = 24
        self.body.append(
            f'<path d="M {x+7:.1f} {y:.1f} H {x+w-7:.1f} Q {x+w:.1f} {y:.1f} {x+w:.1f} {y+7:.1f} '
            f'V {y+hh:.1f} H {x:.1f} V {y+7:.1f} Q {x:.1f} {y:.1f} {x+7:.1f} {y:.1f} Z" fill="{header_fill}"/>'
        )
        self.text(x + w / 2, y + 16, title, size=11.5, weight="700", fill=title_color, anchor="middle")
        self.multiline(x + w / 2, y + hh + (h - hh) / 2 + 3, lines, size=10.5, line_h=14, fill=SLATE)

    def build(self) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}">'
            f'<defs>{"".join(self.defs)}</defs>'
            f'{"".join(self.body)}</svg>'
        )


def save_svg_and_png(name: str, canvas: SVGCanvas, scale: int = 2) -> tuple[Path, Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    svg_path = OUT / f"{name}.svg"
    png_path = OUT / f"{name}.png"
    html_path = OUT / f"_{name}.html"
    svg_txt = canvas.build()
    svg_path.write_text(svg_txt, encoding="utf-8")
    html_path.write_text(
        f'<!DOCTYPE html><html><body style="margin:0;padding:0;overflow:hidden;background:#fff">{svg_txt}</body></html>',
        encoding="utf-8",
    )
    browser = EDGE if EDGE.exists() else CHROME
    subprocess.run(
        [
            str(browser),
            "--headless",
            "--disable-gpu",
            f"--screenshot={png_path.resolve()}",
            f"--window-size={canvas.w},{canvas.h}",
            f"--force-device-scale-factor={scale}",
            "--hide-scrollbars",
            html_path.resolve().as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    html_path.unlink(missing_ok=True)
    return svg_path, png_path


# --------------------------------------------------------------------------- Fig 1 & 2 (Real local geojson + hiflo_dat)
def make_fig1_and_fig2():
    gj = json.loads((ROOT / "backend" / "app" / "data" / "beas_subbasins.geojson").read_text(encoding="utf-8"))
    feats = gj["features"]
    polys = [(int(f["properties"]["id"]), shape(f["geometry"]), float(f["properties"].get("mean_slope_deg", 20.0)), f["properties"]) for f in feats]

    ev = pd.read_csv(ROOT / "ml" / "events" / "hiflo_dat.csv")
    ev["date"] = pd.to_datetime(ev["date"])

    # Assign events to sub-basins by point-in-polygon (nearest fallback)
    assigned_sids = []
    for _, r in ev.iterrows():
        pt = Point(float(r["lon"]), float(r["lat"]))
        hit = next((sid for sid, geom, _, _ in polys if geom.contains(pt)), None)
        if hit is None:
            hit = min(polys, key=lambda item: item[1].distance(pt))[0]
        assigned_sids.append(hit)
    ev["subbasin_id"] = assigned_sids

    # ---- Fig 1: Study area map ----
    c = SVGCanvas(1100, 760)
    c.title(
        "Fig. 1: Study Area — Beas Basin Upstream of Pandoh Dam (Himachal Pradesh)",
        f"{len(polys)} HydroBASINS Level-12 Sub-Basins & {len(ev)} Geocoded Flood Events (2001–2024)",
    )
    # Map bounding box
    xs = [x for _, g, _, _ in polys for x in (g.bounds[0], g.bounds[2])]
    ys = [y for _, g, _, _ in polys for y in (g.bounds[1], g.bounds[3])]
    lon0, lon1 = min(xs) - 0.08, max(xs) + 0.08
    lat0, lat1 = min(ys) - 0.06, max(ys) + 0.06
    mx, my, mw, mh = 95, 85, 720, 610
    c.rect(mx, my, mw, mh, fill="#F8FAFC", stroke=SLATE, sw=1.5, rx=4)

    def proj(lon, lat):
        px = mx + (lon - lon0) / (lon1 - lon0) * mw
        py = my + mh - (lat - lat0) / (lat1 - lat0) * mh
        return px, py

    # Grid lines
    for lon_t in [77.0, 77.2, 77.4, 77.6, 77.8]:
        px, _ = proj(lon_t, lat0)
        if mx + 10 < px < mx + mw - 10:
            c.line(px, my, px, my + mh, stroke="#E2E8F0", sw=1, dash="4,4")
            c.text(px, my + mh + 18, f"{lon_t:.1f}°E", size=10.5, fill=MUTED, anchor="middle")
    for lat_t in [31.5, 31.7, 31.9, 32.1, 32.3, 32.5]:
        _, py = proj(lon0, lat_t)
        if my + 10 < py < my + mh - 10:
            c.line(mx, py, mx + mw, py, stroke="#E2E8F0", sw=1, dash="4,4")
            c.text(mx - 8, py + 4, f"{lat_t:.1f}°N", size=10.5, fill=MUTED, anchor="end")

    # Color polygons by real HydroBASINS sub-basin area (km2)
    areas = [float(p.get("area_km2", p.get("SUB_AREA", 100.0))) for _, _, _, p in polys]
    amin, amax = min(areas), max(areas)

    def area_color(val: float) -> str:
        t = max(0.0, min(1.0, (val - amin) / max(1e-6, amax - amin)))
        r = int(241 - t * 92)
        g = int(245 - t * 72)
        b = int(233 - t * 95)
        return f"#{r:02x}{g:02x}{b:02x}"

    for sid, geom, _slp, props in polys:
        ar = float(props.get("area_km2", props.get("SUB_AREA", 100.0)))
        geoms = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        for poly in geoms:
            pts = [proj(x, y) for x, y in poly.exterior.coords]
            c.polygon(pts, fill=area_color(ar), stroke="#475569", sw=1.1, opacity=0.92)
        cp = geom.representative_point()
        cx, cy = proj(cp.x, cp.y)
        c.text(cx, cy + 3, str(sid), size=8, fill="#1E293B", anchor="middle")

    # Event points (highlight 2019-2024 vs 2001-2018)
    for _, r in ev.iterrows():
        px, py = proj(float(r["lon"]), float(r["lat"]))
        is_test = int(r["date"].year) >= 2019
        c.circle(px, py, 5.2 if is_test else 4.2, fill=CRIMSON if is_test else BLUE, stroke="#FFFFFF", sw=1.1)

    # Pandoh Dam outlet marker (31.671N, 77.065E) with clean pill label
    dx, dy = proj(77.065, 31.671)
    c.polygon([(dx, dy - 10), (dx + 9, dy + 7), (dx - 9, dy + 7)], fill=AMBER, stroke=NAVY, sw=1.5)
    c.rect(dx + 12, dy - 10, 128, 20, fill="#FFFFFF", stroke=NAVY, sw=0.9, rx=4, opacity=0.92)
    c.text(dx + 76, dy + 4, "Pandoh Dam (Outlet)", size=10.5, weight="700", fill=NAVY, anchor="middle")

    # Legend panel
    lx, ly, lw, lh = 835, 115, 240, 395
    c.rect(lx, ly, lw, lh, fill="#FFFFFF", stroke=BORDER, sw=1.3, rx=8)
    c.text(lx + 16, ly + 26, "Legend", size=13, weight="700", fill=NAVY)
    c.line(lx + 16, ly + 36, lx + lw - 16, ly + 36, stroke=BORDER, sw=1)
    # Events
    c.circle(lx + 26, ly + 62, 5.5, fill=BLUE, stroke="#FFFFFF", sw=1)
    c.text(lx + 42, ly + 66, "HiFlo-DAT Events (2001–2018)", size=10.5, fill=SLATE)
    c.circle(lx + 26, ly + 88, 6.0, fill=CRIMSON, stroke="#FFFFFF", sw=1)
    c.text(lx + 42, ly + 92, "Test-Era Events (2019–2024)", size=10.5, fill=SLATE)
    c.polygon([(lx + 26, ly + 109), (lx + 33, ly + 123), (lx + 19, ly + 123)], fill=AMBER, stroke=NAVY, sw=1.2)
    c.text(lx + 42, ly + 120, "Pandoh Dam Outlet", size=10.5, fill=SLATE)
    c.rect(lx + 18, ly + 138, 16, 12, fill="#DCE6D0", stroke="#475569", sw=1, rx=2)
    c.text(lx + 42, ly + 148, f"HydroBASINS L12 (n={len(polys)})", size=10.5, fill=SLATE)

    # Area ramp
    c.text(lx + 16, ly + 182, "Sub-Basin Area (km²)", size=11, weight="700", fill=NAVY)
    for idx_s in range(12):
        frac = idx_s / 11.0
        val = amin + frac * (amax - amin)
        c.rect(lx + 16 + idx_s * 17, ly + 194, 17, 14, fill=area_color(val), stroke="none", rx=0)
    c.text(lx + 16, ly + 224, f"{amin:.0f} km²", size=10, fill=MUTED)
    c.text(lx + 220, ly + 224, f"{amax:.0f} km²", size=10, fill=MUTED, anchor="end")

    # Summary stats box
    total_area = sum(float(p["area_km2"]) for _, _, _, p in polys if "area_km2" in p)
    c.text(lx + 16, ly + 258, "Catchment Summary", size=11, weight="700", fill=NAVY)
    c.multiline(
        lx + 16,
        ly + 318,
        [
            f"Sub-basins: {len(polys)} (HydroBASINS L12)",
            f"Total area: {total_area:,.0f} km²",
            f"Mean unit area: {total_area / len(polys):.1f} km²",
            f"Flood records: {len(ev)} ({ev['subbasin_id'].nunique()} sub-basins)",
            f"Unique locations: {ev[['lat','lon']].drop_duplicates().shape[0]}",
            "Elev. range: ~890 – 6,632 m",
        ],
        size=10.5,
        line_h=17,
        fill=SLATE,
        anchor="start",
    )

    # North arrow & Scale bar inside map
    c.circle(mx + mw - 38, my + 40, 18, fill="#FFFFFF", stroke=BORDER, sw=1)
    c.polygon([(mx + mw - 38, my + 26), (mx + mw - 32, my + 44), (mx + mw - 38, my + 40), (mx + mw - 44, my + 44)], fill=NAVY, stroke=NAVY, sw=0.8)
    c.text(mx + mw - 38, my + 55, "N", size=10, weight="700", fill=NAVY, anchor="middle")
    # 20 km scale bar (~0.21 deg lon at 32N)
    sx0, sy0 = mx + mw - 165, my + mh - 24
    sw_px = (0.211 / (lon1 - lon0)) * mw
    c.line(sx0, sy0, sx0 + sw_px, sy0, stroke=NAVY, sw=3)
    c.line(sx0, sy0 - 5, sx0, sy0 + 5, stroke=NAVY, sw=2)
    c.line(sx0 + sw_px, sy0 - 5, sx0 + sw_px, sy0 + 5, stroke=NAVY, sw=2)
    c.text(sx0 + sw_px / 2, sy0 - 9, "20 km", size=10, weight="700", fill=NAVY, anchor="middle")

    save_svg_and_png("fig1_study_area", c)

    # ---- Fig 2: Event Label Statistics ----
    f2 = SVGCanvas(1180, 440)
    f2.title(
        "Fig. 2: Flood Event Label Statistics (HiFlo-DAT, 2001–2024)",
        f"{len(ev)} Geocoded Records Across {ev['subbasin_id'].nunique()} HydroBASINS Level-12 Sub-Basins",
    )

    # Panel A: Per Year (2001-2024)
    yr_counts = Counter(ev["date"].dt.year)
    ax_x, ax_y, ax_w, ax_h = 65, 95, 360, 265
    f2.rect(ax_x, ax_y, ax_w, ax_h, fill="#FFFFFF", stroke=BORDER, sw=1, rx=4)
    f2.text(ax_x + ax_w / 2, ax_y - 10, "(a) Events per Year by Split", size=12, weight="700", fill=NAVY, anchor="middle")
    yrs = list(range(2001, 2025))
    ymax = max(yr_counts.values()) + 2
    for tick in range(0, ymax + 1, 5):
        ty = ax_y + ax_h - (tick / ymax) * ax_h
        f2.line(ax_x, ty, ax_x + ax_w, ty, stroke="#F1F5F9", sw=1)
        f2.text(ax_x - 6, ty + 4, str(tick), size=9.5, fill=MUTED, anchor="end")
    bw = (ax_w - 20) / len(yrs)
    for i, y_val in enumerate(yrs):
        cnt = yr_counts.get(y_val, 0)
        bh = (cnt / ymax) * ax_h
        col = TEAL if y_val <= 2014 else (AMBER if y_val <= 2018 else CRIMSON)
        bx = ax_x + 10 + i * bw
        if cnt > 0:
            f2.rect(bx + 1, ax_y + ax_h - bh, bw - 2, bh, fill=col, stroke="none", rx=1.5)
        if y_val in (2001, 2005, 2010, 2014, 2018, 2023):
            f2.text(bx + bw / 2, ax_y + ax_h + 15, str(y_val), size=8.5, fill=SLATE, anchor="middle")
    # Split legend inside Panel A
    f2.rect(ax_x + 14, ax_y + 10, 10, 10, fill=TEAL, stroke="none", rx=2)
    f2.text(ax_x + 28, ax_y + 19, "Train (01–14)", size=9, fill=SLATE)
    f2.rect(ax_x + 112, ax_y + 10, 10, 10, fill=AMBER, stroke="none", rx=2)
    f2.text(ax_x + 126, ax_y + 19, "Val (15–18)", size=9, fill=SLATE)
    f2.rect(ax_x + 202, ax_y + 10, 10, 10, fill=CRIMSON, stroke="none", rx=2)
    f2.text(ax_x + 216, ax_y + 19, "Test (19–24)", size=9, fill=SLATE)

    # Panel B: Per Month (1-12)
    m_counts = Counter(ev["date"].dt.month)
    bx0, by0, bw0, bh0 = 475, 95, 310, 265
    f2.rect(bx0, by0, bw0, bh0, fill="#FFFFFF", stroke=BORDER, sw=1, rx=4)
    f2.text(bx0 + bw0 / 2, by0 - 10, "(b) Seasonality (Events per Month)", size=12, weight="700", fill=NAVY, anchor="middle")
    mmax = max(m_counts.values()) + 5
    for tick in range(0, mmax + 1, 10):
        ty = by0 + bh0 - (tick / mmax) * bh0
        f2.line(bx0, ty, bx0 + bw0, ty, stroke="#F1F5F9", sw=1)
        f2.text(bx0 - 6, ty + 4, str(tick), size=9.5, fill=MUTED, anchor="end")
    months = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    mbw = (bw0 - 20) / 12
    for m_idx in range(1, 13):
        cnt = m_counts.get(m_idx, 0)
        bar_h = (cnt / mmax) * bh0
        mx_i = bx0 + 10 + (m_idx - 1) * mbw
        col = BLUE if 6 <= m_idx <= 9 else MUTED
        if cnt > 0:
            f2.rect(mx_i + 2, by0 + bh0 - bar_h, mbw - 4, bar_h, fill=col, stroke="none", rx=2)
            f2.text(mx_i + mbw / 2, by0 + bh0 - bar_h - 4, str(cnt), size=9, weight="700", fill=NAVY, anchor="middle")
        f2.text(mx_i + mbw / 2, by0 + bh0 + 15, months[m_idx - 1], size=9.5, fill=SLATE, anchor="middle")
    monsoon_share = sum(m_counts.get(m, 0) for m in (6, 7, 8, 9)) / max(1, len(ev)) * 100
    f2.text(bx0 + 14, by0 + 22, f"Jun–Sep Monsoon: {monsoon_share:.1f}%", size=10, weight="700", fill=BLUE)

    # Panel C: Per Sub-Basin (sorted counts)
    sb_counts = Counter(ev["subbasin_id"]).most_common(12)
    cx0, cy0, cw0, ch0 = 845, 95, 300, 265
    f2.rect(cx0, cy0, cw0, ch0, fill="#FFFFFF", stroke=BORDER, sw=1, rx=4)
    f2.text(cx0 + cw0 / 2, cy0 - 10, "(c) Events per Sub-Basin (Top 12)", size=12, weight="700", fill=NAVY, anchor="middle")
    sb_max = max(v for _, v in sb_counts) + 3
    row_h = (ch0 - 20) / max(1, len(sb_counts))
    for i, (sid, cnt) in enumerate(sb_counts):
        ry = cy0 + 10 + i * row_h
        rw = (cnt / sb_max) * (cw0 - 75)
        f2.text(cx0 + 44, ry + row_h * 0.65, f"SB-{sid}", size=9.5, fill=SLATE, anchor="end")
        f2.rect(cx0 + 50, ry + 3, rw, row_h - 6, fill=TEAL, stroke="none", rx=2)
        f2.text(cx0 + 55 + rw, ry + row_h * 0.65, str(cnt), size=9.5, weight="700", fill=NAVY)
    f2.text(590, 415, "Source: ml/events/hiflo_dat.csv matched spatially against 39 HydroBASINS Level-12 polygons", size=10, fill=MUTED, anchor="middle")
    save_svg_and_png("fig2_event_statistics", f2)


# --------------------------------------------------------------------------- Fig 3: 3-Stage Pipeline
def make_fig3_pipeline():
    c = SVGCanvas(1220, 470)
    c.title(
        "Fig. 3: DHARA Three-Stage Probabilistic Flash Flood Forecasting Architecture",
        "Late Explicit Fusion from Multi-Source Inputs to Calibrated D+1 / D+2 Alert Decisions",
    )

    # Col 1: Inputs & QC
    c.box(25, 85, 200, 175, "Operational Inputs", [
        "GPM IMERG V07 Early (0.1°, ~4h)",
        "ECMWF IFS HRES (0.25°, D+1/D+2)",
        "SMAP L4 Soil Moisture (3-d lag)",
        "ERA5-Land Temp (Train / Clim.)",
        "HydroATLAS + NASADEM (Static)",
    ], fill=BG_BLUE, header_fill=NAVY)

    c.rect(25, 285, 200, 95, fill=BG_RED, stroke=CRIMSON, sw=1.5, rx=7)
    c.text(125, 310, "QC & Completeness Gate", size=11.5, weight="700", fill=CRIMSON, anchor="middle")
    c.multiline(125, 344, ["Checks missingness, latency,", "bounds & SMAP fault mask.", "Fail → route to Rule B1."], size=10, line_h=14)

    # Col 2: Preprocessing
    c.box(270, 85, 195, 175, "Preprocessing & EQM", [
        "Area-weighted Zonal Stats",
        "(exactextract -> 39 L12 units)",
        "Monthly EQM vs IPED (2001–14)",
        "Features: rain_24h, rain_72h,",
        "API (ρ=0.85), rain_pct",
    ], fill=BG_TEAL, header_fill=TEAL)

    # B1 Fallback
    c.rect(270, 290, 620, 80, fill=BG_AMBER, stroke=AMBER, sw=1.5, rx=7, dash="6,3")
    c.text(580, 313, "Fallback Path: Baseline B1 (IMD 24h Rainfall-Threshold Rule)", size=11.5, weight="700", fill="#92400E", anchor="middle")
    c.text(580, 336, "Heavy (64.5–115.5 mm) | Very Heavy (115.6–204.4 mm) | Extremely Heavy (≥ 204.5 mm)", size=10.5, fill=SLATE, anchor="middle")
    c.text(580, 355, "Automatically activated with explicit UI reduced-input flag when Stage 1/2/3 inputs fail QC", size=10, fill=MUTED, anchor="middle")

    # Col 3: Stage 1
    c.box(510, 85, 210, 175, "Stage 1: Regional LSTM", [
        "Encoder LSTM (365-d hindcast)",
        "Handoff (h, c) → Decoder (2-d)",
        "CMAL Density Head (J = 3)",
        "Outputs (π, μ, λ, τ) for q_mm/d",
        "Samples M = 100 trajectories",
    ], fill=BG_BLUE, header_fill=BLUE)

    # Col 4: Stage 2 + Stage 3
    c.box(765, 85, 195, 175, "Stage 2 & 3: Anomaly & Head", [
        "Stage 2: ECDF Percentile u^(m)",
        "vs Sub-Basin Ref (2001–2014)",
        "Stage 3: L2 Logistic + Isotonic",
        "Predictors: ū, rain_pct, API, slope",
        "Outputs p_{s,t} + 2.5–97.5% CI",
    ], fill=BG_TEAL, header_fill=TEAL)

    # Col 5: Alerting & GIS
    c.box(1005, 85, 190, 285, "Human-in-the-Loop Alerting", [
        "Cost-Loss Thresholds (C/L)",
        "None / Watch / Warning",
        "",
        "Official Review Console:",
        "Edit, Approve or Reject",
        "(Never auto-dispatched)",
        "",
        "Bilingual EN / HI Output",
        "Leaflet Web GIS + CAP XML",
        "Email & In-App Alerts",
    ], fill="#FFFFFF", header_fill=NAVY)

    # Arrows
    c.line(225, 172, 270, 172, stroke=SLATE, sw=2, marker_end="arrow")
    c.line(125, 260, 125, 285, stroke=SLATE, sw=1.5, marker_end="arrow")
    c.line(225, 330, 270, 330, stroke=CRIMSON, sw=1.8, dash="5,3", marker_end="arrow-red")
    c.line(465, 172, 510, 172, stroke=SLATE, sw=2, marker_end="arrow")
    c.line(720, 172, 765, 172, stroke=SLATE, sw=2, marker_end="arrow")
    c.line(960, 172, 1005, 172, stroke=SLATE, sw=2, marker_end="arrow")
    c.line(890, 330, 1005, 330, stroke=AMBER, sw=1.8, dash="5,3", marker_end="arrow-amber")

    c.text(610, 430, "Outputs validated chronologically (2001–14 train / 2015–18 cal / 2019–25 test) with binding stop rule vs B1 & B2", size=10.5, fill=MUTED, anchor="middle")
    save_svg_and_png("fig3_three_stage_pipeline", c)


# --------------------------------------------------------------------------- Fig 4: Stage 1 Fusion
def make_fig4_data_fusion():
    c = SVGCanvas(1180, 480)
    c.title(
        "Fig. 4: Stage 1 Training-Data Fusion and Hindcast-Forecast LSTM Alignment",
        "Issue-Date Aligned Canonical Multi-Basin Table Without Future Leakage",
    )

    streams = [
        ("MultiMet IMERG", ["p_now (mm/day)", "UTC 2000-06 → 2024"], BG_BLUE, NAVY),
        ("Caravan ERA5-Land", ["t_mean (°C)", "Daily basin mean"], BG_BLUE, NAVY),
        ("IFS HRES Forecasts", ["fc_p_1, fc_p_2, fc_t", "Issued on t for t+1..2"], BG_AMBER, AMBER),
        ("Caravan Streamflow", ["q (mm/day) target", "t+1 and t+2 runoff"], BG_TEAL, TEAL),
        ("HydroATLAS Statics", ["area_km2, slope_deg,", "elev_mean_m (56 vars)"], "#F1F5F9", SLATE),
    ]
    for i, (t, lns, bg, hd) in enumerate(streams):
        y = 85 + i * 74
        c.box(25, y, 225, 62, t, lns, fill=bg, header_fill=hd)
        c.line(250, y + 31, 315, 250, stroke=SLATE, sw=1.5, marker_end="arrow")

    # Canonical Table
    c.box(315, 105, 285, 280, "Issue-Day Table (basin, date t)", [
        "1 row per (gauge basin, issue day t)",
        "",
        "Hindcast cols: p_now, t_mean",
        "Forecast cols: fc_p_1, fc_p_2, fc_t_1, fc_t_2",
        "Targets: q_{t+1}, q_{t+2}",
        "NaN-gap windows strictly skipped",
        "Train-only mean/std Scaler",
        "",
        "Disjoint Splits (Basin & Year):",
        "Hindcast: 01–14 / 15–18 / 19–23",
        "Forecast: 16–21 / 2022 / 23–24",
    ], fill="#FFFFFF", header_fill=NAVY)

    # Sequence Window -> Encoder -> Decoder -> CMAL
    c.line(600, 245, 650, 245, stroke=SLATE, sw=2, marker_end="arrow")

    c.box(650, 105, 225, 130, "Hindcast Window (365 d)", [
        "Days t − 364 ... t (inclusive)",
        "Inputs: [p_now, t_mean, statics]",
        "Zero-forecast mode on Beas",
        "→ Encoder LSTM (hidden=128)",
    ], fill=BG_TEAL, header_fill=TEAL)

    c.box(650, 260, 225, 125, "Forecast Window (2 d)", [
        "Days t + 1, t + 2 (valid dates)",
        "Inputs: [fc_p_k, fc_t_k, statics]",
        "Initialized by Encoder (h_T, c_T)",
        "→ Decoder LSTM (lead k=1,2)",
    ], fill=BG_AMBER, header_fill=AMBER)

    c.line(762, 235, 762, 260, stroke=BLUE, sw=2.2, marker_end="arrow-blue")
    c.text(772, 252, "(h, c) hand-off", size=9.5, weight="700", fill=BLUE)

    c.line(875, 322, 925, 245, stroke=SLATE, sw=2, marker_end="arrow")

    c.box(925, 155, 225, 180, "CMAL Mixture Head (J = 3)", [
        "p(q | h, f) = Σ π_j AL(q; μ_j, λ_j, τ_j)",
        "",
        "π = softmax, λ = softplus",
        "τ = sigmoid, μ = linear",
        "Loss: Masked CMAL NLL",
        "Evaluated by NSE & KGE CDF",
    ], fill=BG_BLUE, header_fill=BLUE)

    save_svg_and_png("fig4_stage1_data_fusion", c)


# --------------------------------------------------------------------------- Fig 6: Use Case Diagram
def draw_actor(c: SVGCanvas, x: float, y: float, label: str):
    c.circle(x, y - 22, 10, fill="#FFFFFF", stroke=NAVY, sw=1.8)
    c.line(x, y - 12, x, y + 12, stroke=NAVY, sw=1.8)
    c.line(x - 14, y - 4, x + 14, y - 4, stroke=NAVY, sw=1.8)
    c.line(x, y + 12, x - 11, y + 28, stroke=NAVY, sw=1.8)
    c.line(x, y + 12, x + 11, y + 28, stroke=NAVY, sw=1.8)
    c.text(x, y + 43, label, size=10.5, weight="700", fill=NAVY, anchor="middle")


def make_fig6_use_case():
    c = SVGCanvas(1160, 760)
    c.title(
        "Fig. 6: UML Use Case Diagram of the DHARA System",
        "Five Actors Interacting Across Thirteen Use Cases (UC-01 to UC-13)",
    )

    # System Boundary
    c.rect(220, 78, 720, 650, fill="#FAFCFF", stroke=NAVY, sw=2, rx=10)
    c.text(580, 102, "DHARA Flash Flood Early Warning System", size=13, weight="700", fill=NAVY, anchor="middle")

    # Actors
    draw_actor(c, 95, 190, "District Official")
    draw_actor(c, 95, 420, "Field Recipient")
    draw_actor(c, 95, 620, "Administrator")
    draw_actor(c, 1065, 230, "Scheduler")
    draw_actor(c, 1065, 520, "Data Analyst")

    # Use cases
    ucs = [
        ("UC-01: Authenticate (RBAC)", 400, 145, BG_BLUE),
        ("UC-02: View Live Risk Map", 400, 200, BG_BLUE),
        ("UC-03: Inspect Sub-Basin Forecast", 400, 255, BG_BLUE),
        ("UC-04: Review / Approve Alert", 400, 320, BG_AMBER),
        ("UC-05: Receive Bilingual Alert", 400, 385, BG_AMBER),
        ("UC-06: Submit Field Flood Report", 400, 450, BG_TEAL),
        ("UC-13: Export CSV / PDF / CAP", 400, 510, BG_TEAL),
        ("UC-07: Configure Thresholds", 400, 580, "#F1F5F9"),
        ("UC-08: Manage Users & Recipients", 400, 645, "#F1F5F9"),
        ("UC-09: Scheduled Data Ingest", 755, 190, BG_TEAL),
        ("UC-10: Run Forecast Pipeline", 755, 270, BG_TEAL),
        ("UC-11: Evaluate Skill & Stop Rule", 755, 460, BG_BLUE),
        ("UC-12: Train & Register Model", 755, 550, BG_BLUE),
    ]
    uc_pos = {}
    for lbl, x, y, bg in ucs:
        c.ellipse(x, y, 128, 22, fill=bg, stroke=SLATE, sw=1.3)
        c.text(x, y + 4, lbl, size=10, weight="600", fill=SLATE, anchor="middle")
        uc_pos[lbl[:5]] = (x, y)

    # Relationships
    left_links = [
        (115, 190, "UC-01"), (115, 190, "UC-02"), (115, 190, "UC-03"), (115, 190, "UC-04"), (115, 190, "UC-13"),
        (115, 420, "UC-05"), (115, 420, "UC-06"),
        (115, 620, "UC-01"), (115, 620, "UC-07"), (115, 620, "UC-08"),
    ]
    for ax, ay, uid in left_links:
        ux, uy = uc_pos[uid]
        c.line(ax, ay, ux - 128, uy, stroke=SLATE, sw=1.2)

    right_links = [
        (1045, 230, "UC-09"), (1045, 230, "UC-10"),
        (1045, 520, "UC-11"), (1045, 520, "UC-12"), (1045, 520, "UC-13"),
    ]
    for ax, ay, uid in right_links:
        ux, uy = uc_pos[uid]
        c.line(ax, ay, ux + 128, uy, stroke=SLATE, sw=1.2)

    # Include / Extend dashed links
    c.line(uc_pos["UC-04"][0], uc_pos["UC-04"][1] + 22, uc_pos["UC-05"][0], uc_pos["UC-05"][1] - 22, stroke=BLUE, sw=1.2, dash="4,3", marker_end="arrow-blue")
    c.text(468, 357, "<<triggers>>", size=9, fill=BLUE)
    c.line(uc_pos["UC-10"][0], uc_pos["UC-10"][1] - 22, uc_pos["UC-09"][0], uc_pos["UC-09"][1] + 22, stroke=BLUE, sw=1.2, dash="4,3", marker_end="arrow-blue")
    c.text(765, 233, "<<include>>", size=9, fill=BLUE)

    save_svg_and_png("fig6_use_case", c)


# --------------------------------------------------------------------------- Fig 7: System Architecture
def make_fig7_architecture():
    c = SVGCanvas(1180, 640)
    c.title(
        "Fig. 7: End-to-End DHARA Operational System Architecture",
        "Four-Layer Modular Design: Ingestion & QC, PostGIS Storage, Forecast/Alert Service, and Leaflet GIS",
    )

    tiers = [
        (80, 125, "1. External Feeds & Scheduler", BG_SOFT, NAVY),
        (225, 130, "2. Data & Model Storage Layer", BG_TEAL, TEAL),
        (375, 130, "3. Forecasting & API Service Layer", BG_BLUE, BLUE),
        (525, 95, "4. Presentation & Alert Dissemination", BG_AMBER, AMBER),
    ]
    for y, h, title, bg, bd in tiers:
        c.rect(25, y, 1130, h, fill=bg, stroke=bd, sw=1.6, rx=8)
        c.text(42, y + 22, title, size=12, weight="700", fill=bd)

    # Layer 1 boxes
    c.box(45, 112, 230, 82, "Satellite & NWP Providers", ["NASA GES DISC IMERG Early", "ECMWF IFS Open (0.25°)", "NSIDC SMAP L4 (3-d lag)"], fill="#FFFFFF", header_fill=NAVY)
    c.box(325, 112, 240, 82, "APScheduler / Docker Cron", ["Twice-daily pull (00 & 12 IST)", "15-min ingestion SLA budget", "Logs every run to INGESTION_LOG"], fill="#FFFFFF", header_fill=NAVY)
    c.box(615, 112, 245, 82, "Quality Control & Preprocessing", ["Missingness, latency, bounds QC", "exactextract zonal aggregation", "Frozen IPED EQM tables (2001–14)"], fill="#FFFFFF", header_fill=TEAL)
    c.box(910, 112, 225, 82, "MLOps & Reproducibility", ["DVC frozen datasets & splits", "MLflow model registry (active)", "Automated leakage test suite"], fill="#FFFFFF", header_fill=SLATE)

    # Layer 2 boxes
    c.box(45, 260, 410, 84, "PostgreSQL + PostGIS (3NF Database, SRID 4326)", [
        "15 core entities + INGESTION_LOG (17 relationships)",
        "GiST spatial & composite B-tree time-series indexes",
        "Stores sub-catchments, inputs, forecasts, alerts & audit trail",
    ], fill="#FFFFFF", header_fill=TEAL)
    c.box(495, 260, 310, 84, "Raster & Weight Artifact Store", [
        "IMERG/IFS GeoTIFFs, EQM JSON tables",
        "model_bundle.json & PyTorch Stage 1 ckpts",
        "Referenced by file path from MODEL_VERSION",
    ], fill="#FFFFFF", header_fill=TEAL)
    c.box(845, 260, 290, 84, "Event & Archive Store", [
        "HiFlo-DAT + SDMA/IMD verified events",
        "Field flood reports (unverified initially)",
        "Runoff reference ECDFs (2001–2014)",
    ], fill="#FFFFFF", header_fill=TEAL)

    # Layer 3 boxes
    c.box(45, 410, 340, 84, "Model Inference Service", [
        "Runs strictly through active model_id",
        "Stage 1 LSTM -> Stage 2 ECDF -> Stage 3 Head",
        "Computes D+1, D+2 prob + 95% CI",
    ], fill="#FFFFFF", header_fill=BLUE)
    c.box(425, 410, 320, 84, "Rule-Based Fallback & Thresholds", [
        "Auto-switches to IMD Rule B1 on QC failure",
        "Tags method='rule' + reduced-input banner",
        "Applies Watch / Warning cutoffs (C/L)",
    ], fill="#FFFFFF", header_fill=AMBER)
    c.box(785, 410, 350, 84, "FastAPI Backend & Bilingual Drafter", [
        "Typed OpenAPI endpoints, RBAC, HTTPS",
        "Auto-drafts Hindi / English Warning text",
        "Sub-5s GeoJSON map + CSV/PDF/CAP XML",
    ], fill="#FFFFFF", header_fill=NAVY)

    # Layer 4 boxes
    c.rect(45, 558, 340, 50, fill="#FFFFFF", stroke=SLATE, sw=1.4, rx=6)
    c.multiline(215, 583, ["Leaflet + OpenStreetMap Web GIS", "Risk polygons, uncertainty bars & QC flags"], size=10.5, weight="600")
    c.rect(425, 558, 320, 50, fill="#FFFFFF", stroke=CRIMSON, sw=1.4, rx=6)
    c.multiline(585, 583, ["Official Human Approval Console", "Mandatory edit / approve / reject audit"], size=10.5, weight="600", fill=CRIMSON)
    c.rect(785, 558, 350, 50, fill="#FFFFFF", stroke=SLATE, sw=1.4, rx=6)
    c.multiline(960, 583, ["Alert Dispatch Channels", "Email, In-App, SMS (TRAI DLT), CAP XML"], size=10.5, weight="600")

    # Connectors
    c.line(275, 153, 325, 153, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(565, 153, 615, 153, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(737, 194, 737, 260, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(350, 194, 350, 260, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(250, 344, 250, 410, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(650, 344, 585, 410, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(385, 452, 425, 452, stroke=AMBER, sw=1.6, marker_end="arrow-amber")
    c.line(745, 452, 785, 452, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(290, 494, 290, 558, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(585, 494, 585, 558, stroke=CRIMSON, sw=1.6, marker_end="arrow-red")
    c.line(960, 494, 960, 558, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(745, 583, 785, 583, stroke=SLATE, sw=1.6, marker_end="arrow")

    save_svg_and_png("fig7_system_architecture", c)


# --------------------------------------------------------------------------- Fig 8: Crow's-Foot E-R Diagram (16 tables, 17 relationships)
def crows_foot_line(c: SVGCanvas, p1: tuple[float, float], p2: tuple[float, float], label: str = "1 : N"):
    x1, y1 = p1
    x2, y2 = p2
    c.line(x1, y1, x2, y2, stroke=SLATE, sw=1.4)
    # Unit vector from p1 -> p2
    dx, dy = x2 - x1, y2 - y1
    dist = max(1e-6, math.hypot(dx, dy))
    ux, uy = dx / dist, dy / dist
    px, py = -uy, ux
    # "1" bar near p1
    bx, by = x1 + ux * 10, y1 + uy * 10
    c.line(bx - px * 5, by - py * 5, bx + px * 5, by + py * 5, stroke=NAVY, sw=1.6)
    # Crow's-foot ("many") near p2
    fx, fy = x2 - ux * 12, y2 - uy * 12
    c.line(fx, fy, x2 + px * 6, y2 + py * 6, stroke=CRIMSON, sw=1.5)
    c.line(fx, fy, x2 - px * 6, y2 - py * 6, stroke=CRIMSON, sw=1.5)
    c.line(fx - px * 4, fy - py * 4, fx + px * 4, fy + py * 4, stroke=CRIMSON, sw=1.2)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    if label:
        c.rect(mx - 15, my - 8, 30, 14, fill="#FFFFFF", stroke="none", rx=2, opacity=0.85)
        c.text(mx, my + 3, label, size=8.5, weight="700", fill=NAVY, anchor="middle")


def make_fig8_er():
    c = SVGCanvas(1320, 880)
    c.title(
        "Fig. 8: Entity-Relationship Diagram (PostgreSQL / PostGIS 3NF Schema)",
        "15 Core Entities + INGESTION_LOG and 17 Foreign-Key Relationships in Crow's-Foot Notation",
    )

    entities = {
        "BASIN": (40, 90, 210, 95, ["PK basin_id", "name, state", "geom (MultiPolygon 4326)"], NAVY),
        "SUB_CATCHMENT": (40, 240, 210, 125, ["PK catchment_id", "FK basin_id", "area_km2, elev, slope", "twi, land_use, geom"], NAVY),
        "STATION": (40, 440, 210, 105, ["PK station_id", "FK catchment_id", "type (rain|river)", "elev, geom (Point)"], TEAL),
        "OBSERVATION": (40, 620, 210, 100, ["PK obs_id", "FK station_id", "obs_time, variable", "value, qc_flag"], TEAL),

        "DATA_SOURCE": (335, 90, 210, 95, ["PK source_id", "provider, variable", "resolution, latency"], SLATE),
        "INGESTION_LOG": (335, 240, 210, 105, ["PK log_id", "FK source_id", "run_start, run_end", "records, status, msg"], SLATE),
        "CATCHMENT_INPUT": (335, 420, 215, 125, ["PK input_id", "FK catchment_id, log_id", "valid_time, raw_rain", "corr_rain, api, sm, swe", "completeness (0–1)"], TEAL),
        "FLOOD_EVENT": (335, 620, 215, 115, ["PK event_id", "FK catchment_id", "FK verified_by (USER)", "start_time, severity", "source, verified (bool)"], CRIMSON),

        "MODEL_VERSION": (650, 90, 225, 115, ["PK model_id", "name, version, trained_at", "test_csi, file_path", "status (cand|active|ret)"], BLUE),
        "FORECAST_RUN": (650, 260, 225, 105, ["PK run_id", "FK model_id", "FK triggered_by (USER)", "issue_time, status"], BLUE),
        "FORECAST": (650, 430, 225, 125, ["PK forecast_id", "FK run_id, catchment_id", "lead_days (1|2), prob", "lower_b, upper_b", "method (model|rule), level"], BLUE),
        "THRESHOLD_CONFIG": (650, 625, 225, 105, ["PK threshold_id", "FK catchment_id, set_by", "level (watch|warn)", "min_prob, updated_at"], AMBER),

        "APP_USER": (990, 90, 240, 115, ["PK user_id", "role (official|admin|analyst)", "district, unique email", "password_hash"], NAVY),
        "ALERT": (990, 310, 240, 130, ["PK alert_id", "FK forecast_id, catchment_id", "FK approved_by (USER)", "level, msg_en, msg_hi", "status (draft|issued|rej)"], CRIMSON),
        "RECIPIENT": (990, 520, 240, 105, ["PK recipient_id", "FK catchment_id", "designation, phone, email", "language (default HI)"], AMBER),
        "NOTIFICATION": (990, 695, 240, 110, ["PK notif_id", "FK alert_id, recipient_id", "channel (SMS|app|email)", "sent_at, delivery_status"], AMBER),
    }

    # Draw 17 foreign-key relationships cleanly (R1..R17)
    rels = [
        ((145, 185), (145, 240), "R1"),                               # BASIN -> SUB_CATCHMENT
        ((145, 365), (145, 440), "R2"),                               # SUB_CATCHMENT -> STATION
        ((145, 545), (145, 620), "R3"),                               # STATION -> OBSERVATION
        ((250, 322), (335, 455), "R4"),                               # SUB_CATCHMENT -> CATCHMENT_INPUT
        ((250, 348), (335, 645), "R5"),                               # SUB_CATCHMENT -> FLOOD_EVENT
        ((250, 295), (650, 470), "R6"),                               # SUB_CATCHMENT -> FORECAST
        ((250, 336), (650, 650), "R7"),                               # SUB_CATCHMENT -> THRESHOLD_CONFIG
        ((440, 185), (440, 240), "R8"),                               # DATA_SOURCE -> INGESTION_LOG
        ((440, 345), (440, 420), "R9"),                               # INGESTION_LOG -> CATCHMENT_INPUT
        ((762, 205), (762, 260), "R10"),                              # MODEL_VERSION -> FORECAST_RUN
        ((762, 365), (762, 430), "R11"),                              # FORECAST_RUN -> FORECAST
        ((875, 475), (990, 395), "R12"),                              # FORECAST -> ALERT
    ]
    for p1, p2, lbl in rels:
        crows_foot_line(c, p1, p2, lbl)

    # R13: SUB_CATCHMENT -> ALERT (routed cleanly via horizontal corridor y=385)
    crows_foot_line(c, (250, 310), (990, 340), "R13")
    # R14: APP_USER -> ALERT (approved_by)
    crows_foot_line(c, (1110, 205), (1110, 310), "R14")
    # R15: ALERT -> NOTIFICATION (routed in right gutter)
    c.polyline([(1230, 375), (1270, 375), (1270, 745), (1230, 745)], stroke=SLATE, sw=1.4, marker_end="arrow")
    c.text(1276, 560, "R15", size=8.5, weight="700", fill=NAVY)
    # R16: RECIPIENT -> NOTIFICATION
    crows_foot_line(c, (1110, 625), (1110, 695), "R16")
    # R17: APP_USER -> FORECAST_RUN & FLOOD_EVENT / THRESHOLD audit corridor
    crows_foot_line(c, (990, 145), (875, 295), "R17")

    # Draw entity boxes on top
    for name, (x, y, w, h, lines, hd) in entities.items():
        c.box(x, y, w, h, name, lines, fill="#FFFFFF", header_fill=hd)

    c.text(660, 845, "Spatial GiST indexes on BASIN, SUB_CATCHMENT, STATION (SRID 4326); composite B-tree indexes on (station_id, obs_time), (catchment_id, valid_time), (run_id, catchment_id)", size=10, fill=MUTED, anchor="middle")
    save_svg_and_png("fig8_er_diagram", c)


# --------------------------------------------------------------------------- Fig 9: DFD Levels 0, 1, 2
def make_fig9_dfd():
    c = SVGCanvas(1280, 860)
    c.title(
        "Fig. 9: Data Flow Diagrams — Level 0 (Context), Level 1 (System Processes), and Level 2 (Forecast + Fallback)",
        "Structured Yourdon/DeMarco Data Flow Decomposition Across External Feeds, Seven Stores, and QC Fallback",
    )

    # Panel A: Level 0 Context
    c.rect(25, 75, 1230, 165, fill="#FAFCFF", stroke=NAVY, sw=1.4, rx=8)
    c.text(42, 97, "DFD Level 0 — Context Diagram", size=12, weight="700", fill=NAVY)
    c.rect(50, 122, 195, 70, fill="#FFFFFF", stroke=SLATE, sw=1.5, rx=4)
    c.multiline(147, 157, ["External Providers", "NASA IMERG / SMAP", "ECMWF IFS, IMD"], size=10, weight="700")
    c.circle(620, 157, 68, fill=BG_BLUE, stroke=BLUE, sw=2)
    c.multiline(620, 157, ["0", "DHARA System", "(Twice-Daily)"], size=11, weight="700", fill=NAVY)
    c.rect(995, 108, 225, 45, fill="#FFFFFF", stroke=SLATE, sw=1.5, rx=4)
    c.text(1107, 134, "District Official & Admin", size=10.5, weight="700", anchor="middle")
    c.rect(995, 175, 225, 45, fill="#FFFFFF", stroke=SLATE, sw=1.5, rx=4)
    c.text(1107, 201, "Alert Recipients", size=10.5, weight="700", anchor="middle")
    c.line(245, 157, 550, 157, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.text(398, 148, "Rain, IFS Forecasts, Soil Moisture, Events", size=9.5, anchor="middle")
    c.line(688, 135, 995, 130, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.text(842, 123, "Risk Map, Draft Alerts, Audit Logs", size=9.5, anchor="middle")
    c.line(995, 145, 688, 152, stroke=BLUE, sw=1.3, dash="4,3", marker_end="arrow-blue")
    c.text(842, 164, "Alert Approval, Thresholds, Field Reports", size=9, fill=BLUE, anchor="middle")
    c.line(685, 180, 995, 197, stroke=CRIMSON, sw=1.6, marker_end="arrow-red")
    c.text(842, 205, "Approved Bilingual Warnings (CAP / Email)", size=9.5, fill=CRIMSON, anchor="middle")

    # Panel B: Level 1 (7 processes + 7 stores)
    c.rect(25, 258, 1230, 325, fill="#FFFFFF", stroke=TEAL, sw=1.4, rx=8)
    c.text(42, 280, "DFD Level 1 — Seven Core Processes (P1–P7) and Seven Data Stores (D1–D7)", size=12, weight="700", fill=TEAL)
    procs = [
        ("1.0", "Ingest &", "Validate", 130, 355),
        ("2.0", "Correct &", "Features", 320, 355),
        ("3.0", "Generate", "Forecast", 510, 355),
        ("4.0", "Map Risk", "& Alerts", 700, 355),
        ("5.0", "Dashboard", "& Send", 890, 355),
        ("6.0", "Train &", "Register", 320, 505),
        ("7.0", "Administer", "Config", 890, 505),
    ]
    for num, l1, l2, px, py in procs:
        c.circle(px, py, 44, fill=BG_BLUE if num in ("3.0", "6.0") else BG_TEAL, stroke=NAVY, sw=1.5)
        c.multiline(px, py, [num, l1, l2], size=10, weight="700", line_h=13)
    for i in range(4):
        c.line(procs[i][3] + 44, 355, procs[i + 1][3] - 44, 355, stroke=SLATE, sw=1.6, marker_end="arrow")
    # Data stores
    stores = [
        ("D1 | Raw Feeds & Log", 60, 435),
        ("D2 | Catchment Inputs", 250, 420),
        ("D3 | Model Registry", 440, 490),
        ("D4 | Forecast Store", 630, 420),
        ("D5 | Flood Events", 440, 420),
        ("D6 | Thresholds & Users", 820, 420),
        ("D7 | Alerts & Delivery Log", 1045, 350),
    ]
    for txt, sx, sy in stores:
        c.rect(sx, sy, 155, 26, fill="#FFFBEB", stroke=AMBER, sw=1.2, rx=2)
        c.text(sx + 8, sy + 17, txt, size=9.2, weight="600", fill=SLATE)
    c.line(130, 399, 130, 435, stroke=SLATE, sw=1.2, marker_end="arrow")
    c.line(320, 399, 320, 420, stroke=SLATE, sw=1.2, marker_end="arrow")
    c.line(364, 505, 440, 503, stroke=SLATE, sw=1.2, marker_end="arrow")
    c.line(510, 490, 510, 399, stroke=BLUE, sw=1.2, marker_end="arrow-blue")
    c.line(700, 399, 700, 420, stroke=SLATE, sw=1.2, marker_end="arrow")
    c.line(890, 461, 890, 446, stroke=SLATE, sw=1.2, marker_end="arrow")
    c.line(934, 355, 1045, 363, stroke=CRIMSON, sw=1.3, marker_end="arrow-red")

    # Panel C: Level 2 Forecast Generation with B1 fallback
    c.rect(25, 602, 1230, 225, fill=BG_SOFT, stroke=BLUE, sw=1.4, rx=8)
    c.text(42, 624, "DFD Level 2 — Process 3.0 Decomposition: Forecast Generation with Automatic B1 Fallback", size=12, weight="700", fill=BLUE)
    l2_nodes = [
        (55, 665, 180, 95, "3.1 Load Active Model", ["Fetch active model_id", "from D3 + 365-d window", "from D2 CATCHMENT_INPUT"], BG_BLUE, NAVY),
        (295, 665, 195, 95, "3.2 QC Completeness", ["Check SMAP mask,", "IFS latency & NaN count.", "Pass if completeness = 1.0"], BG_RED, CRIMSON),
        (555, 645, 220, 75, "3.3 Full DHARA Inference", ["Stage 1 LSTM -> Stage 2 ECDF", "-> Stage 3 p ± 95% CI", "Tag method = 'model'"], BG_TEAL, TEAL),
        (555, 738, 220, 72, "3.4 Rule B1 Fallback", ["Evaluate IMD 24h thresholds", "(64.5 / 115.6 / 204.5 mm)", "Tag method = 'rule' + banner"], BG_AMBER, AMBER),
        (845, 665, 185, 95, "3.5 Assign Alert Level", ["Compare p vs cost-loss", "Watch & Warning cutoffs", "from D6 THRESHOLD_CONFIG"], "#FFFFFF", NAVY),
        (1080, 665, 155, 95, "Write to D4 FORECAST", ["Store prob, bounds,", "lead D+1/D+2,", "method & run_id"], "#FFFBEB", SLATE),
    ]
    for x, y, w, h, t, lns, bg, hd in l2_nodes:
        c.box(x, y, w, h, t, lns, fill=bg, header_fill=hd)
    c.line(235, 712, 295, 712, stroke=SLATE, sw=1.6, marker_end="arrow")
    c.line(490, 695, 555, 682, stroke=TEAL, sw=1.8, marker_end="arrow-teal")
    c.text(522, 678, "Pass", size=9.5, weight="700", fill=TEAL, anchor="middle")
    c.line(490, 730, 555, 770, stroke=CRIMSON, sw=1.8, dash="5,3", marker_end="arrow-red")
    c.text(520, 764, "Fail QC", size=9.5, weight="700", fill=CRIMSON, anchor="middle")
    c.line(775, 682, 845, 702, stroke=TEAL, sw=1.6, marker_end="arrow-teal")
    c.line(775, 774, 845, 725, stroke=AMBER, sw=1.6, marker_end="arrow-amber")
    c.line(1030, 712, 1080, 712, stroke=SLATE, sw=1.6, marker_end="arrow")

    save_svg_and_png("fig9_dfd_levels", c)


# --------------------------------------------------------------------------- Fig 10: 16-Week Gantt Chart
def make_fig10_gantt():
    c = SVGCanvas(1220, 610)
    c.title(
        "Fig. 10: Sixteen-Week DHARA Project Schedule and Milestones (146 / 160 Person-Days)",
        "Capstone Project-I (Design Freeze M2 on 19 Nov 2026) Through Implementation, Trial, and SIH Release",
    )

    tasks = [
        ("T1", "Requirements, 35-paper review, PAC", 1, 2, "8 PD", NAVY),
        ("T2", "Data audit, HiFlo-DAT, HydroBASINS", 1, 3, "16 PD", NAVY),
        ("T3", "UML / E-R / DFD / PostGIS design", 2, 4, "10 PD", NAVY),
        ("T4", "PostGIS DB & automated ingestion/QC", 4, 6, "16 PD", TEAL),
        ("T5", "IMERG-IPED EQM & feature pipeline", 5, 7, "14 PD", TEAL),
        ("T6", "Baselines B0–B3 on 2015–2018 val", 7, 8, "8 PD", TEAL),
        ("T7", "Stage 1 LSTM (CMAL) & Stage 2/3 cal", 8, 10, "16 PD", BLUE),
        ("T8", "Ablations A0–A6, test & stop rule", 10, 12, "12 PD", BLUE),
        ("T9", "FastAPI, Leaflet & bilingual workflow", 9, 14, "24 PD", AMBER),
        ("T10", "Integration, leakage tests, 2-wk trial", 13, 15, "12 PD", CRIMSON),
        ("T11", "Final paper, code release, SIH demo", 15, 16, "10 PD", CRIMSON),
    ]
    gx, gy, gw, gh = 340, 100, 760, 395
    c.rect(gx, gy, gw, gh, fill="#FFFFFF", stroke=BORDER, sw=1.2, rx=4)
    col_w = gw / 16.0
    for wk in range(1, 17):
        x = gx + (wk - 1) * col_w
        c.line(x, gy, x, gy + gh, stroke="#F1F5F9" if wk % 2 else "#E2E8F0", sw=1)
        c.text(x + col_w / 2, gy - 8, f"W{wk}", size=10.5, weight="700", fill=SLATE, anchor="middle")

    row_h = gh / len(tasks)
    for i, (tid, desc, w0, w1, pd_txt, col) in enumerate(tasks):
        ry = gy + i * row_h
        if i % 2 == 1:
            c.rect(25, ry, gx + gw - 25, row_h, fill="#F8FAFC", stroke="none", rx=0, opacity=0.7)
        c.text(35, ry + row_h * 0.65, f"{tid}: {desc}", size=10.5, weight="600", fill=SLATE)
        bx = gx + (w0 - 1) * col_w + 2
        bw = (w1 - w0 + 1) * col_w - 4
        c.rect(bx, ry + 7, bw, row_h - 14, fill=col, stroke="none", rx=4)
        c.text(gx + gw + 14, ry + row_h * 0.65, pd_txt, size=10, weight="700", fill=col)

    # Milestones bar at bottom
    my = 522
    c.text(35, my + 12, "Go / No-Go Milestone Gates:", size=11, weight="700", fill=NAVY)
    milestones = [
        (3, "M1 (W3)", "Data & labels", NAVY, 0),
        (4, "M2 (W4)", "PAC Freeze (19 Nov)", CRIMSON, 26),
        (8, "M3 (W8)", "B0–B3 & Stage 1", TEAL, 0),
        (12, "M4 (W12)", "Ablations & Stop Rule", BLUE, 0),
        (16, "M5 (W16)", "Live Prototype & SIH", AMBER, 0),
    ]
    for wk, m_id, m_lbl, col, y_off in milestones:
        mx_pos = gx + (wk - 0.5) * col_w
        c.line(mx_pos, gy, mx_pos, my - 6, stroke=col, sw=1.1, dash="4,4")
        c.polygon([(mx_pos, my - 6), (mx_pos + 8, my + 4), (mx_pos, my + 14), (mx_pos - 8, my + 4)], fill=col, stroke="#FFFFFF", sw=1)
        c.text(mx_pos, my + 30 + y_off, m_id, size=9.5, weight="700", fill=col, anchor="middle")
        c.text(mx_pos, my + 43 + y_off, m_lbl, size=8.8, fill=MUTED, anchor="middle")

    c.text(1190, gy + gh + 20, "Total: 146 / 160 PD (~10% buffer)", size=10, weight="700", fill=NAVY, anchor="end")
    save_svg_and_png("fig10_gantt_chart", c)


if __name__ == "__main__":
    make_fig1_and_fig2()
    make_fig3_pipeline()
    make_fig4_data_fusion()
    make_fig6_use_case()
    make_fig7_architecture()
    make_fig8_er()
    make_fig9_dfd()
    make_fig10_gantt()
    print("Generated 9 paper figures in", OUT)
