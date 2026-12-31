"""Generate matching editable Excalidraw (.excalidraw) and README-ready SVG diagrams
explaining FinSight's problem, data/tools structure, workflow, and business outcome.
"""

from __future__ import annotations

import json
import os
import random
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
os.makedirs(DOCS, exist_ok=True)

RNG = random.Random(42)

# Dark neon-money theme matching FinSight
BG = "#060a08"
CARD = "#0e1712"
INK = "#ecfdf5"
MUTED = "#9cb8aa"
GREEN = "#00e676"
GOLD = "#fbbf24"
CORAL = "#ff4d6d"
BORDER = "#274234"


def seed():
    return RNG.randint(100000, 999999999)


def base_el(el_id, el_type, x, y, w, h, stroke, bg="transparent", roughness=1, roundness=None, stroke_width=2, fill_style="solid"):
    d = {
        "id": el_id,
        "type": el_type,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "angle": 0,
        "strokeColor": stroke,
        "backgroundColor": bg,
        "fillStyle": fill_style,
        "strokeWidth": stroke_width,
        "strokeStyle": "solid",
        "roughness": roughness,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": roundness,
        "seed": seed(),
        "version": 1,
        "versionNonce": seed(),
        "isDeleted": False,
        "boundElements": [],
        "updated": 1,
        "link": None,
        "locked": False,
    }
    return d


def rect_box(el_id, x, y, w, h, stroke, bg, title, sub="", title_color=INK, sub_color=MUTED, title_size=16, sub_size=12):
    r = base_el(el_id, "rectangle", x, y, w, h, stroke, bg, roughness=1, roundness={"type": 3})
    elems = [r]
    if sub:
        t1 = base_el(f"{el_id}_t1", "text", x + 12, y + h * 0.24, w - 24, title_size * 1.4, title_color, stroke_width=1)
        t1.update({
            "text": title,
            "fontSize": title_size,
            "fontFamily": 1,
            "textAlign": "center",
            "verticalAlign": "middle",
            "containerId": None,
            "originalText": title,
            "lineHeight": 1.25,
        })
        t2 = base_el(f"{el_id}_t2", "text", x + 12, y + h * 0.56, w - 24, sub_size * 1.5, sub_color, stroke_width=1)
        t2.update({
            "text": sub,
            "fontSize": sub_size,
            "fontFamily": 1,
            "textAlign": "center",
            "verticalAlign": "middle",
            "containerId": None,
            "originalText": sub,
            "lineHeight": 1.25,
        })
        elems.extend([t1, t2])
    else:
        t1 = base_el(f"{el_id}_t1", "text", x + 12, y + (h - title_size * 1.3) / 2, w - 24, title_size * 1.3, title_color, stroke_width=1)
        t1.update({
            "text": title,
            "fontSize": title_size,
            "fontFamily": 1,
            "textAlign": "center",
            "verticalAlign": "middle",
            "containerId": None,
            "originalText": title,
            "lineHeight": 1.25,
        })
        elems.append(t1)
    return elems


def arrow_el(el_id, x1, y1, x2, y2, stroke=GREEN, stroke_width=2):
    a = base_el(el_id, "arrow", x1, y1, x2 - x1, y2 - y1, stroke, roughness=1, roundness={"type": 2}, stroke_width=stroke_width)
    a.update({
        "points": [[0, 0], [x2 - x1, y2 - y1]],
        "lastCommittedPoint": None,
        "startBinding": None,
        "endBinding": None,
        "startArrowhead": None,
        "endArrowhead": "arrow",
    })
    return a


def text_el(el_id, x, y, w, text, size=14, color=MUTED, align="left"):
    t = base_el(el_id, "text", x, y, w, size * 1.4, color, stroke_width=1)
    t.update({
        "text": text,
        "fontSize": size,
        "fontFamily": 1,
        "textAlign": align,
        "verticalAlign": "top",
        "containerId": None,
        "originalText": text,
        "lineHeight": 1.25,
    })
    return t


