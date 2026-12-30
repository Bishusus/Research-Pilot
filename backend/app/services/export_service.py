"""Professional PDF and DOCX export for generated reports."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.pdfgen import canvas as pdf_canvas

from app.core.errors import ExportError
from app.schemas.report import ReportSchema

_CITATION_RE = re.compile(r"\[\[(\d+)\]\]")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")

INK = colors.HexColor("#18181b")
BODY = colors.HexColor("#27272a")
MUTED = colors.HexColor("#71717a")
ACCENT = colors.HexColor("#4338ca")
RULE = colors.HexColor("#d4d4d8")


@dataclass
class ExportContext:
    report: ReportSchema
    references: list[dict[str, Any]] = field(default_factory=list)
    topic: str = ""
    report_type: str = "general"
    depth: str = "standard"
    target_audience: str = ""
    generated_at: str = ""


def export_text(text: str) -> str:
    """Turn internal [[n]] citation markup into readable [n] and drop stray markers."""
    return _CITATION_RE.sub(r"[\1]", text or "")


def _pdf_markup(text: str) -> str:
    """Escape text for ReportLab paragraphs, then apply safe bold/citation markup."""
    escaped = escape(export_text(text or ""))
    escaped = _BOLD_RE.sub(r"<b>\1</b>", escaped)
    return escaped.replace("\n", "<br/>")


def _reference_line(index: int, reference: dict[str, Any]) -> str:
    title = str(reference.get("title") or "Untitled source").strip().rstrip(".")
    author = str(reference.get("author") or "").strip().rstrip(".")
    domain = str(reference.get("domain") or "unknown domain").strip()
    published_at = reference.get("publishedAt")
    published = f"Published {str(published_at)[:10]}." if published_at else "Publication date not available."
    url = str(reference.get("url") or "").strip()
    parts = [f"[{index}] {title}."]
    if author:
        parts.append(f"{author}.")
    parts.append(f"{domain}.")
    parts.append(published)
    if url:
        parts.append(url)
    return " ".join(parts)


class _NumberedCanvas(pdf_canvas.Canvas):
    """Canvas that draws 'Page X of Y' footers on every page."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:  # noqa: N802 - ReportLab API
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        page_count = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(page_count)
            super().showPage()
        super().save()

    def _draw_footer(self, page_count: int) -> None:
        width, _height = LETTER
        margin = 0.85 * inch
        y = 0.52 * inch
        self.saveState()
        self.setStrokeColor(RULE)
        self.setLineWidth(0.5)
        self.line(margin, y + 10, width - margin, y + 10)
        self.setFillColor(MUTED)
        self.setFont("Helvetica", 8.5)
        self.drawString(margin, y, "ResearchPilot · Research Report")
        label = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(width - margin, y, label)
        self.restoreState()


class _ReportPdfTemplate(BaseDocTemplate):
    def __init__(self, buffer: BytesIO, *, title: str, footer_title: str) -> None:
        super().__init__(
            buffer,
            pagesize=LETTER,
            leftMargin=0.95 * inch,
            rightMargin=0.95 * inch,
            topMargin=0.9 * inch,
            bottomMargin=0.9 * inch,
            title=title,
            author="ResearchPilot",
            subject="Research report",
            creator="ResearchPilot",
        )
        self.footer_title = footer_title
        self._toc_counter = 0
        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="body",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates([PageTemplate(id="report", frames=[frame])])

    def afterFlowable(self, flowable: Any) -> None:  # noqa: N802 - ReportLab API
        if not isinstance(flowable, Paragraph):
            return
        style_name = flowable.style.name
        if style_name in {"RPSectionHeading", "RPReferencesHeading"}:
            text = flowable.getPlainText()
            # Stable keys across multiBuild passes; changing keys prevent TOC convergence.
            import hashlib

            key = "heading-" + hashlib.md5(text.encode("utf-8")).hexdigest()[:12]
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=0, closed=False)
            self.notify("TOCEntry", (0, text, self.page, key))


