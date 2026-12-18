"""Build the Excel reporting workbook (formula-driven) from the SQLite database.

Summary sheets use SUMIFS/IF formulas over the Data_* sheets, so they recalculate if you
change an input (blue cells) or paste in new data. Pivot tables cannot be written by
openpyxl: add one yourself from Data_RegSummary (Insert > PivotTable) - see README sheet.

Run: python src/build_workbook.py   (then recalculate: see README in repo root)
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db" / "insights.sqlite"
OUT = ROOT / "excel" / "Basketball_Insights_Workbook.xlsx"

FONT = "Arial"
F_BASE = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_TITLE = Font(name=FONT, size=14, bold=True, color="1F3A5F")
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_NOTE = Font(name=FONT, size=9, italic=True, color="595959")
FILL_HEAD = PatternFill("solid", fgColor="1F3A5F")
FILL_INPUT = PatternFill("solid", fgColor="FFFF00")
FILL_SECTION = PatternFill("solid", fgColor="DCE6F1")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NUM, PCT, MONEY = "#,##0;(#,##0);-", "0.0%;(0.0%);-", '"$"#,##0;("$"#,##0);-'
OKABE = ["0072B2", "E69F00", "009E73", "D55E00", "CC79A7", "56B4E9"]


def style_range(ws, ref, font=F_BASE, fmt=None, border=True, align=None):
    for row in ws[ref]:
        for c in row:
            c.font = font
            if fmt:
                c.number_format = fmt
            if border:
                c.border = BORDER
            if align:
                c.alignment = align


def header(ws, row, labels, col=1):
    for i, lab in enumerate(labels):
        c = ws.cell(row=row, column=col + i, value=lab)
        c.font, c.fill, c.border = F_HEAD, FILL_HEAD, BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def widths(ws, spec: dict[str, float]):
    for col, w in spec.items():
        ws.column_dimensions[col].width = w


def write_df(ws, df: pd.DataFrame, start_row=1):
    header(ws, start_row, list(df.columns))
    for r, rec in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c, v in enumerate(rec, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = F_BASE
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    for i, col in enumerate(df.columns, start=1):
        ws.column_dimensions[get_column_letter(i)].width = max(12, min(28, len(str(col)) + 4))


def main() -> None:
    con = sqlite3.connect(DB)
    reg = pd.read_sql_query(
        """SELECT r.season, a.region, g.programme_name AS programme,
                  COUNT(*) AS raw_rows,
                  SUM(CASE WHEN r.is_duplicate = 0 THEN 1 ELSE 0 END) AS unique_registrations,
                  SUM(r.is_duplicate) AS surplus_duplicates,
                  SUM(r.contactable) AS contactable
           FROM fact_registration r
           JOIN dim_association a ON a.association_code = r.association_code
           JOIN dim_programme g ON g.programme_id = r.programme_id
           GROUP BY r.season, a.region, g.programme_name ORDER BY r.season, a.region, g.programme_name""", con)
    fin = pd.read_sql_query(
        """SELECT f.month, f.category_id, c.category_name, c.category_type, f.budget_nzd, f.actual_nzd
           FROM fact_finance_month f JOIN dim_finance_category c USING(category_id) ORDER BY f.month, f.category_id""", con)
    camp = pd.read_sql_query(
        """SELECT f.campaign_id, c.channel, f.week_start, f.impressions, f.clicks, f.conversions, f.spend_nzd, f.data_origin
           FROM fact_campaign_week f JOIN dim_campaign c USING(campaign_id) ORDER BY f.campaign_id, f.week_start""", con)
    dq = pd.read_sql_query(
        """SELECT d.rule_id, d.rule_name, d.severity, CASE WHEN d.auto_fixable=1 THEN 'Automatic' ELSE 'Needs association' END AS fix_route,
                  COUNT(i.registration_id) AS records_flagged
           FROM dim_dq_rule d LEFT JOIN dq_issue i ON i.rule_id = d.rule_id GROUP BY d.rule_id ORDER BY d.rule_id""", con)
    total_rows = con.execute("SELECT COUNT(*) FROM fact_registration").fetchone()[0]
    avg_fee = con.execute("SELECT AVG(fee_paid_nzd) FROM fact_registration WHERE season=2025 AND is_duplicate=0 AND fee_paid_nzd BETWEEN 0 AND 400").fetchone()[0]
    con.close()
    val_path = ROOT / "reports" / "dq_rule_validation.csv"
    val = pd.read_csv(val_path) if val_path.exists() else None

    regions = list(dict.fromkeys(reg["region"]))
    programmes = list(dict.fromkeys(reg["programme"]))
    channels = sorted(camp["channel"].unique())
    cats = fin[["category_id", "category_name", "category_type"]].drop_duplicates().sort_values(["category_type", "category_id"], ascending=[False, True]).reset_index(drop=True)[["category_name", "category_type"]]
    months = sorted(fin["month"].unique())

    wb = Workbook()
    # ------------------------------------------------------------------ README
    ws = wb.active
    ws.title = "README"
    ws["A1"], ws["A1"].font = "Basketball Insights Hub - reporting workbook", F_TITLE
    lines = [
        ("Purpose", "Excel reporting layer of an independent portfolio project: KPI summary, participation, finance variance, campaign performance and data quality."),
        ("DATA ORIGIN", "ALL figures here are SYNTHETIC (fictional). They are not Basketball New Zealand data and must not be quoted as fact. Rows carry a data_origin flag in the database."),
        ("How it works", "Summary sheets are formulas over the Data_* sheets (SUMIFS, IF). Change a blue cell and everything recalculates."),
        ("Colour legend", "Blue text = input/assumption you can change. Yellow fill = key input. Black = formula. Green = cross-sheet link (none used: all summaries are single-workbook formulas)."),
        ("Pivot table", "Insert > PivotTable on Data_RegSummary (rows: region; columns: season; values: unique_registrations) to add an interactive pivot. openpyxl cannot create pivot tables, so this is a 2-minute manual step."),
        ("Sheets", "KPI_Summary | Participation | Finance_Variance | Campaigns | Data_Quality | Data_RegSummary | Data_Finance | Data_Campaign"),
        ("Reproduce", "python run_all.py in the repo root rebuilds the database, queries, exports and this workbook from source."),
        ("Assumptions", "Value per registration (Campaigns!B3) is an ASSUMED figure equal to the mean 2025 fee paid, used only to illustrate ROI. Finance is a calendar-year 2025 synthetic ledger in NZD."),
    ]
    for i, (k, v) in enumerate(lines, start=3):
        ws.cell(row=i, column=1, value=k).font = F_BOLD
        c = ws.cell(row=i, column=2, value=v)
        c.font, c.alignment = F_BASE, Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[i].height = 44
    widths(ws, {"A": 16, "B": 110})
    ws["B4"].font = Font(name=FONT, size=10, bold=True, color="C00000")

    # ------------------------------------------------------------------ data sheets
    wr = wb.create_sheet("Data_RegSummary")
    write_df(wr, reg)
    wf = wb.create_sheet("Data_Finance")
    write_df(wf, fin)
    for r in range(2, len(fin) + 2):
        wf.cell(row=r, column=5).number_format = MONEY
        wf.cell(row=r, column=6).number_format = MONEY
    wc = wb.create_sheet("Data_Campaign")
    write_df(wc, camp)
    nR, nF, nC = len(reg) + 1, len(fin) + 1, len(camp) + 1  # last data rows

    def rr(col):  # absolute range on Data_RegSummary
        return f"Data_RegSummary!${col}$2:${col}${nR}"

    def fr(col):
        return f"Data_Finance!${col}$2:${col}${nF}"

    def cr(col):
        return f"Data_Campaign!${col}$2:${col}${nC}"

    # ------------------------------------------------------------------ KPI_Summary
    ks = wb.create_sheet("KPI_Summary", 1)
    ks["A1"], ks["A1"].font = "KPI summary (synthetic data)", F_TITLE
    ks["A3"], ks["A3"].font = "Selected season", F_BOLD
    ks["B3"], ks["B3"].font, ks["B3"].fill = 2025, F_INPUT, FILL_INPUT
    ks["C3"], ks["C3"].font = "Input: choose 2024 or 2025 (growth needs a prior season in the data).", F_NOTE
    ks["A4"], ks["A4"].font = "Prior season", F_BOLD
    ks["B4"], ks["B4"].font = "=B3-1", F_BASE
    header(ks, 6, ["Participation and data quality", "Value", "Definition"])
    kpis = [
        ("Unique registrations (selected season)", f"=SUMIFS({rr('E')},{rr('A')},$B$3)", NUM, "Registrations after removing surplus duplicates."),
        ("Unique registrations (prior season)", f"=SUMIFS({rr('E')},{rr('A')},$B$4)", NUM, ""),
        ("Year-on-year growth", "=IF(B8=0,0,B7/B8-1)", PCT, "Selected / prior - 1."),
        ("Raw export rows", f"=SUMIFS({rr('D')},{rr('A')},$B$3)", NUM, "Rows in the export before any cleaning."),
        ("Overstatement if duplicates not removed", "=IF(B7=0,0,B10/B7-1)", PCT, "Raw rows / unique registrations - 1."),
        ("Contactable registrations", f"=SUMIFS({rr('G')},{rr('A')},$B$3)", NUM, "Consent = Y and a valid email."),
        ("Contactable share of registrations", "=IF(B7=0,0,B12/B7)", PCT, "Audience a CRM campaign could legitimately reach."),
    ]
    for i, (lab, f, fmt, note) in enumerate(kpis, start=7):
        ks.cell(row=i, column=1, value=lab)
        ks.cell(row=i, column=2, value=f).number_format = fmt
        ks.cell(row=i, column=3, value=note)
    style_range(ks, "A7:C13")
    for i in range(7, 14):
        ks.cell(row=i, column=3).font = F_NOTE
    header(ks, 15, ["Finance (calendar 2025, NZD)", "Value", "Definition"])
    fk = [
        ("Revenue - budget", f'=SUMIFS({fr("E")},{fr("D")},"Revenue")', MONEY, ""),
        ("Revenue - actual", f'=SUMIFS({fr("F")},{fr("D")},"Revenue")', MONEY, ""),
        ("Expenses - budget", f'=SUMIFS({fr("E")},{fr("D")},"Expense")', MONEY, ""),
        ("Expenses - actual", f'=SUMIFS({fr("F")},{fr("D")},"Expense")', MONEY, ""),
        ("Net result - budget", "=B16-B18", MONEY, "Revenue minus expenses."),
        ("Net result - actual", "=B17-B19", MONEY, ""),
        ("Net result variance (actual - budget)", "=B21-B20", MONEY, "Negative = worse than budget."),
    ]
    for i, (lab, f, fmt, note) in enumerate(fk, start=16):
        ks.cell(row=i, column=1, value=lab)
        ks.cell(row=i, column=2, value=f).number_format = fmt
        ks.cell(row=i, column=3, value=note)
    style_range(ks, "A16:C22")
    header(ks, 24, ["Marketing (campaign data, 2025)", "Value", "Definition"])
    mk = [
        ("Total campaign spend", f"=SUM({cr('G')})", MONEY, "All channels."),
        ("Registrations attributed to campaigns", f"=SUM({cr('F')})", NUM, "Platform-attributed conversions."),
        ("Blended cost per registration", "=IF(B26=0,0,B25/B26)", '"$"#,##0.00', "Spend / attributed registrations."),
    ]
    for i, (lab, f, fmt, note) in enumerate(mk, start=25):
        ks.cell(row=i, column=1, value=lab)
        ks.cell(row=i, column=2, value=f).number_format = fmt
        ks.cell(row=i, column=3, value=note)
    style_range(ks, "A25:C27")
    for r in list(range(7, 14)) + list(range(16, 23)) + list(range(25, 28)):
        ks.cell(row=r, column=3).font = F_NOTE
        ks.cell(row=r, column=3).alignment = Alignment(indent=1)
    widths(ks, {"A": 44, "B": 18, "C": 62})

    # ------------------------------------------------------------------ Participation
    pt = wb.create_sheet("Participation", 2)
    pt["A1"], pt["A1"].font = "Participation by region and programme (unique registrations)", F_TITLE
    header(pt, 3, ["Region", 2023, 2024, 2025, "YoY 2024", "YoY 2025", "Share of 2025"])
    for i, reg_name in enumerate(regions, start=4):
        pt.cell(row=i, column=1, value=reg_name)
        for j, col in enumerate("BCD"):
            pt[f"{col}{i}"] = f"=SUMIFS({rr('E')},{rr('A')},{col}$3,{rr('B')},$A{i})"
        pt[f"E{i}"] = f"=IF(B{i}=0,0,C{i}/B{i}-1)"
        pt[f"F{i}"] = f"=IF(C{i}=0,0,D{i}/C{i}-1)"
        pt[f"G{i}"] = f"=IF($D${4 + len(regions)}=0,0,D{i}/$D${4 + len(regions)})"
    tr = 4 + len(regions)
    pt.cell(row=tr, column=1, value="Total").font = F_BOLD
    for col in "BCD":
        pt[f"{col}{tr}"] = f"=SUM({col}4:{col}{tr - 1})"
    pt[f"E{tr}"], pt[f"F{tr}"], pt[f"G{tr}"] = f"=IF(B{tr}=0,0,C{tr}/B{tr}-1)", f"=IF(C{tr}=0,0,D{tr}/C{tr}-1)", f"=SUM(G4:G{tr - 1})"
    style_range(pt, f"A4:G{tr}")
    style_range(pt, f"B4:D{tr}", fmt=NUM)
    style_range(pt, f"E4:G{tr}", fmt=PCT)
    for c in "ABCDEFG":
        pt[f"{c}{tr}"].font = F_BOLD
    pt.conditional_formatting.add(f"F4:F{tr - 1}", ColorScaleRule(start_type="min", start_color="F8CBAD", mid_type="percentile", mid_value=50, mid_color="FFFFFF", end_type="max", end_color="9BC2E6"))
    pt.conditional_formatting.add(f"D4:D{tr - 1}", DataBarRule(start_type="num", start_value=0, end_type="max", color="56B4E9"))
    p0 = tr + 3
    header(pt, p0, ["Programme", 2023, 2024, 2025, "YoY 2024", "YoY 2025", "Share of 2025"])
    for i, prog in enumerate(programmes, start=p0 + 1):
        pt.cell(row=i, column=1, value=prog)
        for col in "BCD":
            pt[f"{col}{i}"] = f"=SUMIFS({rr('E')},{rr('A')},{col}${p0},{rr('C')},$A{i})"
        pt[f"E{i}"] = f"=IF(B{i}=0,0,C{i}/B{i}-1)"
        pt[f"F{i}"] = f"=IF(C{i}=0,0,D{i}/C{i}-1)"
        pt[f"G{i}"] = f"=IF($D${p0 + 1 + len(programmes)}=0,0,D{i}/$D${p0 + 1 + len(programmes)})"
    pe = p0 + 1 + len(programmes)
    pt.cell(row=pe, column=1, value="Total").font = F_BOLD
    for col in "BCD":
        pt[f"{col}{pe}"] = f"=SUM({col}{p0 + 1}:{col}{pe - 1})"
    pt[f"E{pe}"], pt[f"F{pe}"], pt[f"G{pe}"] = f"=IF(B{pe}=0,0,C{pe}/B{pe}-1)", f"=IF(C{pe}=0,0,D{pe}/C{pe}-1)", f"=SUM(G{p0 + 1}:G{pe - 1})"
    style_range(pt, f"A{p0 + 1}:G{pe}")
    style_range(pt, f"B{p0 + 1}:D{pe}", fmt=NUM)
    style_range(pt, f"E{p0 + 1}:G{pe}", fmt=PCT)
    for c in "ABCDEFG":
        pt[f"{c}{pe}"].font = F_BOLD
    pt.cell(row=pe + 2, column=1, value="Check: region total equals programme total for every season").font = F_NOTE
    pt.cell(row=pe + 2, column=4, value=f'=IF(AND(B{tr}=B{pe},C{tr}=C{pe},D{tr}=D{pe}),"OK","MISMATCH")').font = F_BOLD
    widths(pt, {"A": 26, "B": 11, "C": 11, "D": 11, "E": 12, "F": 12, "G": 14})
    ch = BarChart()
    ch.type, ch.title, ch.style = "bar", "2025 unique registrations by region", 10
    ch.add_data(Reference(pt, min_col=4, min_row=3, max_row=tr - 1), titles_from_data=True)
    ch.set_categories(Reference(pt, min_col=1, min_row=4, max_row=tr - 1))
    ch.legend = None
    ch.roundedCorners = False
    ch.x_axis.delete, ch.y_axis.delete = False, False
    ch.x_axis.scaling.orientation = "maxMin"
    ch.series[0].graphicalProperties.solidFill = OKABE[0]
    ch.height, ch.width = 9, 16
    pt.add_chart(ch, "I3")

    # ------------------------------------------------------------------ Finance_Variance
    fv = wb.create_sheet("Finance_Variance", 3)
    fv["A1"], fv["A1"].font = "Budget vs actual (calendar 2025, NZD, synthetic)", F_TITLE
    fv["A2"], fv["A2"].font = "Materiality threshold (abs variance %)", F_BOLD
    fv["B2"], fv["B2"].font, fv["B2"].fill, fv["B2"].number_format = 0.05, F_INPUT, FILL_INPUT, "0%"
    fv["C2"], fv["C2"].font = "Input: variances at or above this size are marked Material. Direction is shown for all lines.", F_NOTE
    header(fv, 3, ["Category", "Type", "Budget", "Actual", "Variance", "Variance %", "Direction", "Material?"])
    for i, row in cats.iterrows():
        r = 4 + i
        fv.cell(row=r, column=1, value=row["category_name"])
        fv.cell(row=r, column=2, value=row["category_type"])
        fv[f"C{r}"] = f"=SUMIFS({fr('E')},{fr('C')},$A{r})"
        fv[f"D{r}"] = f"=SUMIFS({fr('F')},{fr('C')},$A{r})"
        fv[f"E{r}"] = f"=D{r}-C{r}"
        fv[f"F{r}"] = f"=IF(C{r}=0,0,E{r}/C{r})"
        fv[f"G{r}"] = f'=IF(B{r}="Revenue",IF(D{r}>=C{r},"Favourable","Unfavourable"),IF(D{r}<=C{r},"Favourable","Unfavourable"))'
        fv[f"H{r}"] = f'=IF(ABS(F{r})>=$B$2,"Material","")'
    last = 3 + len(cats)
    style_range(fv, f"A4:H{last}")
    style_range(fv, f"C4:E{last}", fmt=MONEY)
    style_range(fv, f"F4:F{last}", fmt=PCT)
    t0 = last + 2
    for k, (lab, typ) in enumerate([("Total revenue", "Revenue"), ("Total expenses", "Expense")]):
        r = t0 + k
        fv.cell(row=r, column=1, value=lab).font = F_BOLD
        fv[f"C{r}"] = f'=SUMIFS(C$4:C${last},$B$4:$B${last},"{typ}")'
        fv[f"D{r}"] = f'=SUMIFS(D$4:D${last},$B$4:$B${last},"{typ}")'
        fv[f"E{r}"] = f"=D{r}-C{r}"
        fv[f"F{r}"] = f"=IF(C{r}=0,0,E{r}/C{r})"
    r = t0 + 2
    fv.cell(row=r, column=1, value="Net result (revenue - expenses)").font = F_BOLD
    fv[f"C{r}"], fv[f"D{r}"] = f"=C{t0}-C{t0 + 1}", f"=D{t0}-D{t0 + 1}"
    fv[f"E{r}"], fv[f"F{r}"] = f"=D{r}-C{r}", f"=IF(C{r}=0,0,E{r}/ABS(C{r}))"
    style_range(fv, f"A{t0}:G{t0 + 2}", font=F_BOLD)
    style_range(fv, f"C{t0}:E{t0 + 2}", font=F_BOLD, fmt=MONEY)
    style_range(fv, f"F{t0}:F{t0 + 2}", font=F_BOLD, fmt=PCT)
    fv.conditional_formatting.add(f"G4:G{last}", ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF", end_type="num", end_value=1, end_color="FFFFFF"))
    from openpyxl.formatting.rule import CellIsRule
    fv.conditional_formatting.add(f"G4:G{last}", CellIsRule(operator="equal", formula=['"Unfavourable"'], font=Font(name=FONT, color="C00000", bold=True)))
    fv.conditional_formatting.add(f"G4:G{last}", CellIsRule(operator="equal", formula=['"Favourable"'], font=Font(name=FONT, color="006100", bold=True)))
    m0 = t0 + 5
    header(fv, m0, ["Month", "Revenue actual", "Expenses actual", "Net actual", "Cumulative net actual", "Net budget", "Cumulative net budget"])
    for i, m in enumerate(months, start=m0 + 1):
        fv.cell(row=i, column=1, value=m)
        fv[f"B{i}"] = f'=SUMIFS({fr("F")},{fr("A")},$A{i},{fr("D")},"Revenue")'
        fv[f"C{i}"] = f'=SUMIFS({fr("F")},{fr("A")},$A{i},{fr("D")},"Expense")'
        fv[f"D{i}"] = f"=B{i}-C{i}"
        fv[f"E{i}"] = f"=SUM(D${m0 + 1}:D{i})"
        fv[f"F{i}"] = f'=SUMIFS({fr("E")},{fr("A")},$A{i},{fr("D")},"Revenue")-SUMIFS({fr("E")},{fr("A")},$A{i},{fr("D")},"Expense")'
        fv[f"G{i}"] = f"=SUM(F${m0 + 1}:F{i})"
    me = m0 + len(months)
    style_range(fv, f"A{m0 + 1}:G{me}")
    style_range(fv, f"B{m0 + 1}:G{me}", fmt=MONEY)
    fv.cell(row=me + 2, column=1, value="Sign convention: for revenue, actual above budget is favourable; for expenses, actual below budget is favourable.").font = F_NOTE
    widths(fv, {"A": 36, "B": 16, "C": 16, "D": 16, "E": 22, "F": 16, "G": 22, "H": 12})
    bc = BarChart()
    bc.type, bc.title, bc.style, bc.grouping = "bar", "Budget vs actual by category", 10, "clustered"
    bc.add_data(Reference(fv, min_col=3, max_col=4, min_row=3, max_row=last), titles_from_data=True)
    bc.set_categories(Reference(fv, min_col=1, min_row=4, max_row=last))
    bc.roundedCorners = False
    bc.legend.overlay = False
    bc.x_axis.delete, bc.y_axis.delete = False, False
    bc.x_axis.scaling.orientation = "maxMin"
    bc.series[0].graphicalProperties.solidFill, bc.series[1].graphicalProperties.solidFill = OKABE[5], OKABE[0]
    bc.height, bc.width = 11, 18
    fv.add_chart(bc, "J3")
    lc = LineChart()
    lc.title, lc.style = "Cumulative net result: actual vs budget", 10
    lc.add_data(Reference(fv, min_col=5, min_row=m0, max_row=me), titles_from_data=True)
    lc.add_data(Reference(fv, min_col=7, min_row=m0, max_row=me), titles_from_data=True)
    lc.set_categories(Reference(fv, min_col=1, min_row=m0 + 1, max_row=me))
    lc.roundedCorners = False
    lc.legend.overlay = False
    lc.x_axis.delete, lc.y_axis.delete = False, False
    lc.x_axis.tickLblPos = "low"
    for ser in lc.series:
        ser.smooth = False
    lc.series[0].graphicalProperties.line.solidFill, lc.series[1].graphicalProperties.line.solidFill = OKABE[3], OKABE[0]
    lc.height, lc.width = 9, 18
    fv.add_chart(lc, "J27")

    # ------------------------------------------------------------------ Campaigns
    cp = wb.create_sheet("Campaigns", 4)
    cp["A1"], cp["A1"].font = "Campaign performance by channel (synthetic, 2025)", F_TITLE
    cp["A3"], cp["A3"].font = "Assumed value per registration (NZD)", F_BOLD
    cp["B3"], cp["B3"].font, cp["B3"].fill, cp["B3"].number_format = round(float(avg_fee), 2), F_INPUT, FILL_INPUT, '"$"#,##0.00'
    cp["C3"], cp["C3"].font = "ASSUMPTION: mean 2025 fee paid (SQL q10). Not a margin. Change it to see ROI sensitivity.", F_NOTE
    header(cp, 5, ["Channel", "Impressions", "Clicks", "Registrations", "Spend", "CTR", "Click to reg", "Cost per reg", "ROI (assumed)"])
    for i, chn in enumerate(channels, start=6):
        cp.cell(row=i, column=1, value=chn)
        cp[f"B{i}"] = f"=SUMIFS({cr('D')},{cr('B')},$A{i})"
        cp[f"C{i}"] = f"=SUMIFS({cr('E')},{cr('B')},$A{i})"
        cp[f"D{i}"] = f"=SUMIFS({cr('F')},{cr('B')},$A{i})"
        cp[f"E{i}"] = f"=SUMIFS({cr('G')},{cr('B')},$A{i})"
        cp[f"F{i}"] = f"=IF(B{i}=0,0,C{i}/B{i})"
        cp[f"G{i}"] = f"=IF(C{i}=0,0,D{i}/C{i})"
        cp[f"H{i}"] = f"=IF(D{i}=0,0,E{i}/D{i})"
        cp[f"I{i}"] = f"=IF(E{i}=0,0,(D{i}*$B$3-E{i})/E{i})"
    ce = 5 + len(channels)
    cp.cell(row=ce + 1, column=1, value="All channels").font = F_BOLD
    for col in "BCDE":
        cp[f"{col}{ce + 1}"] = f"=SUM({col}6:{col}{ce})"
    cp[f"F{ce + 1}"], cp[f"G{ce + 1}"] = f"=IF(B{ce + 1}=0,0,C{ce + 1}/B{ce + 1})", f"=IF(C{ce + 1}=0,0,D{ce + 1}/C{ce + 1})"
    cp[f"H{ce + 1}"], cp[f"I{ce + 1}"] = f"=IF(D{ce + 1}=0,0,E{ce + 1}/D{ce + 1})", f"=IF(E{ce + 1}=0,0,(D{ce + 1}*$B$3-E{ce + 1})/E{ce + 1})"
    style_range(cp, f"A6:I{ce + 1}")
    style_range(cp, f"B6:D{ce + 1}", fmt=NUM)
    style_range(cp, f"E6:E{ce + 1}", fmt=MONEY)
    style_range(cp, f"F6:G{ce + 1}", fmt="0.00%")
    style_range(cp, f"H6:H{ce + 1}", fmt='"$"#,##0.00')
    style_range(cp, f"I6:I{ce + 1}", fmt='0.0"x"')
    for c in "ABCDEFGHI":
        cp[f"{c}{ce + 1}"].font = F_BOLD
    cp.cell(row=ce + 3, column=1, value="Owned channels (email, club newsletters) include only a small staff-time allowance, so their ROI is flattering. Read cost per registration alongside volume.").font = F_NOTE
    widths(cp, {"A": 34, "B": 14, "C": 11, "D": 14, "E": 12, "F": 9, "G": 13, "H": 13, "I": 14})
    cc = BarChart()
    cc.type, cc.title, cc.style = "bar", "Cost per registration by channel (NZD)", 10
    cc.add_data(Reference(cp, min_col=8, min_row=5, max_row=ce), titles_from_data=True)
    cc.set_categories(Reference(cp, min_col=1, min_row=6, max_row=ce))
    cc.legend, cc.roundedCorners = None, False
    cc.x_axis.delete, cc.y_axis.delete = False, False
    cc.x_axis.scaling.orientation = "maxMin"
    cc.series[0].graphicalProperties.solidFill = OKABE[1]
    cc.height, cc.width = 9, 16
    cp.add_chart(cc, "K3")

    # ------------------------------------------------------------------ Data_Quality
    dqs = wb.create_sheet("Data_Quality", 5)
    dqs["A1"], dqs["A1"].font = "Registration data quality (synthetic export)", F_TITLE
    dqs["A3"], dqs["A3"].font = "Total raw rows checked", F_BOLD
    dqs["B3"], dqs["B3"].font, dqs["B3"].number_format = int(total_rows), F_INPUT, NUM
    dqs["C3"], dqs["C3"].font = "Count from the pipeline (SQL: SELECT COUNT(*) FROM fact_registration).", F_NOTE
    header(dqs, 5, ["Rule", "What it checks", "Severity", "Fix route", "Records flagged", "% of all rows"])
    for i, rec in enumerate(dq.itertuples(index=False), start=6):
        dqs.cell(row=i, column=1, value=rec.rule_id)
        dqs.cell(row=i, column=2, value=rec.rule_name)
        dqs.cell(row=i, column=3, value=rec.severity)
        dqs.cell(row=i, column=4, value=rec.fix_route)
        dqs.cell(row=i, column=5, value=int(rec.records_flagged))
        dqs[f"F{i}"] = f"=IF($B$3=0,0,E{i}/$B$3)"
    de = 5 + len(dq)
    dqs.cell(row=de + 1, column=2, value="Total issues (a record can break several rules)").font = F_BOLD
    dqs[f"E{de + 1}"] = f"=SUM(E6:E{de})"
    style_range(dqs, f"A6:F{de + 1}")
    style_range(dqs, f"E6:E{de + 1}", fmt=NUM)
    style_range(dqs, f"F6:F{de + 1}", fmt="0.0%")
    dqs.conditional_formatting.add(f"E6:E{de}", DataBarRule(start_type="num", start_value=0, end_type="max", color="D55E00"))
    if val is not None:
        v0 = de + 4
        dqs.cell(row=v0 - 1, column=1, value="Validation against injected defects (ground truth held outside the pipeline)").font = F_BOLD
        header(dqs, v0, ["Rule", "Injected defect", "Injected", "Flagged", "True positives", "Recall", "Precision"])
        for i, rec in enumerate(val.itertuples(index=False), start=v0 + 1):
            dqs.cell(row=i, column=1, value=rec.rule_id)
            dqs.cell(row=i, column=2, value=rec.injected_defect)
            dqs.cell(row=i, column=3, value=int(rec.injected))
            dqs.cell(row=i, column=4, value=int(rec.flagged))
            dqs.cell(row=i, column=5, value=int(rec.true_positives))
            dqs[f"F{i}"] = f"=IF(C{i}=0,0,E{i}/C{i})"
            dqs[f"G{i}"] = f"=IF(D{i}=0,0,E{i}/D{i})"
        ve = v0 + len(val)
        style_range(dqs, f"A{v0 + 1}:G{ve}")
        style_range(dqs, f"C{v0 + 1}:E{ve}", fmt=NUM)
        style_range(dqs, f"F{v0 + 1}:G{ve}", fmt="0.0%")
        dqs.cell(row=ve + 2, column=1, value="Field-level rules are simple conditions and match the injected defects almost exactly: this proves the code does what it says, not that it would find every real-world problem. The duplicate rules (DQ01-DQ03) are the informative test.").font = F_NOTE
    widths(dqs, {"A": 10, "B": 44, "C": 12, "D": 20, "E": 16, "F": 12, "G": 12})

    from openpyxl.worksheet.properties import PageSetupProperties
    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"Saved {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
