"""Printable summary of recorded events. No inbox bodies or account credentials."""

from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    LongTable,
    TableStyle,
)


def render_pdf(case):
    stream = BytesIO()
    width, height = A4
    ink = "#15362F"
    green = "#08785A"

    def frame(c, doc):
        c.setFillColor(HexColor(green))
        c.setFont("Helvetica-Bold", 14)
        c.drawString(48, height - 49, "RefundRadar")
        c.setFont("Helvetica", 10)
        c.drawRightString(
            width - 48,
            height - 49,
            "SAMPLE ONLY" if case["demo"] else "PERSONAL RECORD",
        )
        c.setStrokeColor(HexColor("#C8DDD6"))
        c.line(48, height - 63, width - 48, height - 63)
        c.line(48, 56, width - 48, 56)
        c.setFont("Helvetica", 9)
        c.drawString(48, 38, "Prepared " + case["as_of"] + "  /  IST")
        c.drawRightString(width - 48, 38, "Page " + str(doc.page))

    def para(value, size=10, bold=False, color=ink):
        return Paragraph(
            escape(value),
            ParagraphStyle(
                "text",
                fontName="Helvetica-Bold" if bold else "Helvetica",
                fontSize=size,
                leading=size * 1.4,
                textColor=HexColor(color),
            ),
        )

    doc = SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=78,
        bottomMargin=68,
        title="Refund follow-up",
    )
    items = [
        para("Refund follow-up", 25, True),
        Spacer(1, 8),
        para(case["merchant"], 15, True, green),
        para("Reference   /   " + (case["reference"] or "Not recorded")),
        Spacer(1, 18),
    ]

    def table(rows, widths, header):
        return LongTable(
            rows,
            colWidths=widths,
            repeatRows=1,
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HexColor(header)),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [HexColor("#F0F7F4"), HexColor("#FFFFFF")],
                    ),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ]
            ),
        )

    def head(*labels):
        return [para(x, 10, True, "#FFFFFF") for x in labels]

    def cash(n):
        return f"INR {n // 100:,}.{n % 100:02d}"

    items.extend(
        [
            table(
                [
                    head("Expected", "Confirmed", "Outstanding"),
                    [
                        para(cash(case[k]), 11, True)
                        for k in ("expected", "received", "balance")
                    ],
                ],
                [166, 166, 166],
                green,
            ),
            Spacer(1, 13),
            para(
                f"Expected by {case['due']}   /   {case['days']} day{'s' if case['days'] != 1 else ''} overdue",
                11,
                True,
            ),
            Spacer(1, 24),
            para("Recorded events", 15, True),
            Spacer(1, 8),
        ]
    )
    rows = [head("Date", "Event", "Details")]
    for event in case["events"]:
        rows.append(
            [
                para(event["day"] or "Unknown"),
                para(event["label"]),
                para(event["detail"]),
            ]
        )
    items.extend(
        [
            table(rows, [90, 154, 254], ink),
            Spacer(1, 20),
            para("About this summary", 11, True),
            Spacer(1, 4),
            para(
                "Based on user-confirmed records. Message dates may differ from settlement dates. Verify credits against original bank statements. This summary does not certify that a payment is missing.",
                10,
                False,
                "#45615A",
            ),
        ]
    )
    doc.build(items, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
