"""
PDF & Word (.DOCX) Question Paper Exporters for ExamForge.
"""
import io
import os
from collections import OrderedDict

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _group_sections(paper_questions):
    grouped = OrderedDict()
    for pq in paper_questions:
        grouped.setdefault(pq.section_name, []).append(pq)
    return grouped


def generate_paper_pdf(paper, paper_questions):
    """Generate a print-ready A4 PDF for the examination paper (and optional rubric)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=paper.title,
    )

    styles = getSampleStyleSheet()
    inst_style = ParagraphStyle(
        "InstTitle",
        parent=styles["Heading2"],
        alignment=1,
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=2,
    )
    dept_style = ParagraphStyle(
        "DeptTitle",
        parent=styles["Normal"],
        alignment=1,
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=4,
    )
    paper_title_style = ParagraphStyle(
        "PaperTitle",
        parent=styles["Heading1"],
        alignment=1,
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "MetaCenter",
        parent=styles["Normal"],
        alignment=1,
        fontSize=9.5,
        textColor=colors.HexColor("#334155"),
        spaceAfter=6,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    q_style = ParagraphStyle(
        "QuestionText",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#0f172a"),
    )
    opt_style = ParagraphStyle(
        "OptionText",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        leftIndent=16,
        textColor=colors.HexColor("#1e293b"),
    )
    small_style = ParagraphStyle(
        "SmallInfo",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )

    story = []

    # Institutional Header & Logo
    if paper.include_university_header:
        if paper.logo and os.path.exists(paper.logo.path):
            try:
                img = Image(paper.logo.path, width=18 * mm, height=18 * mm, kind="proportional")
                img.hAlign = "CENTER"
                story.append(img)
                story.append(Spacer(1, 3))
            except Exception:
                pass
        story.append(Paragraph((paper.institution or "GREENFIELD INSTITUTE OF TECHNOLOGY").upper(), inst_style))
        story.append(Paragraph(paper.department or "Department of Computer Science and Engineering", dept_style))

    story.append(Paragraph(paper.title or "Examination Question Paper", paper_title_style))
    if paper.subject:
        subj_line = f"{paper.subject.code} - {paper.subject.name}"
    elif paper.subject_code_custom and paper.subject_name_custom:
        subj_line = f"{paper.subject_code_custom} - {paper.subject_name_custom}"
    else:
        subj_line = paper.subject_name_custom or paper.subject_code_custom or "Academic Assessment"
    meta_text = (
        f"<b>{subj_line}</b> &nbsp;|&nbsp; Max Marks: <b>{paper.total_marks}</b> &nbsp;|&nbsp; "
        f"Duration: <b>{paper.duration_mins} Mins</b> &nbsp;|&nbsp; Passing: <b>{paper.passing_marks}</b> &nbsp;|&nbsp; "
        f"<b>{paper.set_label}</b>"
    )
    story.append(Paragraph(meta_text, meta_style))

    if paper.exam_date_shift or paper.academic_term:
        story.append(
            Paragraph(
                f"Term: {paper.academic_term} &nbsp;&nbsp; {paper.exam_date_shift}",
                meta_style,
            )
        )

    # Student metadata row
    student_tbl = Table(
        [["Student Name: ________________________", "Roll No.: _______________", "Date: ____________"]],
        colWidths=[76 * mm, 52 * mm, 46 * mm],
    )
    student_tbl.setStyle(
        TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#334155")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(student_tbl)
    story.append(HRFlowable(width="100%", thickness=1.2, color=colors.HexColor("#0f172a"), spaceAfter=8))

    # General Instructions box
    instr_lines = ["<b>General Instructions:</b>"] + [
        f"&bull; {line}" for line in paper.default_instructions()
    ]
    instr_tbl = Table([[Paragraph("<br/>".join(instr_lines), small_style)]], colWidths=[174 * mm])
    instr_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(instr_tbl)
    story.append(Spacer(1, 8))

    # Sections and Questions
    grouped = _group_sections(paper_questions)
    q_counter = 1
    for sec_name, q_list in grouped.items():
        sec_marks = sum(int(q.marks) for q in q_list)
        compulsory_n = sum(1 for q in q_list if q.is_compulsory)
        note = (
            f"(Attempt any {compulsory_n} of {len(q_list)} questions)"
            if compulsory_n < len(q_list)
            else f"(All {len(q_list)} questions compulsory)"
        )
        story.append(Paragraph(f"{sec_name} &mdash; {sec_marks} Marks <font size='9' color='#64748b'>{note}</font>", section_style))
        story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceAfter=6))

        for pq in q_list:
            q_row = Table(
                [
                    [
                        Paragraph(f"<b>Q{q_counter}.</b> {pq.text}", q_style),
                        Paragraph(f"<b>[{pq.marks}M]</b>", ParagraphStyle("M", parent=q_style, alignment=2)),
                    ]
                ],
                colWidths=[156 * mm, 18 * mm],
            )
            q_row.setStyle(
                TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ])
            )
            story.append(q_row)

            if pq.question_type == "MCQ" and pq.options:
                labels = ["A", "B", "C", "D"]
                for idx, opt in enumerate(pq.options[:4]):
                    lbl = labels[idx] if idx < len(labels) else str(idx + 1)
                    story.append(Paragraph(f"({lbl}) {opt}", opt_style))
            story.append(Spacer(1, 4))
            q_counter += 1

    # Optional Marking Scheme / Answer Key
    if paper.include_marking_scheme and paper_questions:
        story.append(PageBreak())
        story.append(Paragraph(f"MARKING SCHEME & ANSWER KEY ({paper.set_label})", paper_title_style))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#1e3a8a"), spaceAfter=8))
        for idx, pq in enumerate(paper_questions, start=1):
            ans = pq.correct_answer or "Refer to marking rubric."
            rubric = pq.marking_scheme or f"Full {pq.marks} marks for complete accurate response."
            story.append(
                Paragraph(
                    f"<b>Q{idx} [{pq.marks}M | {pq.bloom_level} | {pq.difficulty}]:</b> "
                    f"<b>Answer:</b> {ans}<br/><font color='#475569'><b>Rubric:</b> {rubric}</font>",
                    small_style,
                )
            )
            story.append(Spacer(1, 5))

    doc.build(story)
    buffer.seek(0)
    return buffer


def generate_paper_docx(paper, paper_questions):
    """Generate an editable Word (.docx) document for the examination paper."""
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    if paper.include_university_header:
        if paper.logo and os.path.exists(paper.logo.path):
            try:
                p_logo = doc.add_paragraph()
                p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_logo.add_run().add_picture(paper.logo.path, width=Inches(0.8))
            except Exception:
                pass
        p_inst = doc.add_paragraph()
        p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_inst = p_inst.add_run((paper.institution or "GREENFIELD INSTITUTE OF TECHNOLOGY").upper())
        r_inst.bold = True
        r_inst.font.size = Pt(13)

        p_dept = doc.add_paragraph()
        p_dept.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_dept = p_dept.add_run(paper.department or "Department of Computer Science and Engineering")
        r_dept.font.size = Pt(10)

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p_title.add_run(paper.title or "Examination Question Paper")
    r_title.bold = True
    r_title.font.size = Pt(15)
    r_title.font.color.rgb = RGBColor(30, 58, 138)

    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if paper.subject:
        subj_line = f"{paper.subject.code} - {paper.subject.name}"
    elif paper.subject_code_custom and paper.subject_name_custom:
        subj_line = f"{paper.subject_code_custom} - {paper.subject_name_custom}"
    else:
        subj_line = paper.subject_name_custom or paper.subject_code_custom or "Academic Assessment"
    r_meta = p_meta.add_run(
        f"{subj_line}  |  Max Marks: {paper.total_marks}  |  Duration: {paper.duration_mins} Mins  |  "
        f"Passing: {paper.passing_marks}  |  {paper.set_label}"
    )
    r_meta.font.size = Pt(9.5)

    p_stu = doc.add_paragraph("Student Name: ________________________    Roll No.: _______________    Date: ____________")
    p_stu.runs[0].font.size = Pt(9.5)

    p_inst_h = doc.add_paragraph()
    r_ih = p_inst_h.add_run("General Instructions:")
    r_ih.bold = True
    r_ih.font.size = Pt(10)
    for instr in paper.default_instructions():
        p_i = doc.add_paragraph(f"• {instr}")
        p_i.paragraph_format.space_after = Pt(2)
        p_i.runs[0].font.size = Pt(9.5)

    grouped = _group_sections(paper_questions)
    q_counter = 1
    for sec_name, q_list in grouped.items():
        sec_marks = sum(int(q.marks) for q in q_list)
        p_sec = doc.add_paragraph()
        p_sec.paragraph_format.space_before = Pt(10)
        r_sec = p_sec.add_run(f"{sec_name} ({sec_marks} Marks)")
        r_sec.bold = True
        r_sec.font.size = Pt(11.5)
        r_sec.font.color.rgb = RGBColor(30, 58, 138)

        for pq in q_list:
            p_q = doc.add_paragraph()
            p_q.paragraph_format.space_after = Pt(3)
            r_num = p_q.add_run(f"Q{q_counter}. ")
            r_num.bold = True
            p_q.add_run(f"{pq.text}   [{pq.marks} Marks]")
            if pq.question_type == "MCQ" and pq.options:
                labels = ["A", "B", "C", "D"]
                for idx, opt in enumerate(pq.options[:4]):
                    p_o = doc.add_paragraph(f"    ({labels[idx]}) {opt}")
                    p_o.paragraph_format.space_after = Pt(1)
                    p_o.runs[0].font.size = Pt(9.5)
            q_counter += 1

    if paper.include_marking_scheme and paper_questions:
        doc.add_page_break()
        p_ak = doc.add_paragraph()
        r_ak = p_ak.add_run(f"MARKING SCHEME & ANSWER KEY ({paper.set_label})")
        r_ak.bold = True
        r_ak.font.size = Pt(13)
        r_ak.font.color.rgb = RGBColor(30, 58, 138)
        for idx, pq in enumerate(paper_questions, start=1):
            p_item = doc.add_paragraph()
            p_item.add_run(f"Q{idx} [{pq.marks}M | {pq.bloom_level}]: ").bold = True
            p_item.add_run(f"Answer: {pq.correct_answer or 'See rubric.'} | Rubric: {pq.marking_scheme or 'Standard evaluation.'}")

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer
