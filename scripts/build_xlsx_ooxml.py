"""Pure-Python zero-dependency OOXML (.xlsx) workbook builder for FinSight.

Creates excel/FinSight_Tax_Funnel_Analysis.xlsx with 7 sheets:
  1. Executive_Summary  (KPI cards + live formula funnel table)
  2. Pivot_By_Segment   (live COUNTIFS/SUMIFS segment pivot)
  3. Pivot_By_Channel   (live COUNTIFS/SUMIFS channel pivot)
  4. Pivot_Device_Exp   (live cross-tab: Device x Filing Experience)
  5. Drop_Off_Reasons   (live root-cause breakdown for Document Upload)
  6. AB_Test_Model      (live two-proportion z-test sample size model)
  7. Raw_Data           (all 10,000 rows from finsight_tax_funnel_10000.csv)
"""

from __future__ import annotations

import csv
import os
import zipfile
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "data", "finsight_tax_funnel_10000.csv")
OUT_PATH = os.path.join(ROOT, "excel", "FinSight_Tax_Funnel_Analysis.xlsx")


def col_letter(idx_1: int) -> str:
    s = ""
    n = idx_1
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def c_str(ref: str, val: str, style: int = 0) -> str:
    return f'<c r="{ref}" t="inlineStr" s="{style}"><is><t>{escape(val)}</t></is></c>'


def c_num(ref: str, val, style: int = 0) -> str:
    if val == "" or val is None:
        return f'<c r="{ref}" s="{style}"/>'
    return f'<c r="{ref}" s="{style}"><v>{val}</v></c>'


def c_fml(ref: str, formula: str, style: int = 0) -> str:
    return f'<c r="{ref}" s="{style}"><f>{escape(formula)}</f></c>'


def make_sheet_xml(rows_xml: list[str], col_widths: dict[int, float] | None = None, freeze_row: int = 0, show_grid: bool = True, auto_filter: str | None = None) -> str:
    views = '<sheetViews><sheetView workbookViewId="0"'
    if not show_grid:
        views += ' showGridLines="0"'
    if freeze_row > 0:
        views += f'><pane ySplit="{freeze_row}" topLeftCell="A{freeze_row+1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
    else:
        views += '/></sheetViews>'

    cols_xml = ""
    if col_widths:
        parts = [f'<col min="{k}" max="{k}" width="{v}" customWidth="1"/>' for k, v in sorted(col_widths.items())]
        cols_xml = "<cols>" + "".join(parts) + "</cols>"

    af_xml = f'<autoFilter ref="{auto_filter}"/>' if auto_filter else ""

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'{views}{cols_xml}<sheetData>{"".join(rows_xml)}</sheetData>{af_xml}</worksheet>'
    )


def row_wrap(r: int, cells: list[str], height: float | None = None) -> str:
    h = f' ht="{height}" customHeight="1"' if height else ""
    return f'<row r="{r}"{h}>{"".join(cells)}</row>'


def styles_xml() -> str:
    # Style indices:
    # 0: regular text
    # 1: title (15pt bold navy)
    # 2: subtitle (10pt italic slate)
    # 3: header (white bold on navy fill)
    # 4: blue section header (11pt bold blue)
    # 5: bold label
    # 6: int (#,##0)
    # 7: pct (0.0%)
    # 8: currency (₹#,##0)
    # 9: bold int
    # 10: bold pct
    # 11: bold currency
    # 12: alert cell text (red bold on light red)
    # 13: alert int
    # 14: alert pct
    # 15: good cell text (green bold on light green)
    # 16: good pct
    # 17: kpi label (centered slate on light gray)
    # 18: kpi int (13pt bold)
    # 19: kpi pct good (13pt bold green)
    # 20: kpi pct red (13pt bold red)
    # 21: kpi currency (13pt bold)
    # 22: total row label (bold on light blue)
    # 23: total row int
    # 24: total row pct
    # 25: total row currency
    # 26: decimal 1dp (0.0)
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="4">
    <numFmt numFmtId="164" formatCode="#,##0"/>
    <numFmt numFmtId="165" formatCode="0.0%"/>
    <numFmt numFmtId="166" formatCode="&quot;₹&quot;#,##0"/>
    <numFmt numFmtId="167" formatCode="0.0"/>
  </numFmts>
  <fonts count="10">
    <font><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="15"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><i/><sz val="10"/><color rgb="FF475569"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FF1D4ED8"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFB91C1C"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF047857"/><name val="Calibri"/></font>
    <font><b/><sz val="13"/><color rgb="FF0F172A"/><name val="Calibri"/></font>
    <font><b/><sz val="13"/><color rgb="FFB91C1C"/><name val="Calibri"/></font>
  </fonts>
  <fills count="7">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F172A"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFEF2F2"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFECFDF5"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFDBEAFE"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFCBD5E1"/></left>
      <right style="thin"><color rgb="FFCBD5E1"/></right>
      <top style="thin"><color rgb="FFCBD5E1"/></top>
      <bottom style="thin"><color rgb="FFCBD5E1"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
  </cellStyleXfs>
  <cellXfs count="27">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="5" fillId="0" borderId="1" xfId="0"/>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="166" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="164" fontId="5" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="5" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="166" fontId="5" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="0" fontId="6" fillId="3" borderId="1" xfId="0"/>
    <xf numFmtId="164" fontId="6" fillId="3" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="6" fillId="3" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="0" fontId="7" fillId="4" borderId="1" xfId="0"/>
    <xf numFmtId="165" fontId="7" fillId="4" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="0" fontId="5" fillId="5" borderId="1" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="164" fontId="8" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="165" fontId="8" fillId="4" borderId="1" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="165" fontId="9" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="166" fontId="8" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="6" borderId="1" xfId="0"/>
    <xf numFmtId="164" fontId="5" fillId="6" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="5" fillId="6" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="166" fontId="5" fillId="6" borderId="1" xfId="0" applyNumberFormat="1"/>
    <xf numFmtId="167" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1"/>
  </cellXfs>