def build_all():
    elements = []
    # Title
    elements.append(text_el("hdr", 40, 26, 980, "FinSight — Project Overview & How It Works", 26, INK, "center"))
    elements.append(text_el("sub", 40, 62, 980, "Simple flow from tax-filing problem  →  data & tools  →  live dashboard  →  data-backed fix", 14, MUTED, "center"))

    # Section labels
    elements.append(text_el("lbl1", 40, 108, 220, "1. WHY IT EXISTS", 12, CORAL))
    elements.append(text_el("lbl2", 40, 232, 260, "2. WHAT IS INSIDE THE PROJECT", 12, GREEN))
    elements.append(text_el("lbl3", 40, 386, 260, "3. HOW TO USE IT (4 STEPS)", 12, GOLD))
    elements.append(text_el("lbl4", 40, 520, 260, "4. BUSINESS OUTCOME", 12, GREEN))

    # Row 1: Problem
    r1_boxes = [
        ("p1", 40, 130, 290, 74, BORDER, CARD, "Taxpayers Visit & Start", "10,000 simulated ITR filers", INK, MUTED),
        ("p2", 385, 130, 290, 74, CORAL, "#1f0d13", "48.1% Drop at Upload!", "2,600 of 5,400 leave early", CORAL, "#ffc2ce"),
        ("p3", 730, 130, 290, 74, GOLD, "#1d1607", "Only 18% Finish Filing", "1,800 complete (₹16.26L rev)", GOLD, "#fde68a"),
    ]
    for args in r1_boxes:
        elements.extend(rect_box(*args))
    elements.append(arrow_el("a_p12", 334, 167, 381, 167, CORAL))
    elements.append(arrow_el("a_p23", 679, 167, 726, 167, GOLD))

    # Row 2: Structure (Data -> 3 Outputs)
    elements.extend(rect_box("d0", 40, 262, 215, 92, GREEN, "#091e13", "10k-Row Dataset", "CSV + dataset.js\n(fixed Python seed)", GREEN, MUTED, 15, 11.5))
    elements.extend(rect_box("d1", 315, 254, 215, 108, BORDER, CARD, "SQL Analytics", "8 PostgreSQL queries\nCTEs · Root cause · Sizing", INK, MUTED, 15, 11.5))
    elements.extend(rect_box("d2", 560, 254, 215, 108, BORDER, CARD, "Excel Workbook", "Native PivotTable +\nPivotChart + Formulas", INK, MUTED, 15, 11.5))
    elements.extend(rect_box("d3", 805, 254, 215, 108, GREEN, "#091e13", "Live Web App", "Vercel + GitHub\nNo login needed", GREEN, MUTED, 15, 11.5))
    elements.append(arrow_el("a_d01", 259, 308, 311, 308, GREEN))
    elements.append(arrow_el("a_d12", 534, 308, 556, 308, BORDER))
    elements.append(arrow_el("a_d23", 779, 308, 801, 308, GREEN))

    # Row 3: 4-step user flow
    r3 = [
        ("u1", 40, 410, 215, 80, GREEN, CARD, "Filter & Slice", "Segment · Device · Month", INK, MUTED),
        ("u2", 295, 410, 215, 80, CORAL, CARD, "Spot Friction", "42.6% unclear docs\n67.7% mobile web", INK, MUTED),
        ("u3", 550, 410, 215, 80, GOLD, CARD, "A/B Test Lab", "Checklist + AIS sync\n+6.8 pp · p < 0.001", INK, MUTED),
        ("u4", 805, 410, 215, 80, GREEN, CARD, "RICE Roadmap", "I1–I5 matrix\n30 / 60 / 90 plan", INK, MUTED),
    ]
    for args in r3:
        elements.extend(rect_box(*args, 15, 11.5))
    elements.append(arrow_el("a_u12", 259, 450, 291, 450, GREEN))
    elements.append(arrow_el("a_u23", 514, 450, 546, 450, GOLD))
    elements.append(arrow_el("a_u34", 769, 450, 801, 450, GREEN))

    # Row 4: Business Outcome banner
    elements.extend(rect_box(
        "out", 40, 544, 980, 68, GREEN, "#081f13",
        "Decision: Ship Personalized Document Checklist  →  4 / 4 Guardrails Pass",
        "Conservative +5 pp lift projects +174 completed filings & +₹1.57L per 10k visitors (₹18.86L / 120k season)",
        GREEN, INK, 16, 12.5
    ))

    # Footer note
    elements.append(text_el(
        "ftr", 40, 628, 980,
        "Live: finsight-two-psi.vercel.app   ·   Repo: github.com/Lava2403/Finsight   ·   Simulated AY 2026–27 data",
        11.5, MUTED, "center"
    ))

    excalidraw = {
        "type": "excalidraw",
        "version": 2,
        "source": "https://github.com/Lava2403/Finsight",
        "elements": elements,
        "appState": {
            "gridSize": None,
            "viewBackgroundColor": BG,
        },
        "files": {},
    }

    ex_path = os.path.join(DOCS, "finsight-overview.excalidraw")
    with open(ex_path, "w", encoding="utf-8") as f:
        json.dump(excalidraw, f, indent=2)

    # Matching crisp README-embeddable SVG (renders natively on GitHub!)
    def svg_box(x, y, w, h, stroke, bg, title, sub_lines, tcolor=INK, scolor=MUTED, tsize=16, ssize=12):
        parts = [
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{bg}" stroke="{stroke}" stroke-width="2"/>'
        ]
        if not sub_lines:
            parts.append(f'<text x="{x+w/2}" y="{y+h/2+5}" text-anchor="middle" font-size="{tsize}" font-weight="700" fill="{tcolor}">{escape(title)}</text>')
        elif len(sub_lines) == 1:
            parts.append(f'<text x="{x+w/2}" y="{y+h*0.42}" text-anchor="middle" font-size="{tsize}" font-weight="700" fill="{tcolor}">{escape(title)}</text>')
            parts.append(f'<text x="{x+w/2}" y="{y+h*0.72}" text-anchor="middle" font-size="{ssize}" fill="{scolor}">{escape(sub_lines[0])}</text>')
        else:
            parts.append(f'<text x="{x+w/2}" y="{y+30}" text-anchor="middle" font-size="{tsize}" font-weight="700" fill="{tcolor}">{escape(title)}</text>')
            for i, ln in enumerate(sub_lines):
                parts.append(f'<text x="{x+w/2}" y="{y+53+i*17}" text-anchor="middle" font-size="{ssize}" fill="{scolor}">{escape(ln)}</text>')
        return "\n  ".join(parts)

    def svg_arrow(x1, y1, x2, y2, color):
        mid = f"arr_{color.strip('#')}"
        return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2.2" marker-end="url(#{mid})"/>'

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 664" width="100%" style="background:{BG}; border-radius:14px; font-family:'Segoe UI', Inter, -apple-system, sans-serif;">
  <defs>
    <marker id="arr_00e676" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto"><path d="M0,0 L0,7 L9,3.5 z" fill="{GREEN}"/></marker>
    <marker id="arr_fbbf24" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto"><path d="M0,0 L0,7 L9,3.5 z" fill="{GOLD}"/></marker>
    <marker id="arr_ff4d6d" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto"><path d="M0,0 L0,7 L9,3.5 z" fill="{CORAL}"/></marker>
    <marker id="arr_274234" markerWidth="10" markerHeight="10" refX="8" refY="3.5" orient="auto"><path d="M0,0 L0,7 L9,3.5 z" fill="{MUTED}"/></marker>
    <radialGradient id="g1" cx="15%" cy="0%" r="55%"><stop offset="0%" stop-color="{GREEN}" stop-opacity="0.14"/><stop offset="100%" stop-color="{BG}" stop-opacity="0"/></radialGradient>
    <radialGradient id="g2" cx="88%" cy="10%" r="50%"><stop offset="0%" stop-color="{GOLD}" stop-opacity="0.09"/><stop offset="100%" stop-color="{BG}" stop-opacity="0"/></radialGradient>
  </defs>

  <rect width="1060" height="664" rx="14" fill="{BG}"/>
  <rect width="1060" height="664" rx="14" fill="url(#g1)"/>
  <rect width="1060" height="664" rx="14" fill="url(#g2)"/>

  <!-- Header -->
  <text x="530" y="46" text-anchor="middle" font-size="25" font-weight="800" fill="{INK}">FinSight — Project Overview &amp; How It Works</text>
  <text x="530" y="72" text-anchor="middle" font-size="13.5" fill="{MUTED}">Simple flow from tax-filing problem  →  data &amp; tools  →  live dashboard  →  data-backed fix</text>

  <!-- Section Labels -->
  <text x="42" y="114" font-size="11.5" font-weight="800" letter-spacing="1.2" fill="{CORAL}">1. WHY IT EXISTS</text>
  <text x="42" y="238" font-size="11.5" font-weight="800" letter-spacing="1.2" fill="{GREEN}">2. WHAT IS INSIDE THE PROJECT</text>
  <text x="42" y="392" font-size="11.5" font-weight="800" letter-spacing="1.2" fill="{GOLD}">3. HOW TO USE IT (4 STEPS)</text>
  <text x="42" y="528" font-size="11.5" font-weight="800" letter-spacing="1.2" fill="{GREEN}">4. BUSINESS OUTCOME</text>

  <!-- Row 1 -->
  {svg_box(40, 128, 290, 74, BORDER, CARD, "Taxpayers Visit & Start", ["10,000 simulated ITR filers"])}
  {svg_box(385, 128, 290, 74, CORAL, "#1f0d13", "48.1% Drop at Upload!", ["2,600 of 5,400 leave early"], CORAL, "#ffc2ce")}
  {svg_box(730, 128, 290, 74, GOLD, "#1d1607", "Only 18% Finish Filing", ["1,800 complete (₹16.26L rev)"], GOLD, "#fde68a")}
  {svg_arrow(332, 165, 381, 165, CORAL)}
  {svg_arrow(677, 165, 726, 165, GOLD)}

  <!-- Row 2 -->
  {svg_box(40, 254, 215, 102, GREEN, "#091e13", "10k-Row Dataset", ["CSV + dataset.js", "Fixed Python seed"], GREEN, MUTED, 15.5, 12)}
  {svg_box(315, 254, 215, 102, BORDER, CARD, "SQL Analytics", ["8 PostgreSQL queries", "CTEs · Root cause · Sizing"], INK, MUTED, 15.5, 12)}
  {svg_box(560, 254, 215, 102, BORDER, CARD, "Excel Workbook", ["Native PivotTable +", "PivotChart + Formulas"], INK, MUTED, 15.5, 12)}
  {svg_box(805, 254, 215, 102, GREEN, "#091e13", "Live Web App", ["Vercel + GitHub", "No login needed"], GREEN, MUTED, 15.5, 12)}
  {svg_arrow(257, 305, 311, 305, GREEN)}
  {svg_arrow(532, 305, 556, 305, "#274234")}
  {svg_arrow(777, 305, 801, 305, GREEN)}

  <!-- Row 3 -->
  {svg_box(40, 408, 215, 86, GREEN, CARD, "Filter & Slice", ["Segment · Device", "Channel · Month"], INK, MUTED, 15.5, 12)}
  {svg_box(295, 408, 215, 86, CORAL, CARD, "Spot Friction", ["42.6% unclear docs", "67.7% mobile web"], INK, MUTED, 15.5, 12)}
  {svg_box(550, 408, 215, 86, GOLD, CARD, "A/B Test Lab", ["Checklist + AIS sync", "+6.8 pp · p < 0.001"], INK, MUTED, 15.5, 12)}
  {svg_box(805, 408, 215, 86, GREEN, CARD, "RICE Roadmap", ["I1–I5 priority matrix", "30 / 60 / 90 plan"], INK, MUTED, 15.5, 12)}
  {svg_arrow(257, 451, 291, 451, GREEN)}
  {svg_arrow(512, 451, 546, 451, GOLD)}
  {svg_arrow(767, 451, 801, 451, GREEN)}

  <!-- Row 4 -->
  {svg_box(40, 542, 980, 72, GREEN, "#081f13", "Decision: Ship Personalized Document Checklist  →  4 / 4 Guardrails Pass", ["Conservative +5 pp lift projects +174 completed filings & +₹1.57L per 10k visitors  (₹18.86L / 120k season)"], GREEN, INK, 16, 12.5)}

  <!-- Footer -->
  <text x="530" y="640" text-anchor="middle" font-size="11.5" fill="{MUTED}">Live: finsight-two-psi.vercel.app   ·   Repo: github.com/Lava2403/Finsight   ·   Editable source: docs/finsight-overview.excalidraw</text>
</svg>
"""

    svg_path = os.path.join(DOCS, "finsight-overview.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(svg)

    print(f"Wrote {ex_path} ({os.path.getsize(ex_path)/1024:.1f} KB)")
    print(f"Wrote {svg_path} ({os.path.getsize(svg_path)/1024:.1f} KB)")


if __name__ == "__main__":
    build_all()
