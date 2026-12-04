"""Liste figée d'un pool au format PDF (publiée avant le tirage)."""

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def snapshot_pdf(*, title: str, subtitle: str, sha256: str, rows) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=title,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 6),
        Paragraph(
            f"SHA-256 de la liste canonique (CSV) : <font face='Courier'>{sha256}</font>",
            styles["Normal"],
        ),
        Spacer(1, 12),
    ]
    data = [["N°", "Billet", "Joueur (pseudonyme)"]] + [
        [str(number), code, player] for number, code, player in rows
    ]
    if len(data) == 1:
        data.append(["—", "Aucun billet", "—"])
    table = Table(data, repeatRows=1, colWidths=[60, 220, 160])
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")),
            ]
        )
    )
    story.append(table)
    doc.build(story)
    return buffer.getvalue()
