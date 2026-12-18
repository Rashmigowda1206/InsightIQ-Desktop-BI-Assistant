from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.analytics import compute_overview_dashboard, compute_studio_analytics
from app.services.insights import generate_insights_and_recommendations


def _sql_literal_path(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace("'", "''") + "'"


def _clean_text(txt: Any) -> str:
    return str(txt or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_report_file(
    dataset_name: str,
    dataset_meta: dict[str, Any],
    parquet_path: Path,
    roles: dict[str, str | None],
    output_path: Path,
    report_format: str,
    title: str,
    sections: list[str],
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fmt = report_format.lower()

    overview = compute_overview_dashboard(parquet_path, roles, dataset_meta["quality_score"])
    cust_data = compute_studio_analytics(parquet_path, roles, "customers")
    ins_data = generate_insights_and_recommendations(parquet_path, roles, dataset_meta["quality_score"])

    if fmt == "csv":
        con = duckdb.connect(":memory:")
        try:
            con.execute(
                f"COPY (SELECT * FROM read_parquet({_sql_literal_path(parquet_path)}) LIMIT 50000) "
                f"TO {_sql_literal_path(output_path)} (HEADER, DELIMITER ',')"
            )
        finally:
            con.close()
        return output_path

    if fmt == "xlsx":
        return _build_excel_report(dataset_name, dataset_meta, overview, cust_data, ins_data, output_path, title)

    if fmt == "pdf":
        return _build_pdf_report(dataset_name, dataset_meta, overview, cust_data, ins_data, output_path, title, sections)

    raise ValueError(f"Unsupported report format: {fmt}")


def _build_excel_report(
    dataset_name: str,
    dataset_meta: dict[str, Any],
    overview: dict[str, Any],
    cust_data: dict[str, Any],
    ins_data: dict[str, Any],
    output_path: Path,
    title: str,
) -> Path:
    wb = openpyxl.Workbook()
    header_fill = PatternFill("solid", fgColor="1E1B4B")
    sub_fill = PatternFill("solid", fgColor="312E81")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=16, bold=True, color="4F46E5")

    # Sheet 1: Executive Overview
    ws = wb.active
    ws.title = "Executive Overview"
    ws["A1"] = title
    ws["A1"].font = title_font
    ws["A2"] = f"Dataset: {dataset_name} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"

    ws.append([])
    ws.append(["KPI Metric", "Value", "Change (%)", "Comparison"])
    for cell in ws[4]:
        cell.fill = header_fill
        cell.font = header_font

    kpis = overview["kpis"]
    kpi_rows = [
        ("Total Revenue", kpis["total_revenue"]["value"], kpis["total_revenue"]["change_pct"], kpis["total_revenue"]["comparison"]),
        ("Total Profit", kpis["total_profit"]["value"], kpis["total_profit"]["change_pct"], kpis["total_profit"]["comparison"]),
        ("Total Orders", kpis["total_orders"]["value"], kpis["total_orders"]["change_pct"], kpis["total_orders"]["comparison"]),
        ("Active Customers", kpis["active_customers"]["value"], kpis["active_customers"]["change_pct"], kpis["active_customers"]["comparison"]),
        ("Average Order Value", kpis["avg_order_value"]["value"], kpis["avg_order_value"]["change_pct"], kpis["avg_order_value"]["comparison"]),
        ("Revenue Growth (%)", kpis["revenue_growth"]["value"], kpis["revenue_growth"]["change_pct"], kpis["revenue_growth"]["comparison"]),
    ]
    for kr in kpi_rows:
        ws.append(list(kr))

    ws.append([])
    ws.append(["Dataset Summary", "Value"])
    for cell in ws[ws.max_row]:
        cell.fill = sub_fill
        cell.font = header_font
    ws.append(["Total Rows", dataset_meta["row_count"]])
    ws.append(["Total Columns", dataset_meta["column_count"]])
    ws.append(["Missing Cells", dataset_meta["missing_count"]])
    ws.append(["Duplicate Rows", dataset_meta["duplicate_count"]])
    ws.append(["Quality Score (%)", dataset_meta["quality_score"]])

    # Sheet 2: Revenue & Regional Trends + Embedded Charts
    ws_rev = wb.create_sheet("Revenue & Regions")
    ws_rev.append(["Period", "Revenue", "Profit", "Orders"])
    for c in ws_rev[1]:
        c.fill = header_fill
        c.font = header_font
    rev_series = overview["charts"]["revenue_overview"]
    for item in rev_series:
        ws_rev.append([item["period"], item["revenue"], item["profit"], item["orders"]])

    if len(rev_series) >= 2:
        line = LineChart()
        line.title = "Monthly Revenue & Profit"
        line.style = 10
        data_ref = Reference(ws_rev, min_col=2, min_row=1, max_col=3, max_row=len(rev_series) + 1)
        cats_ref = Reference(ws_rev, min_col=1, min_row=2, max_row=len(rev_series) + 1)
        line.add_data(data_ref, titles_from_data=True)
        line.set_categories(cats_ref)
        ws_rev.add_chart(line, "F2")

    reg_start = len(rev_series) + 4
    ws_rev.cell(row=reg_start, column=1, value="Region").fill = header_fill
    ws_rev.cell(row=reg_start, column=1).font = header_font
    ws_rev.cell(row=reg_start, column=2, value="Revenue").fill = header_fill
    ws_rev.cell(row=reg_start, column=2).font = header_font
    ws_rev.cell(row=reg_start, column=3, value="Profit").fill = header_fill
    ws_rev.cell(row=reg_start, column=3).font = header_font
    ws_rev.cell(row=reg_start, column=4, value="Orders").fill = header_fill
    ws_rev.cell(row=reg_start, column=4).font = header_font

    reg_sales = overview["charts"]["regional_sales"]
    for idx, rg in enumerate(reg_sales, start=reg_start + 1):
        ws_rev.cell(row=idx, column=1, value=rg["name"])
        ws_rev.cell(row=idx, column=2, value=rg["revenue"])
        ws_rev.cell(row=idx, column=3, value=rg["profit"])
        ws_rev.cell(row=idx, column=4, value=rg["orders"])

    if len(reg_sales) >= 1:
        bar = BarChart()
        bar.title = "Regional Revenue"
        data_ref = Reference(ws_rev, min_col=2, min_row=reg_start, max_col=3, max_row=reg_start + len(reg_sales))
        cats_ref = Reference(ws_rev, min_col=1, min_row=reg_start + 1, max_row=reg_start + len(reg_sales))
        bar.add_data(data_ref, titles_from_data=True)
        bar.set_categories(cats_ref)
        ws_rev.add_chart(bar, "F19")

    # Sheet 3: Products & Categories
    ws_prod = wb.create_sheet("Products & Categories")
    ws_prod.append(["Product", "Revenue", "Profit", "Units", "Margin (%)"])
    for c in ws_prod[1]:
        c.fill = header_fill
        c.font = header_font
    for p in overview["top_products"]:
        ws_prod.append([p["name"], p["revenue"], p["profit"], p["quantity"], p["margin_pct"]])

    # Sheet 4: Customers
    if cust_data.get("supported"):
        ws_cust = wb.create_sheet("Customer Analysis")
        ws_cust.append(["Segment", "Customers", "Revenue", "Avg Spend"])
        for c in ws_cust[1]:
            c.fill = header_fill
            c.font = header_font
        for seg in cust_data.get("segments", []):
            ws_cust.append([seg["segment"], seg["customers"], seg["revenue"], seg["avg_spend"]])

    # Sheet 5: AI Insights & Recommendations
    ws_ins = wb.create_sheet("AI Insights & Actions")
    ws_ins.append(["Type", "Category / Problem", "Finding / Recommendation", "Priority", "Evidence"])
    for c in ws_ins[1]:
        c.fill = header_fill
        c.font = header_font
    for ins in ins_data.get("insights", []):
        ws_ins.append(["Insight", ins["category"], f"{ins['title']} — {ins['description']}", ins["priority"], ins["analytical_evidence"]])
    for rec in ins_data.get("recommendations", []):
        ws_ins.append(["Recommendation", rec["problem"], rec["recommendation"], rec["priority"], rec["evidence"]])

    for sheet in wb.worksheets:
        for col in sheet.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=12)
            sheet.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 14), 52)
            for cell in col:
                cell.alignment = Alignment(vertical="center", wrap_text=False)

    wb.save(output_path)
    return output_path