def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "RPKicker", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=9, leading=12,
            textColor=ACCENT, spaceAfter=14, tracking=1.6,
        ),
        "title": ParagraphStyle(
            "RPTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=27, leading=33,
            textColor=INK, alignment=TA_LEFT, spaceAfter=14,
        ),
        "subtitle": ParagraphStyle(
            "RPSubtitle", parent=base["Normal"], fontName="Helvetica", fontSize=12.5, leading=18.5,
            textColor=MUTED, spaceAfter=24,
        ),
        "toc_heading": ParagraphStyle(
            "RPTocHeading", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=18, leading=23,
            textColor=INK, spaceAfter=16,
        ),
        "toc_entry": ParagraphStyle(
            "RPTocEntry", parent=base["Normal"], fontName="Helvetica", fontSize=10.5, leading=17,
            textColor=BODY, leftIndent=0, firstLineIndent=0, spaceAfter=2,
        ),
        "section": ParagraphStyle(
            "RPSectionHeading", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15.5,
            leading=20, textColor=INK, spaceBefore=16, spaceAfter=9, keepWithNext=1,
        ),
        "references": ParagraphStyle(
            "RPReferencesHeading", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15.5,
            leading=20, textColor=INK, spaceBefore=18, spaceAfter=9, keepWithNext=1,
        ),
        "body": ParagraphStyle(
            "RPBody", parent=base["Normal"], fontName="Helvetica", fontSize=10.3, leading=15.6,
            textColor=BODY, alignment=TA_JUSTIFY, spaceAfter=8,
        ),
        "bullet": ParagraphStyle(
            "RPBullet", parent=base["Normal"], fontName="Helvetica", fontSize=10.3, leading=15.2,
            textColor=BODY, leftIndent=17, bulletIndent=4, spaceAfter=5,
        ),
        "reference": ParagraphStyle(
            "RPReference", parent=base["Normal"], fontName="Helvetica", fontSize=9.3, leading=13.2,
            textColor=BODY, leftIndent=20, firstLineIndent=-20, spaceAfter=6,
        ),
        "note": ParagraphStyle(
            "RPNote", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=9, leading=12.5,
            textColor=MUTED, spaceAfter=8,
        ),
        "meta_label": ParagraphStyle(
            "RPMetaLabel", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8.2, leading=11,
            textColor=MUTED,
        ),
        "meta_value": ParagraphStyle(
            "RPMetaValue", parent=base["Normal"], fontName="Helvetica", fontSize=10, leading=13.5,
            textColor=INK,
        ),
    }


def build_pdf(context: ExportContext) -> bytes:
    report = context.report
    if not report.sections:
        raise ExportError("The report has no sections to export.")
    buffer = BytesIO()
    doc = _ReportPdfTemplate(buffer, title=report.title, footer_title=report.title)
    styles = _pdf_styles()
    story: list[Any] = []

    # ---------------- Title page ----------------
    story.append(Spacer(1, 1.05 * inch))
    story.append(Paragraph("RESEARCHPILOT · RESEARCH REPORT", styles["kicker"]))
    story.append(Paragraph(_pdf_markup(report.title), styles["title"]))
    if report.subtitle:
        story.append(Paragraph(_pdf_markup(report.subtitle), styles["subtitle"]))

    meta_rows = [
        [Paragraph("RESEARCH TOPIC", styles["meta_label"]), Paragraph(_pdf_markup(context.topic or report.title), styles["meta_value"])],
        [Paragraph("REPORT TYPE", styles["meta_label"]), Paragraph(_pdf_markup(context.report_type.capitalize()), styles["meta_value"])],
        [Paragraph("PREPARED FOR", styles["meta_label"]), Paragraph(_pdf_markup(context.target_audience or "General audience"), styles["meta_value"])],
        [Paragraph("GENERATED", styles["meta_label"]), Paragraph(_pdf_markup((context.generated_at or report.created_at)[:10]), styles["meta_value"])],
        [
            Paragraph("SOURCES CITED", styles["meta_label"]),
            Paragraph(f"{len(context.references)} accepted source{'s' if len(context.references) != 1 else ''} · {report.word_count:,} words", styles["meta_value"]),
        ],
    ]
    meta_table = Table(meta_rows, colWidths=[1.35 * inch, 4.65 * inch], hAlign="LEFT")
    meta_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 0.8, ACCENT),
                ("LINEBELOW", (0, -1), (-1, -1), 0.5, RULE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(PageBreak())

    # ---------------- Table of contents ----------------
    story.append(Paragraph("Table of Contents", styles["toc_heading"]))
    toc = TableOfContents()
    toc.levelStyles = [styles["toc_entry"]]
    toc.dotsMinLevel = 0
    toc.rightColumnWidth = 34
    story.append(toc)
    story.append(PageBreak())

    # ---------------- Body sections ----------------
    for index, section in enumerate(report.sections, start=1):
        heading = f"{index}. {section.title}"
        story.append(Paragraph(_pdf_markup(heading), styles["section"]))
        for paragraph in section.content:
            story.append(Paragraph(_pdf_markup(paragraph), styles["body"]))
        for bullet in section.bullets or []:
            story.append(Paragraph(_pdf_markup(bullet), styles["bullet"], bulletText="•"))
        story.append(Spacer(1, 4))

    # ---------------- References ----------------
    story.append(Paragraph("References", styles["references"]))
    story.append(
        Paragraph(
            "Numbering matches the inline citations in this report. Only sources accepted during the platform's automated screening are listed.",
            styles["note"],
        )
    )
    if not context.references:
        story.append(Paragraph("No references were recorded for this report.", styles["body"]))
    for index, reference in enumerate(context.references, start=1):
        line = escape(_reference_line(index, reference))
        url = str(reference.get("url") or "").strip()
        if url.startswith("http"):
            safe_url = escape(url, {'"': "&quot;"})
            line = line.replace(escape(url), f'<link href="{safe_url}" color="#4338ca">{escape(url)}</link>')
        story.append(Paragraph(line, styles["reference"]))

    try:
        doc.multiBuild(story, canvasmaker=_NumberedCanvas)
    except Exception as exc:  # noqa: BLE001 - wrapped as a domain error
        raise ExportError(f"Could not build the PDF export: {exc}") from exc
    data = buffer.getvalue()
    if not data.startswith(b"%PDF"):
        raise ExportError("The PDF export did not produce a valid document.")
    return data


# ----------------------------------------------------------------------
# DOCX
# ----------------------------------------------------------------------
def _set_run_font(run: Any, *, size: float | None = None, bold: bool | None = None, color: RGBColor | None = None, italic: bool | None = None) -> None:
    run.font.name = "Calibri"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), "Calibri")
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def _add_markdown_runs(paragraph: Any, text: str, *, size: float = 10.5, color: RGBColor | None = None) -> None:
    cleaned = export_text(text or "")
    for part in _BOLD_RE.split(cleaned):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = paragraph.add_run(part[2:-2])
            _set_run_font(run, size=size, bold=True, color=color)
        else:
            run = paragraph.add_run(part)
            _set_run_font(run, size=size, color=color)


