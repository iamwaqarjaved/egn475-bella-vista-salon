from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "EGN475_W6A2_JavedWaqar.md"
OUTPUT = ROOT / "EGN475_W6A2_JavedWaqar.pdf"


def escape(text):
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_pdf():
    document = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=letter,
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title="EGN475 W6A2 - Javed Waqar",
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "ReportTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#34513f"),
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            "TableHeader",
            parent=styles["BodyText"],
            textColor=colors.white,
            fontName="Helvetica-Bold",
        )
    )
    styles["Heading1"].textColor = colors.HexColor("#34513f")
    styles["Heading2"].textColor = colors.HexColor("#42634f")

    story = []
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        if not line:
            story.append(Spacer(1, 0.06 * inch))
            index += 1
            continue

        if line.startswith("# "):
            story.append(
                Paragraph(
                    escape(line[2:].replace("**", "")),
                    styles["ReportTitle"],
                )
            )
        elif line.startswith("## "):
            story.append(PageBreak())
            story.append(
                Paragraph(
                    escape(line[3:].replace("**", "")),
                    styles["Heading1"],
                )
            )
        elif line.startswith("### "):
            story.append(
                Paragraph(
                    escape(line[4:].replace("**", "")),
                    styles["Heading2"],
                )
            )
        elif line.startswith("#### "):
            story.append(
                Paragraph(
                    escape(line[5:].replace("**", "")),
                    styles["Heading3"],
                )
            )
        elif line.startswith("|"):
            table_lines = []
            while index < len(lines) and lines[index].startswith("|"):
                table_lines.append(lines[index])
                index += 1
            rows = []
            for table_line in table_lines:
                if set(table_line.replace("|", "").replace("-", "").strip()) == set():
                    continue
                is_header = not rows
                rows.append(
                    [
                        Paragraph(
                            escape(cell.strip()),
                            styles["TableHeader"] if is_header else styles["BodyText"],
                        )
                        for cell in table_line.strip().strip("|").split("|")
                    ]
                )
            if rows:
                available_width = letter[0] - document.leftMargin - document.rightMargin
                column_width = available_width / len(rows[0])
                table = Table(
                    rows,
                    colWidths=[column_width] * len(rows[0]),
                    repeatRows=1,
                    hAlign="LEFT",
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#42634f")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#9aa69d")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 7),
                            ("LEFTPADDING", (0, 0), (-1, -1), 4),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                            ("TOPPADDING", (0, 0), (-1, -1), 4),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ]
                    )
                )
                story.append(table)
                story.append(Spacer(1, 0.1 * inch))
            continue
        elif line.startswith("- [") or line.startswith("- "):
            story.append(
                Paragraph(
                    "• " + escape(line.lstrip("- ").replace("**", "")),
                    styles["BodyText"],
                )
            )
        elif line.startswith("```"):
            index += 1
            code_lines = []
            while index < len(lines) and not lines[index].startswith("```"):
                code_lines.append(lines[index])
                index += 1
            story.append(
                Paragraph(
                    "<br/>".join(escape(code_line) for code_line in code_lines),
                    ParagraphStyle(
                        "Code",
                        parent=styles["Code"],
                        backColor=colors.HexColor("#f2f1ed"),
                        borderPadding=6,
                        fontSize=8,
                    ),
                )
            )
        elif line.startswith("> "):
            story.append(
                Paragraph(
                    escape(line[2:]),
                    ParagraphStyle(
                        "Quote",
                        parent=styles["BodyText"],
                        leftIndent=18,
                        rightIndent=18,
                        textColor=colors.HexColor("#555555"),
                    ),
                )
            )
        else:
            story.append(Paragraph(escape(line.replace("**", "")), styles["BodyText"]))
        index += 1

    document.build(story)


if __name__ == "__main__":
    build_pdf()
    print(OUTPUT)