def _build_pdf_report(
    dataset_name: str,
    dataset_meta: dict[str, Any],
    overview: dict[str, Any],
    cust_data: dict[str, Any],
    ins_data: dict[str, Any],
    output_path: Path,
    title: str,
    sections: list[str],
) -> Path:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("IIQH1", parent=styles["Heading1"], fontSize=20, textColor=colors.HexColor("#4F46E5"), spaceAfter=6)
    h2 = ParagraphStyle("IIQH2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#1E1B4B"), spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("IIQBody", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B"))
    muted = ParagraphStyle("IIQMuted", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#64748B"), spaceAfter=10)

    story: list[Any] = []
    story.append(Paragraph(_clean_text(title), h1))
    story.append(
        Paragraph(
            f"InsightIQ Executive Analytics Report • Dataset: <b>{_clean_text(dataset_name)}</b> • "
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            muted,
        )
    )

    def styled_table(data: list[list[Any]], col_widths=None):
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E1B4B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return t

    kpis = overview["kpis"]
    if "Business Overview" in sections or not sections:
        story.append(Paragraph("1. Business Overview & KPIs", h2))
        kpi_table = [
            ["Metric", "Current Value", "Change", "Context"],
            ["Total Revenue", f"{kpis['total_revenue']['value']:,.2f}", f"{kpis['total_revenue']['change_pct']:+.1f}%", kpis["total_revenue"]["comparison"]],
            ["Total Profit", f"{kpis['total_profit']['value']:,.2f}", f"{kpis['total_profit']['change_pct']:+.1f}%", kpis["total_profit"]["comparison"]],
            ["Total Orders", f"{kpis['total_orders']['value']:,}", f"{kpis['total_orders']['change_pct']:+.1f}%", kpis["total_orders"]["comparison"]],
            ["Active Customers", f"{kpis['active_customers']['value']:,}", f"{kpis['active_customers']['change_pct']:+.1f}%", kpis["active_customers"]["comparison"]],
            ["Average Order Value", f"{kpis['avg_order_value']['value']:,.2f}", f"{kpis['avg_order_value']['change_pct']:+.1f}%", kpis["avg_order_value"]["comparison"]],
            ["Revenue Growth", f"{kpis['revenue_growth']['value']:+.1f}%", f"{kpis['revenue_growth']['change_pct']:+.1f}%", kpis["revenue_growth"]["comparison"]],
        ]
        story.append(styled_table(kpi_table, [1.8 * inch, 1.5 * inch, 1.0 * inch, 2.7 * inch]))

    if "Dataset Summary" in sections or not sections:
        story.append(Paragraph("2. Dataset Summary & Data Quality", h2))
        ds_table = [
            ["Total Records", "Total Columns", "Missing Cells", "Duplicate Rows", "Quality Score"],
            [
                f"{dataset_meta['row_count']:,}",
                f"{dataset_meta['column_count']}",
                f"{dataset_meta['missing_count']:,}",
                f"{dataset_meta['duplicate_count']:,}",
                f"{dataset_meta['quality_score']}%",
            ],
        ]
        story.append(styled_table(ds_table, [1.4 * inch] * 5))

    rev_series = overview["charts"]["revenue_overview"]
    if ("Revenue Analysis" in sections or "Charts and Graphs" in sections or not sections) and rev_series:
        story.append(Paragraph("3. Revenue & Monthly Sales Trend", h2))
        d = Drawing(480, 175)
        d.add(String(10, 160, "Monthly Revenue Trajectory", fontSize=10, fillColor=colors.HexColor("#1E1B4B")))
        lp = LinePlot()
        lp.x = 50
        lp.y = 28
        lp.height = 115
        lp.width = 410
        pts = [(i, float(item["revenue"])) for i, item in enumerate(rev_series[-18:])]
        lp.data = [pts]
        lp.lines[0].strokeColor = colors.HexColor("#6366F1")
        lp.lines[0].strokeWidth = 2.0
        lp.yValueAxis.valueMin = 0
        if max((p[1] for p in pts), default=0.0) <= 0.0:
            lp.yValueAxis.valueMax = 1.0
        d.add(lp)
        story.append(d)

    if ("Product Performance" in sections or not sections) and overview["top_products"]:
        story.append(Paragraph("4. Top Product Performance", h2))
        p_rows = [["Product", "Revenue", "Profit", "Units", "Margin %"]]
        for p in overview["top_products"][:8]:
            p_rows.append([_clean_text(p["name"]), f"{p['revenue']:,.2f}", f"{p['profit']:,.2f}", f"{int(p['quantity']):,}", f"{p['margin_pct']}%"])
        story.append(styled_table(p_rows, [2.6 * inch, 1.2 * inch, 1.2 * inch, 1.0 * inch, 1.0 * inch]))

    if ("Regional Analysis" in sections or not sections) and overview["charts"]["regional_sales"]:
        story.append(Paragraph("5. Regional Performance", h2))
        regs = overview["charts"]["regional_sales"]
        r_rows = [["Region", "Revenue", "Profit", "Orders", "Margin %"]]
        for r in regs:
            r_rows.append([_clean_text(r["name"]), f"{r['revenue']:,.2f}", f"{r['profit']:,.2f}", f"{r['orders']:,}", f"{r['margin_pct']}%"])
        story.append(styled_table(r_rows, [1.8 * inch, 1.4 * inch, 1.4 * inch, 1.2 * inch, 1.2 * inch]))

        # Regional Bar Chart
        d2 = Drawing(480, 175)
        d2.add(String(10, 160, "Regional Revenue Comparison", fontSize=10, fillColor=colors.HexColor("#1E1B4B")))
        bc = VerticalBarChart()
        bc.x = 50
        bc.y = 28
        bc.height = 115
        bc.width = 410
        bc.data = [[float(r["revenue"]) for r in regs]]
        bc.categoryAxis.categoryNames = [str(r["name"])[:12] for r in regs]
        bc.bars[0].fillColor = colors.HexColor("#8B5CF6")
        bc.valueAxis.valueMin = 0
        if max((float(r["revenue"]) for r in regs), default=0.0) <= 0.0:
            bc.valueAxis.valueMax = 1.0
        d2.add(bc)
        story.append(Spacer(1, 8))
        story.append(d2)

    if ("Customer Analysis" in sections or not sections) and cust_data.get("supported"):
        story.append(Paragraph("6. Customer Analysis", h2))
        cs = cust_data["summary"]
        story.append(
            Paragraph(
                f"Total Customers: <b>{cs['total_customers']:,}</b> • Returning Customers: <b>{cs['returning_customers']:,}</b> "
                f"({cs['retention_rate_pct']}% retention) • Average Customer LTV: <b>{cs['avg_customer_ltv']:,.2f}</b>",
                body,
            )
        )

    if ("AI Insights" in sections or not sections) and ins_data.get("insights"):
        story.append(Paragraph("7. AI-Generated Business Insights", h2))
        for ins in ins_data["insights"][:6]:
            story.append(
                Paragraph(
                    f"<b>[{ins['priority'].upper()}] {_clean_text(ins['title'])}</b>: {_clean_text(ins['description'])} "
                    f"<i>(Evidence: {_clean_text(ins['analytical_evidence'])})</i>",
                    body,
                )
            )
            story.append(Spacer(1, 4))

    if ("Recommendations" in sections or not sections) and ins_data.get("recommendations"):
        story.append(Paragraph("8. Actionable Business Recommendations", h2))
        for rec in ins_data["recommendations"][:6]:
            story.append(
                Paragraph(
                    f"<b>Issue:</b> {_clean_text(rec['problem'])}<br/>"
                    f"<b>Action:</b> {_clean_text(rec['recommendation'])}",
                    body,
                )
            )
            story.append(Spacer(1, 5))

    doc.build(story)
    return output_path