def _shade_cell(cell: Any, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), hex_fill)
    tc_pr.append(shading)


def _add_page_number_footer(doc: Any) -> None:
    section = doc.sections[0]
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    def _field(instr: str) -> None:
        run = paragraph.add_run()
        begin = OxmlElement("w:fldChar")
        begin.set(qn("w:fldCharType"), "begin")
        instr_el = OxmlElement("w:instrText")
        instr_el.set(qn("xml:space"), "preserve")
        instr_el.text = instr
        separate = OxmlElement("w:fldChar")
        separate.set(qn("w:fldCharType"), "separate")
        text_el = OxmlElement("w:t")
        text_el.text = "1"
        end = OxmlElement("w:fldChar")
        end.set(qn("w:fldCharType"), "end")
        run._r.append(begin)
        run._r.append(instr_el)
        run._r.append(separate)
        run._r.append(text_el)
        run._r.append(end)

    prefix = paragraph.add_run("ResearchPilot · Page ")
    _set_run_font(prefix, size=8.5, color=RGBColor(0x71, 0x71, 0x7A))
    _field("PAGE")
    middle = paragraph.add_run(" of ")
    _set_run_font(middle, size=8.5, color=RGBColor(0x71, 0x71, 0x7A))
    _field("NUMPAGES")