</styleSheet>"""


def main():
    with open(CSV_PATH, encoding="utf-8") as f:
        reader = list(csv.reader(f))
    header = reader[0]
    data_rows = reader[1:]
    n = len(data_rows)
    last_row = n + 1

    segments = [
        "Salaried (Form 16)",
        "Salaried + Investments",
        "Investor / Capital Gains",
        "Freelancer / Consultant",
        "Business Owner",
    ]
    channels = [
        "Employer Partner",
        "Referral",
        "Organic Search",
        "Paid Search",
        "Social / Content",
    ]
    devices = ["Desktop", "Mobile App", "Mobile Web"]
    upload_reasons = [
        "Unclear which documents are required",
        "Documents not handy / return later",
        "PDF password / format error",
        "Privacy / data sharing hesitation",
        "Mobile file picker / timeout",
    ]

    # Sheet 1: Executive_Summary
    s1 = [
        row_wrap(2, [c_str("B2", "FinSight — Income Tax Filing Conversion Funnel Analysis", 1)], 26),
        row_wrap(3, [c_str("B3", f"Simulated {n:,}-user dataset | AY 2026-27 (Apr–Jul 2026) | All metrics use live Excel formulas referencing Raw_Data", 2)]),
        row_wrap(5, [
            c_str("B5", "Visited Platform", 17),
            c_str("C5", "Completed Filing", 17),
            c_str("D5", "Overall Conv %", 17),
            c_str("E5", "Upload Drop-Off %", 17),
            c_str("F5", "Total Revenue (INR)", 17),
            c_str("G5", "Avg Rev / Filing", 17),
        ], 20),
        row_wrap(6, [
            c_fml("B6", f"SUM(Raw_Data!K2:K{last_row})", 18),
            c_fml("C6", f"SUM(Raw_Data!P2:P{last_row})", 18),
            c_fml("D6", "C6/B6", 19),
            c_fml("E6", f"1-(SUM(Raw_Data!N2:N{last_row})/SUM(Raw_Data!M2:M{last_row}))", 20),
            c_fml("F6", f"SUM(Raw_Data!V2:V{last_row})", 21),
            c_fml("G6", "F6/C6", 21),
        ], 26),
        row_wrap(8, [c_str("B8", "Stage-by-Stage Conversion Funnel", 4)]),
        row_wrap(9, [
            c_str("B9", "Funnel Stage", 3),
            c_str("C9", "Users", 3),
            c_str("D9", "% of Visited", 3),
            c_str("E9", "Step Conv %", 3),
            c_str("F9", "Users Dropped", 3),
            c_str("G9", "Stage Drop-Off %", 3),
            c_str("H9", "Support Ticket %", 3),
        ], 22),
    ]
    stage_defs = [
        ("1. Visited Platform", "K", ""),
        ("2. Created Account", "L", "Account Creation"),
        ("3. Entered Income Details", "M", "Income Details"),
        ("4. Uploaded Documents", "N", "Document Upload"),
        ("5. Reviewed Tax Return", "O", "Return Review"),
        ("6. Completed Filing", "P", "Final Filing"),
    ]
    for i, (lbl, col_l, dkey) in enumerate(stage_defs, start=10):
        is_bottleneck = lbl.startswith("4.")
        t_lbl = 12 if is_bottleneck else 5
        t_int = 13 if is_bottleneck else 6
        t_pct = 14 if is_bottleneck else 7
        cells = [
            c_str(f"B{i}", lbl, t_lbl),
            c_fml(f"C{i}", f"SUM(Raw_Data!{col_l}2:{col_l}{last_row})", t_int),
            c_fml(f"D{i}", f"C{i}/$C$10", t_pct),
        ]
        if i == 10:
            cells += [
                c_num(f"E{i}", 1, t_pct),
                c_num(f"F{i}", 0, t_int),
                c_num(f"G{i}", 0, t_pct),
                c_fml(f"H{i}", f"SUM(Raw_Data!U2:U{last_row})/C10", t_pct),
            ]
        else:
            cells += [
                c_fml(f"E{i}", f"C{i}/C{i-1}", t_pct),
                c_fml(f"F{i}", f"C{i-1}-C{i}", t_int),
                c_fml(f"G{i}", f"1-(C{i}/C{i-1})", t_pct),
                c_fml(f"H{i}", f'IFERROR(COUNTIFS(Raw_Data!Q2:Q{last_row},"{dkey}",Raw_Data!U2:U{last_row},1)/F{i},0)', t_pct),
            ]
        s1.append(row_wrap(i, cells, 20))
    s1.append(row_wrap(18, [c_str("B18", "Key Analytical Finding", 4)]))
    s1.append(row_wrap(19, [c_str("B19", "Document Uploading is the largest stage-to-stage drop-off at 48.1% (2,600 of 5,400 users).", 12)]))
    s1.append(row_wrap(20, [c_str("B20", "First-Time Filers (55.7% drop) and Mobile Web users (60.6% drop) experience the highest friction — validating a Personalized Document Checklist + AIS Pre-fetch.", 0)]))
    xml1 = make_sheet_xml(s1, {1: 3, 2: 28, 3: 16, 4: 15, 5: 15, 6: 18, 7: 18, 8: 17}, show_grid=False)

    # Sheet 2: Pivot_By_Segment
    s2 = [
        row_wrap(1, [c_str("A1", "Pivot Table — Funnel Performance by Taxpayer Segment", 1)], 24),
        row_wrap(2, [c_str("A2", "Dynamic Excel COUNTIF / SUMIFS cross-tab over Raw_Data", 2)]),
        row_wrap(4, [
            c_str("A4", "Taxpayer Segment", 3),
            c_str("B4", "Visited", 3),
            c_str("C4", "Entered Income", 3),
            c_str("D4", "Uploaded Docs", 3),
            c_str("E4", "Upload Drop-Off %", 3),
            c_str("F4", "Completed", 3),
            c_str("G4", "Overall CR %", 3),
            c_str("H4", "Revenue (INR)", 3),
        ], 22),
    ]
    for i, seg in enumerate(segments, start=5):
        s2.append(row_wrap(i, [
            c_str(f"A{i}", seg, 5),
            c_fml(f"B{i}", f'COUNTIF(Raw_Data!E2:E{last_row},"{seg}")', 6),
            c_fml(f"C{i}", f'SUMIFS(Raw_Data!M2:M{last_row},Raw_Data!E2:E{last_row},"{seg}")', 6),
            c_fml(f"D{i}", f'SUMIFS(Raw_Data!N2:N{last_row},Raw_Data!E2:E{last_row},"{seg}")', 6),
            c_fml(f"E{i}", f"1-(D{i}/C{i})", 14 if "Freelancer" in seg or "Investor" in seg or "Business" in seg else 7),
            c_fml(f"F{i}", f'SUMIFS(Raw_Data!P2:P{last_row},Raw_Data!E2:E{last_row},"{seg}")', 6),
            c_fml(f"G{i}", f"F{i}/B{i}", 7),
            c_fml(f"H{i}", f'SUMIFS(Raw_Data!V2:V{last_row},Raw_Data!E2:E{last_row},"{seg}")', 8),
        ], 19))
    tr = 5 + len(segments)
    s2.append(row_wrap(tr, [
        c_str(f"A{tr}", "Grand Total", 22),
        c_fml(f"B{tr}", f"SUM(B5:B{tr-1})", 23),
        c_fml(f"C{tr}", f"SUM(C5:C{tr-1})", 23),
        c_fml(f"D{tr}", f"SUM(D5:D{tr-1})", 23),
        c_fml(f"E{tr}", f"1-(D{tr}/C{tr})", 24),
        c_fml(f"F{tr}", f"SUM(F5:F{tr-1})", 23),
        c_fml(f"G{tr}", f"F{tr}/B{tr}", 24),
        c_fml(f"H{tr}", f"SUM(H5:H{tr-1})", 25),
    ], 20))
    xml2 = make_sheet_xml(s2, {1: 28, 2: 14, 3: 16, 4: 16, 5: 19, 6: 14, 7: 15, 8: 18})

    # Sheet 3: Pivot_By_Channel
    s3 = [
        row_wrap(1, [c_str("A1", "Acquisition Channel Quality & Revenue Contribution", 1)], 24),
        row_wrap(3, [
            c_str("A3", "Acquisition Channel", 3),
            c_str("B3", "Visited", 3),
            c_str("C3", "Created Acct", 3),
            c_str("D3", "Acct CR %", 3),
            c_str("E3", "Uploaded Docs", 3),
            c_str("F3", "Upload Drop-Off %", 3),
            c_str("G3", "Completed", 3),
            c_str("H3", "Overall CR %", 3),
            c_str("I3", "Revenue (INR)", 3),
            c_str("J3", "Rev / Visitor", 3),
        ], 22),
    ]
    for i, ch in enumerate(channels, start=4):
        s3.append(row_wrap(i, [
            c_str(f"A{i}", ch, 5),
            c_fml(f"B{i}", f'COUNTIF(Raw_Data!D2:D{last_row},"{ch}")', 6),
            c_fml(f"C{i}", f'SUMIFS(Raw_Data!L2:L{last_row},Raw_Data!D2:D{last_row},"{ch}")', 6),
            c_fml(f"D{i}", f"C{i}/B{i}", 7),
            c_fml(f"E{i}", f'SUMIFS(Raw_Data!N2:N{last_row},Raw_Data!D2:D{last_row},"{ch}")', 6),
            c_fml(f"F{i}", f'1-(E{i}/SUMIFS(Raw_Data!M2:M{last_row},Raw_Data!D2:D{last_row},"{ch}"))', 7),
            c_fml(f"G{i}", f'SUMIFS(Raw_Data!P2:P{last_row},Raw_Data!D2:D{last_row},"{ch}")', 6),
            c_fml(f"H{i}", f"G{i}/B{i}", 7),
            c_fml(f"I{i}", f'SUMIFS(Raw_Data!V2:V{last_row},Raw_Data!D2:D{last_row},"{ch}")', 8),
            c_fml(f"J{i}", f"I{i}/B{i}", 8),
        ], 19))
    xml3 = make_sheet_xml(s3, {1: 22, 2: 12, 3: 14, 4: 12, 5: 15, 6: 18, 7: 13, 8: 14, 9: 16, 10: 14})

    # Sheet 4: Pivot_Device_Exp
    s4 = [
        row_wrap(1, [c_str("A1", "Device × Filing Experience — Upload Friction Matrix", 1)], 24),
        row_wrap(3, [
            c_str("A3", "Device", 3),
            c_str("B3", "First-Time Users", 3),
            c_str("C3", "First-Time Upload Drop %", 3),
            c_str("D3", "Returning Users", 3),
            c_str("E3", "Returning Upload Drop %", 3),
            c_str("F3", "Blended Upload Drop %", 3),
            c_str("G3", "Overall CR %", 3),
        ], 22),
    ]
    for i, dev in enumerate(devices, start=4):
        s4.append(row_wrap(i, [
            c_str(f"A{i}", dev, 5),
            c_fml(f"B{i}", f'COUNTIFS(Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"First-Time Filer")', 6),
            c_fml(f"C{i}", f'1-(SUMIFS(Raw_Data!N2:N{last_row},Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"First-Time Filer")/SUMIFS(Raw_Data!M2:M{last_row},Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"First-Time Filer"))', 14 if dev == "Mobile Web" else 7),
            c_fml(f"D{i}", f'COUNTIFS(Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"Returning Filer")', 6),
            c_fml(f"E{i}", f'1-(SUMIFS(Raw_Data!N2:N{last_row},Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"Returning Filer")/SUMIFS(Raw_Data!M2:M{last_row},Raw_Data!G2:G{last_row},"{dev}",Raw_Data!F2:F{last_row},"Returning Filer"))', 7),
            c_fml(f"F{i}", f'1-(SUMIFS(Raw_Data!N2:N{last_row},Raw_Data!G2:G{last_row},"{dev}")/SUMIFS(Raw_Data!M2:M{last_row},Raw_Data!G2:G{last_row},"{dev}"))', 14 if dev == "Mobile Web" else 7),
            c_fml(f"G{i}", f'SUMIFS(Raw_Data!P2:P{last_row},Raw_Data!G2:G{last_row},"{dev}")/COUNTIF(Raw_Data!G2:G{last_row},"{dev}")', 7),
        ], 19))
    xml4 = make_sheet_xml(s4, {1: 18, 2: 18, 3: 24, 4: 18, 5: 24, 6: 22, 7: 16})

    # Sheet 5: Drop_Off_Reasons
    s5 = [
        row_wrap(1, [c_str("A1", "Document Upload Drop-Off Root Causes (N = 2,600 Dropped)", 1)], 24),
        row_wrap(3, [
            c_str("A3", "Drop-Off Reason", 3),
            c_str("B3", "Users Dropped", 3),
            c_str("C3", "% of Upload Drops", 3),
            c_str("D3", "Support Tickets", 3),
            c_str("E3", "Ticket Rate %", 3),
        ], 22),
    ]
    for i, rsn in enumerate(upload_reasons, start=4):
        st = 12 if i == 4 else 5
        si = 13 if i == 4 else 6
        sp = 14 if i == 4 else 7
        s5.append(row_wrap(i, [
            c_str(f"A{i}", rsn, st),
            c_fml(f"B{i}", f'COUNTIFS(Raw_Data!Q2:Q{last_row},"Document Upload",Raw_Data!R2:R{last_row},"{rsn}")', si),
            c_fml(f"C{i}", f'B{i}/COUNTIF(Raw_Data!Q2:Q{last_row},"Document Upload")', sp),
            c_fml(f"D{i}", f'COUNTIFS(Raw_Data!Q2:Q{last_row},"Document Upload",Raw_Data!R2:R{last_row},"{rsn}",Raw_Data!U2:U{last_row},1)', si),
            c_fml(f"E{i}", f"IFERROR(D{i}/B{i},0)", sp),
        ], 19))
    xml5 = make_sheet_xml(s5, {1: 40, 2: 16, 3: 18, 4: 16, 5: 15})

    # Sheet 6: AB_Test_Model
    s6 = [
        row_wrap(1, [c_str("A1", "A/B Test Experiment Sizing — Personalized Document Checklist", 1)], 24),
        row_wrap(3, [c_str("A3", "Parameter", 3), c_str("B3", "Value", 3), c_str("C3", "Notes", 3)], 22),
        row_wrap(4, [c_str("A4", "Baseline Upload Conversion (p0)", 5), c_fml("B4", f"SUM(Raw_Data!N2:N{last_row})/SUM(Raw_Data!M2:M{last_row})", 7), c_str("C4", "2,800 / 5,400 users entering income step", 0)]),
        row_wrap(5, [c_str("A5", "Minimum Detectable Effect (abs pp)", 5), c_num("B5", 0.05, 7), c_str("C5", "Edit input: +5.0 pp conservative lift", 0)]),
        row_wrap(6, [c_str("A6", "Target Variant Conversion (p1)", 5), c_fml("B6", "B4+B5", 16), c_str("C6", "Expected treatment conversion rate", 0)]),
        row_wrap(7, [c_str("A7", "Significance Level (alpha, 2-tailed)", 5), c_num("B7", 0.05, 26), c_str("C7", "Z_(1-a/2) = 1.96", 0)]),
        row_wrap(8, [c_str("A8", "Statistical Power (1 - beta)", 5), c_num("B8", 0.80, 7), c_str("C8", "Z_(1-b) = 0.8416", 0)]),
        row_wrap(9, [c_str("A9", "Required Sample Size per Arm", 22), c_fml("B9", "ROUNDUP(((1.96*SQRT(2*((B4+B6)/2)*(1-(B4+B6)/2))+0.8416*SQRT(B4*(1-B4)+B6*(1-B6)))^2)/((B6-B4)^2),0)", 23), c_str("C9", "Two-proportion z-test (50/50 split)", 0)]),
        row_wrap(10, [c_str("A10", "Total Experiment Sample", 22), c_fml("B10", "B9*2", 23), c_str("C10", "Control + Treatment combined", 0)]),
        row_wrap(11, [c_str("A11", "Assumed Daily Eligible Users", 5), c_num("B11", 250, 6), c_str("C11", "Peak filing season run-rate", 0)]),
        row_wrap(12, [c_str("A12", "Estimated Test Duration (days)", 5), c_fml("B12", "ROUNDUP(B10/B11,0)", 9), c_str("C12", "Keep live minimum 14 days for weekly cycle", 0)]),
        row_wrap(13, [c_str("A13", "Incremental Filings (per 10k users)", 22), c_fml("B13", "ROUNDUP(5400*B5*(2100/2800)*(1800/2100),0)", 23), c_str("C13", "Assumes downstream rates remain constant", 0)]),
        row_wrap(14, [c_str("A14", "Projected Revenue Lift (per 10k users)", 22), c_fml("B14", "B13*Executive_Summary!G6", 25), c_str("C14", "Incremental filings × Avg Rev/Filing", 0)]),
    ]
    xml6 = make_sheet_xml(s6, {1: 38, 2: 18, 3: 44})

    # Sheet 7: Raw_Data (all 10,000 rows)
    numeric_cols = {9, 10, 11, 12, 13, 14, 15, 18, 19, 20, 21}
    raw_rows = [row_wrap(1, [c_str(f"{col_letter(j+1)}1", h, 3) for j, h in enumerate(header)], 20)]
    for idx, rdata in enumerate(data_rows, start=2):
        cells = []
        for j, val in enumerate(rdata):
            ref = f"{col_letter(j+1)}{idx}"
            if j in numeric_cols:
                cells.append(c_num(ref, val, 0))
            else:
                cells.append(c_str(ref, val, 0))
        raw_rows.append(row_wrap(idx, cells))
    xml7 = make_sheet_xml(raw_rows, {1: 12, 2: 12, 4: 18, 5: 24, 6: 18, 7: 12, 8: 15, 9: 17, 17: 18, 18: 34}, freeze_row=1, auto_filter=f"A1:V{last_row}")

    sheet_names = [
        "Executive_Summary",
        "Pivot_By_Segment",
        "Pivot_By_Channel",
        "Pivot_Device_Exp",
        "Drop_Off_Reasons",
        "AB_Test_Model",
        "Raw_Data",
    ]
    sheets_xml = [xml1, xml2, xml3, xml4, xml5, xml6, xml7]

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheet_names) + 1)
        )
        + '</Types>'
    )

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )

    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        + "".join(
            f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
            for i, name in enumerate(sheet_names, start=1)
        )
        + '</sheets>'
        '<calcPr fullCalcOnLoad="1"/>'
        '</workbook>'
    )

    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheet_names) + 1)
        )
        + f'<Relationship Id="rId{len(sheet_names)+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with zipfile.ZipFile(OUT_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", styles_xml())
        for i, sx in enumerate(sheets_xml, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sx)

    print(f"Wrote {OUT_PATH} ({os.path.getsize(OUT_PATH) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
