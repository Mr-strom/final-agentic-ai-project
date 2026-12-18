"""Generate realistic PDF and DOCX sample college documents for RAG ingestion."""
from pathlib import Path
from docx import Document
from fpdf import FPDF


SAMPLE_DIR = Path(__file__).resolve().parent.parent / "data" / "sample_docs"


def build_examination_rules_pdf(out_path: Path) -> None:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Page 1
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.multi_cell(0, 8, "St. Xavier Institute of Technology - Examination Rules & Regulations", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, "Document ID: POL-EXAM-002 | Effective Date: 2025-01-10", ln=True)
    pdf.ln(4)

    p1_sections = [
        ("Section 1: Eligibility & Hall Tickets", [
            "1.1 Students must clear all semester tuition dues and obtain library and laboratory clearances before downloading the End-Semester Examination Hall Ticket from the ERP portal.",
            "1.2 Hall tickets are issued 7 days prior to the first examination date. Carrying a valid College Photo ID card alongside the printed Hall Ticket is mandatory inside the examination hall.",
            "1.3 Entry into the examination hall is strictly prohibited 15 minutes after the commencement of the exam.",
        ]),
        ("Section 2: Passing Criteria & Grading", [
            "2.1 Every theory course carries 40% Continuous Internal Evaluation (CIE) and 60% End-Semester Examination (ESE) weightage.",
            "2.2 A student must score at least 40% in the End-Semester Examination AND 40% combined aggregate to pass a theory course.",
            "2.3 Failed courses must be cleared via Supplementary Examinations held in June/July, subject to a supplementary exam registration fee of INR 1,000 per course.",
        ]),
    ]
    for heading, lines in p1_sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, heading, ln=True)
        pdf.set_font("Helvetica", "", 10)
        for line in lines:
            pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        pdf.ln(3)

    # Page 2
    pdf.add_page()
    p2_sections = [
        ("Section 3: Re-evaluation & Answer Script Inspection", [
            "3.1 Students dissatisfied with End-Semester Examination marks may apply for photocopy of answer scripts within 5 working days of result publication for INR 300 per course.",
            "3.2 Formal re-evaluation applications must be submitted within 10 working days of result declaration with a fee of INR 750 per paper.",
            "3.3 If marks change by 5 or more after re-evaluation, the revised score is updated on the transcript and 50% of the re-evaluation fee is refunded.",
        ]),
        ("Section 4: Unfair Means & Disciplinary Action", [
            "4.1 Possession of unauthorized notes, smartwatches, or mobile phones inside the examination hall constitutes Unfair Means (UFM).",
            "4.2 UFM cases are referred immediately to the Examination Disciplinary Committee; results for that semester are withheld pending hearing.",
        ]),
    ]
    for heading, lines in p2_sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, heading, ln=True)
        pdf.set_font("Helvetica", "", 10)
        for line in lines:
            pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(1)
        pdf.ln(3)

    pdf.output(str(out_path))


def build_fee_circulars_docx(out_path: Path) -> None:
    doc = Document()
    doc.add_heading("St. Xavier Institute of Technology - Fee & Financial Aid Circulars", level=1)
    doc.add_paragraph("Document ID: CIR-FIN-2025-04 | Issue Date: 2025-02-01 | Issued By: Finance & Accounts Office")

    doc.add_heading("Section 1: Semester Tuition Fee Schedule", level=2)
    doc.add_paragraph("1.1 B.Tech tuition fee is INR 85,000 per semester; M.Tech tuition fee is INR 65,000 per semester.")
    doc.add_paragraph("1.2 Standard payment deadline is July 15 for Odd Semester and January 10 for Even Semester via the online ERP payment gateway (UPI, NEFT, or NetBanking).")

    doc.add_heading("Section 2: Late Fee Penalties", level=2)
    doc.add_paragraph("2.1 Payments made up to 15 days past the deadline attract a flat late fee of INR 500.")
    doc.add_paragraph("2.2 Payments delayed by 16 to 30 days attract a late fee of INR 2,000. Beyond 30 days, ERP course registration is temporarily frozen until Finance clearance.")

    doc.add_heading("Section 3: Fee Waivers, Scholarships & Installments (Exceptional Cases)", level=2)
    doc.add_paragraph("3.1 Merit-cum-Means tuition fee waivers (25% or 50%) are available for students whose annual family income is below INR 4,50,000 and CGPA is at least 7.5.")
    doc.add_paragraph("3.2 Emergency fee installment plans or late-fee waiver requests are exceptional cases that cannot be auto-approved; they require staff review and approval by the Finance Officer with supporting income or hardship documentation (Form FIN-W1).")

    doc.save(str(out_path))


if __name__ == "__main__":
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    build_examination_rules_pdf(SAMPLE_DIR / "examination_rules.pdf")
    build_fee_circulars_docx(SAMPLE_DIR / "fee_circulars.docx")
    print(f"Generated PDF & DOCX in {SAMPLE_DIR}")

