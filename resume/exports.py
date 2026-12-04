import re
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from .qualifications import compact_qualifications


INK = "172438"
MUTED = "43516A"
ACCENT = "254A73"
RULE = "A8B8C9"
PDF_HYPHENS = str.maketrans({"\u2010": "-", "\u2011": "-"})
DASHES = r"\-\u2010\u2011\u2012\u2013\u2014\u2015"
ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
CONTACT_TOKEN = re.compile(r"((?:https?://|www\.)\S+|\S+@\S+)")


def readable_date(match):
    try:
        day = date.fromisoformat(match[0])
    except ValueError:
        return match[0]
    return f"{day:%b} {day.day}, {day.year}"


def resume_prose(text):
    parts = CONTACT_TOKEN.split(text)
    for index in range(0, len(parts), 2):
        part = ISO_DATE.sub(readable_date, parts[index])
        part = re.sub(rf"(?<=\d)\s*[{DASHES}]\s*(?=\d)", " to ", part)
        part = re.sub(r"(?<!\w)[-\u2212](?=\d)", "minus ", part)
        part = re.sub(r"\s*[\u2013\u2014\u2015]+\s*", ", ", part)
        parts[index] = re.sub(rf"[{DASHES}]+", " ", part)
    return " ".join("".join(parts).split())


def resume_dates(text):
    return re.sub(rf"\s*[{DASHES}]+\s*", " to ", ISO_DATE.sub(readable_date, text)).strip()


def document_lines(content):
    if content.get("candidate_name"):
        yield "name", content["candidate_name"]
    if content.get("contact"):
        contact = " · ".join(line.strip() for line in content["contact"].splitlines() if line.strip())
        if contact:
            yield "contact", contact
    if content.get("summary"):
        yield "section", "Professional Summary"
        yield "text", resume_prose(content["summary"])

    qualifications = compact_qualifications(content.get("qualifications", []))
    if skills := qualifications.pop("Skills", []):
        yield "section", "Skills"
        yield "text", resume_prose(" · ".join(skills))

    section = None
    for group in content["groups"]:
        if section != group["section"]:
            section = group["section"]
            yield "section", section
        heading = resume_prose(group["title"])
        if group["role"] and group["role"].casefold() != group["title"].casefold():
            heading += f" · {resume_prose(group['role'])}"
        if group["organization"]:
            heading += f", {group['organization']}"
        yield "heading", heading
        if group.get("dates"):
            yield "date", resume_dates(group["dates"])
        elif group.get("start"):
            yield "date", resume_dates(f"{group['start']} to {group['end']}")
        for bullet in group["bullets"]:
            yield "bullet", resume_prose(bullet["text"])

    for section in ("Education", "Certifications", "Languages"):
        if items := qualifications.pop(section, []):
            yield "section", section
            if section == "Languages":
                yield "text", resume_prose(" · ".join(items))
            else:
                for item in items:
                    yield "text", resume_prose(item)
    for section, items in qualifications.items():
        yield "section", section
        for item in items:
            yield "text", resume_prose(item)


def export_docx(content):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt, RGBColor

    document = Document()
    page = document.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin = page.right_margin = Pt(44)
    page.top_margin = page.bottom_margin = Pt(42)
    style_names = {
        "name": "Title", "contact": "Subtitle", "section": "Heading 1",
        "heading": "Heading 2", "date": "Caption", "text": "Normal", "bullet": "List Bullet",
    }
    formats = {
        "Normal": (10, INK, 0, 3, False, False),
        "Title": (23, INK, 0, 3, True, True),
        "Subtitle": (9.5, MUTED, 0, 6, False, True),
        "Heading 1": (11, ACCENT, 8, 4, True, True),
        "Heading 2": (10.5, INK, 4, 1, True, True),
        "Caption": (9, MUTED, 0, 2, False, True),
        "List Bullet": (10, INK, 0, 2, False, False),
    }
    for name, (size, color, before, after, bold, keep_next) in formats.items():
        style = document.styles[name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.bold = bold
        style.font.italic = False
        paragraph = style.paragraph_format
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.space_before = Pt(before)
        paragraph.space_after = Pt(after)
        paragraph.line_spacing = 1.12
        paragraph.keep_with_next = keep_next
        paragraph.keep_together = True
        paragraph.widow_control = True

    for kind, text in document_lines(content):
        paragraph = document.add_paragraph(text, style=style_names[kind])
        if kind == "section":
            border = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            for key, value in (("val", "single"), ("sz", "4"), ("space", "2"), ("color", RULE)):
                bottom.set(qn(f"w:{key}"), value)
            border.append(bottom)
            paragraph._p.get_or_add_pPr().append(border)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def export_pdf(content):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate

    output = BytesIO()
    body = ParagraphStyle(
        "Resume body", fontName="Helvetica", fontSize=10, leading=13, textColor=HexColor(f"#{INK}"),
        spaceAfter=3, allowWidows=0, allowOrphans=0,
    )
    styles = {
        "text": body,
        "name": ParagraphStyle(
            "Resume name", parent=body, fontName="Helvetica-Bold", fontSize=23, leading=26,
            spaceAfter=4, keepWithNext=True,
        ),
        "contact": ParagraphStyle(
            "Resume contact", parent=body, fontSize=9.5, leading=12, textColor=HexColor(f"#{MUTED}"),
            spaceAfter=7, keepWithNext=True,
        ),
        "section": ParagraphStyle(
            "Resume section", parent=body, fontName="Helvetica-Bold", fontSize=11, leading=14,
            textColor=HexColor(f"#{ACCENT}"), spaceBefore=7, spaceAfter=2, keepWithNext=True,
        ),
        "heading": ParagraphStyle(
            "Resume role", parent=body, fontName="Helvetica-Bold", fontSize=10.5, leading=13,
            spaceBefore=4, spaceAfter=1, keepWithNext=True,
        ),
        "date": ParagraphStyle(
            "Resume dates", parent=body, fontSize=9, leading=11, textColor=HexColor(f"#{MUTED}"),
            spaceAfter=2, keepWithNext=True,
        ),
        "bullet": ParagraphStyle(
            "Resume bullet", parent=body, leftIndent=12, bulletIndent=1, spaceAfter=2,
        ),
    }
    paragraphs = []
    for kind, text in document_lines(content):
        paragraphs.append(Paragraph(
            escape(text.translate(PDF_HYPHENS)).replace("\n", "<br/>"), styles[kind],
            bulletText="•" if kind == "bullet" else None,
        ))
        if kind == "section":
            rule = HRFlowable(width="100%", thickness=0.45, color=HexColor(f"#{RULE}"), spaceAfter=3)
            rule.keepWithNext = True
            paragraphs.append(rule)
    document = SimpleDocTemplate(
        output, title="Résumé", pagesize=A4, leftMargin=38, rightMargin=38, topMargin=36, bottomMargin=36,
    )
    document.build(paragraphs)
    return output.getvalue()
