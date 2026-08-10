# backend/app/reporter/pdf_builder.py
"""Reporter Agent — PDF rendering with source_evidence_id citations."""
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from typing import List
from app.contracts.finding import Finding


def build_pdf_report(output_path: str, case_title: str, narrative: str, findings: List[Finding]) -> str:
    doc = SimpleDocTemplate(output_path, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"IDF Investigation Report — {case_title}", styles["Title"]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Narrative Summary", styles["Heading2"]))
    for line in narrative.split("\n"):
        elements.append(Paragraph(line if line.strip() else "&nbsp;", styles["Normal"]))
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("Findings & Evidence Citations", styles["Heading2"]))
    table_data = [["Claim", "Agent", "Confidence", "Source Evidence ID(s)"]]
    for f in findings:
        table_data.append([
            f.claim, f.agent_name, f"{round(f.confidence * 100, 1)}%",
            ", ".join(f.source_evidence_ids) or "N/A"
        ])

    table = Table(table_data, colWidths=[180, 90, 70, 160])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(table)

    doc.build(elements)
    return output_path