def build_docx(context: ExportContext) -> bytes:
    report = context.report
    if not report.sections:
        raise ExportError("The report has no sections to export.")
    try:
        doc = Document()
        section = doc.sections[0]
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)

        normal = doc.styles["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(10.5)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.15

        for style_name, size, color in (
            ("Heading 1", 15.5, RGBColor(0x18, 0x18, 0x1B)),
            ("Heading 2", 12.5, RGBColor(0x18, 0x18, 0x1B)),
        ):
            style = doc.styles[style_name]
            style.font.name = "Calibri"
            style.font.size = Pt(size)
            style.font.bold = True
            style.font.color.rgb = color
            style.paragraph_format.space_before = Pt(14)
            style.paragraph_format.space_after = Pt(6)

        props = doc.core_properties
        props.title = report.title
        props.subject = context.topic or report.title
        props.author = "ResearchPilot"
        props.comments = "Generated by ResearchPilot from screened web sources and validated research findings."

        # ---------------- Title block ----------------
        kicker = doc.add_paragraph()
        krun = kicker.add_run("RESEARCHPILOT · RESEARCH REPORT")
        _set_run_font(krun, size=8.5, bold=True, color=RGBColor(0x43, 0x38, 0xCA))

        title_paragraph = doc.add_paragraph()
        title_paragraph.paragraph_format.space_after = Pt(6)
        trun = title_paragraph.add_run(report.title)
        _set_run_font(trun, size=24, bold=True, color=RGBColor(0x18, 0x18, 0x1B))

        if report.subtitle:
            subtitle = doc.add_paragraph()
            subtitle.paragraph_format.space_after = Pt(14)
            srun = subtitle.add_run(report.subtitle)
            _set_run_font(srun, size=11.5, color=RGBColor(0x52, 0x52, 0x5B))

        # Metadata table
        meta_rows = [
            ("Research topic", context.topic or report.title),
            ("Report type", context.report_type.capitalize()),
            ("Prepared for", context.target_audience or "General audience"),
            ("Generated", (context.generated_at or report.created_at)[:10]),
            ("References", f"{len(context.references)} accepted sources"),
            ("Length", f"{report.word_count:,} words · about {report.reading_time_minutes} min read"),
        ]
        table = doc.add_table(rows=len(meta_rows), cols=2)
        table.style = "Table Grid"
        table.autofit = False
        for row_index, (label, value) in enumerate(meta_rows):
            label_cell, value_cell = table.rows[row_index].cells
            label_cell.width = Inches(1.55)
            value_cell.width = Inches(5.0)
            _shade_cell(label_cell, "F4F4F5")
            label_paragraph = label_cell.paragraphs[0]
            label_paragraph.paragraph_format.space_after = Pt(0)
            lrun = label_paragraph.add_run(label.upper())
            _set_run_font(lrun, size=8, bold=True, color=RGBColor(0x52, 0x52, 0x5B))
            value_paragraph = value_cell.paragraphs[0]
            value_paragraph.paragraph_format.space_after = Pt(0)
            vrun = value_paragraph.add_run(value)
            _set_run_font(vrun, size=9.5, color=RGBColor(0x27, 0x27, 0x2A))

        # Contents outline
        doc.add_heading("Contents", level=2)
        for index, sec in enumerate(report.sections, start=1):
            item = doc.add_paragraph()
            item.paragraph_format.space_after = Pt(2)
            item.paragraph_format.left_indent = Inches(0.15)
            irun = item.add_run(f"{index}. {sec.title}")
            _set_run_font(irun, size=10, color=RGBColor(0x27, 0x27, 0x2A))
        ref_item = doc.add_paragraph()
        ref_item.paragraph_format.space_after = Pt(2)
        ref_item.paragraph_format.left_indent = Inches(0.15)
        rr = ref_item.add_run(f"{len(report.sections) + 1}. References")
        _set_run_font(rr, size=10, color=RGBColor(0x27, 0x27, 0x2A))

        # ---------------- Sections ----------------
        for index, sec in enumerate(report.sections, start=1):
            doc.add_heading(f"{index}. {sec.title}", level=1)
            for paragraph_text in sec.content:
                paragraph = doc.add_paragraph()
                paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                paragraph.paragraph_format.space_after = Pt(7)
                _add_markdown_runs(paragraph, paragraph_text, size=10.5, color=RGBColor(0x27, 0x27, 0x2A))
            for bullet in sec.bullets or []:
                paragraph = doc.add_paragraph(style="List Bullet")
                paragraph.paragraph_format.space_after = Pt(3)
                _add_markdown_runs(paragraph, bullet, size=10.5, color=RGBColor(0x27, 0x27, 0x2A))

        # ---------------- References ----------------
        doc.add_heading("References", level=1)
        note = doc.add_paragraph()
        note_italic = note.add_run(
            "Numbering matches the inline citations in this report. Only sources accepted during the platform's automated screening are listed."
        )
        _set_run_font(note_italic, size=9, italic=True, color=RGBColor(0x71, 0x71, 0x7A))
        if not context.references:
            empty = doc.add_paragraph()
            erun = empty.add_run("No references were recorded for this report.")
            _set_run_font(erun, size=10.5)
        for index, reference in enumerate(context.references, start=1):
            paragraph = doc.add_paragraph()
            paragraph.paragraph_format.left_indent = Inches(0.3)
            paragraph.paragraph_format.first_line_indent = Inches(-0.3)
            paragraph.paragraph_format.space_after = Pt(5)
            line = _reference_line(index, reference)
            url = str(reference.get("url") or "").strip()
            if url and url in line:
                before, after = line.split(url, 1)
                _add_markdown_runs(paragraph, before, size=9.3, color=RGBColor(0x27, 0x27, 0x2A))
                run = paragraph.add_run(url)
                _set_run_font(run, size=9.3, color=RGBColor(0x43, 0x38, 0xCA))
                if after:
                    _add_markdown_runs(paragraph, after, size=9.3, color=RGBColor(0x27, 0x27, 0x2A))
            else:
                _add_markdown_runs(paragraph, line, size=9.3, color=RGBColor(0x27, 0x27, 0x2A))

        _add_page_number_footer(doc)
        buffer = BytesIO()
        doc.save(buffer)
        data = buffer.getvalue()
        if not data.startswith(b"PK"):
            raise ExportError("The DOCX export did not produce a valid document.")
        return data
    except ExportError:
        raise
    except Exception as exc:  # noqa: BLE001 - wrapped as a domain error
        raise ExportError(f"Could not build the DOCX export: {exc}") from exc
