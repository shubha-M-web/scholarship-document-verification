"""
Test Document Generator.
Generates realistic sample documents (PDFs and images) for end-to-end testing of:
- Marks cards (valid, low marks, mismatched USN, mismatched academic year)
- Income certificates (valid, expired, income exceeded)
- Aadhaar cards (valid matching last 4, mismatched last 4)
- Bonafide & College Admission certificates
- Name mismatch certificates
- Unreadable documents
"""
import os
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from PIL import Image, ImageDraw, ImageFont
from config import Config

SAMPLE_DIR = Config.SAMPLE_FOLDER

def ensure_samples_dir():
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

def generate_valid_marks_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "valid_marks_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], alignment=1, fontSize=16, spaceAfter=8)
    sub_style = ParagraphStyle('SubStyle', parent=styles['Normal'], alignment=1, fontSize=10, textColor=colors.gray, spaceAfter=14)
    story.append(Paragraph("VISVESVARAYA TECHNOLOGICAL UNIVERSITY, BELAGAVI", title_style))
    story.append(Paragraph("GRADE SHEET / STATEMENT OF MARKS - B.E. EXAMINATION", sub_style))

    info_data = [
        ["College Name:", "R V College of Engineering, Bengaluru", "Academic Year:", "2024-2025"],
        ["Candidate Name:", "Rahul Sharma", "Semester:", "Semester 5"],
        ["Register No. / USN:", "1RV22CS088", "Branch:", "Computer Science and Engineering"]
    ]
    t1 = Table(info_data, colWidths=[120, 180, 100, 140])
    t1.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('TEXTCOLOR', (0,0), (0,-1), colors.navy),
        ('TEXTCOLOR', (2,0), (2,-1), colors.navy),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(t1)
    story.append(Spacer(1, 14))

    table_data = [
        ["Subject Code", "Subject Name", "Credits", "Grade", "Grade Points", "Result"],
        ["21CS51", "Automata Theory and Compiler Design", "3", "A+", "9", "PASS"],
        ["21CS52", "Computer Networks", "4", "A", "8", "PASS"],
        ["21CS53", "Database Management Systems", "4", "O", "10", "PASS"],
        ["21CS54", "Artificial Intelligence and Machine Learning", "3", "A+", "9", "PASS"],
        ["21CSL55", "DBMS Laboratory", "1.5", "O", "10", "PASS"],
    ]
    t2 = Table(table_data, colWidths=[80, 240, 50, 50, 70, 50])
    t2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('ALIGN', (1,1), (1,-1), 'LEFT'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8f9fa')])
    ]))
    story.append(t2)
    story.append(Spacer(1, 14))

    summary_data = [
        ["Semester SGPA:", "8.65", "Cumulative CGPA:", "8.50"],
        ["Total Marks Obtained:", "525 / 650", "Percentage:", "80.75%"],
        ["Final Result:", "FIRST CLASS WITH DISTINCTION", "Controller of Examinations:", "VTU Registrar (Evaluation)"]
    ]
    t3 = Table(summary_data, colWidths=[130, 140, 130, 140])
    t3.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#2c3e50')),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#eef2f7')),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t3)
    doc.build(story)
    return str(filepath)

def generate_mismatched_usn_marks_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "mismatched_usn_marks_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("GRADE SHEET / STATEMENT OF MARKS", styles['Heading1']),
        Paragraph("College: R V College of Engineering | Academic Year: 2024-2025", styles['Normal']),
        Paragraph("Candidate Name: Rahul Sharma", styles['Normal']),
        Paragraph("Register No / USN: 1MS20EC099", styles['Heading2']),
        Paragraph("CGPA: 8.50 | Percentage: 80.75% | Result: PASS", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_mismatched_year_marks_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "mismatched_year_marks_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("STATEMENT OF MARKS - PREVIOUS EXAMINATION", styles['Heading1']),
        Paragraph("College: R V College of Engineering", styles['Normal']),
        Paragraph("Candidate Name: Rahul Sharma", styles['Normal']),
        Paragraph("USN: 1RV22CS088", styles['Normal']),
        Paragraph("Academic Year: 2020-2021", styles['Heading2']),
        Paragraph("CGPA: 8.50 | Result: PASS", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_low_marks_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "low_marks_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("STATEMENT OF MARKS", styles['Heading1']),
        Paragraph("Candidate Name: Rahul Sharma | USN: 1RV22CS088", styles['Normal']),
        Paragraph("Academic Year: 2024-2025", styles['Normal']),
        Paragraph("CGPA: 4.20", styles['Heading2']),
        Paragraph("Percentage: 42.00% | Result: PASS", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_valid_income_certificate(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "valid_income_cert.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("GOVERNMENT OF KARNATAKA - REVENUE DEPARTMENT", ParagraphStyle('H1', parent=styles['Heading1'], alignment=1)),
        Paragraph("TALUK OFFICE: BENGALURU SOUTH | RD NUMBER: RD00384729104", ParagraphStyle('Sub', parent=styles['Normal'], alignment=1)),
        Spacer(1, 15),
        Paragraph("ANNUAL INCOME CERTIFICATE", ParagraphStyle('H2', parent=styles['Heading2'], alignment=1, textColor=colors.navy)),
        Spacer(1, 10),
        Paragraph("This is to certify that Sri / Smt <b>Rahul Sharma</b>, son of Sri Ramesh Sharma, residing at #42, 3rd Cross, Malleshwaram, Bengaluru, Karnataka, has an annual family income as determined by revenue enquiry.", styles['Normal']),
        Spacer(1, 12),
        Paragraph("<b>Gross Annual Family Income:</b> Rs. 1,80,000/- (Rupees One Lakh Eighty Thousand Only)", styles['Heading3']),
        Spacer(1, 10),
        Paragraph("Date of Issue: 10/01/2026", styles['Normal']),
        Paragraph("Valid up to: 10/01/2031 (Valid for 5 years from date of issue as per Karnataka Revenue rules)", styles['Normal']),
        Spacer(1, 15),
        Paragraph("Digitally Signed by Tahsildar, Bengaluru South", ParagraphStyle('Sign', parent=styles['Normal'], alignment=2))
    ]
    doc.build(story)
    return str(filepath)

def generate_expired_income_certificate(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "expired_income_cert.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("REVENUE DEPARTMENT - INCOME CERTIFICATE", styles['Heading1']),
        Paragraph("Certificate Number: RD00112233445", styles['Normal']),
        Paragraph("Applicant Name: Rahul Sharma", styles['Normal']),
        Paragraph("Annual Family Income: Rs. 1,80,000/-", styles['Normal']),
        Paragraph("Date of Issue: 01/01/2019", styles['Normal']),
        Paragraph("Valid up to: 01/01/2022", styles['Heading3']),
        Paragraph("Status: EXPIRED", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_exceeded_income_certificate(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "exceeded_income_cert.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("ANNUAL FAMILY INCOME CERTIFICATE", styles['Heading1']),
        Paragraph("Applicant Name: Rahul Sharma", styles['Normal']),
        Paragraph("Annual Family Income: Rs. 6,50,000/- (Rupees Six Lakh Fifty Thousand Only)", styles['Heading2']),
        Paragraph("Date of Issue: 10/01/2026", styles['Normal']),
        Paragraph("Valid up to: 10/01/2031", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_mismatched_name_certificate(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "mismatched_name_cert.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("ANNUAL INCOME CERTIFICATE", styles['Heading1']),
        Paragraph("Applicant Name: Vikramaditya Singh", styles['Heading2']),
        Paragraph("Annual Family Income: Rs. 1,50,000/-", styles['Normal']),
        Paragraph("Date of Issue: 10/01/2026 | Valid up to: 10/01/2031", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_valid_aadhaar_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "valid_aadhaar_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("UNIQUE IDENTIFICATION AUTHORITY OF INDIA (UIDAI)", ParagraphStyle('H1', parent=styles['Heading1'], alignment=1)),
        Paragraph("Government of India / Mera Aadhaar, Meri Pehchan", ParagraphStyle('Sub', parent=styles['Normal'], alignment=1)),
        Spacer(1, 15),
        Paragraph("To: Rahul Sharma", styles['Heading2']),
        Paragraph("DOB: 15/05/2004", styles['Normal']),
        Paragraph("Gender: Male", styles['Normal']),
        Paragraph("Address: #42, 3rd Cross, Malleshwaram, Bengaluru Urban, Karnataka 560003", styles['Normal']),
        Spacer(1, 15),
        Paragraph("Aadhaar Number: <b>XXXX XXXX 4321</b>", ParagraphStyle('Aadhaar', parent=styles['Heading2'], alignment=1, textColor=colors.HexColor('#b33939')))
    ]
    doc.build(story)
    return str(filepath)

def generate_mismatched_aadhaar_card(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "mismatched_aadhaar_card.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("UNIQUE IDENTIFICATION AUTHORITY OF INDIA", styles['Heading1']),
        Paragraph("Name: Rahul Sharma", styles['Normal']),
        Paragraph("DOB: 15/05/2004", styles['Normal']),
        Paragraph("Aadhaar Number: XXXX XXXX 9999", styles['Heading2'])
    ]
    doc.build(story)
    return str(filepath)

def generate_valid_bonafide_certificate(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "valid_bonafide_cert.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("R V COLLEGE OF ENGINEERING, BENGALURU", ParagraphStyle('H1', parent=styles['Heading1'], alignment=1)),
        Paragraph("STUDY & BONAFIDE CERTIFICATE", ParagraphStyle('H2', parent=styles['Heading2'], alignment=1, textColor=colors.navy)),
        Spacer(1, 15),
        Paragraph("This is to certify that <b>Rahul Sharma</b>, bearing USN: <b>1RV22CS088</b> is a bonafide student of this institution studying in Bachelor of Engineering, Computer Science and Engineering, during the academic year <b>2024-2025</b>.", styles['Normal']),
        Spacer(1, 15),
        Paragraph("Issue Date: 12/08/2024", styles['Normal']),
        Paragraph("Signed by Principal, RV College of Engineering", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_valid_college_admission(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "valid_college_admission.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("R V COLLEGE OF ENGINEERING", ParagraphStyle('H1', parent=styles['Heading1'], alignment=1)),
        Paragraph("COLLEGE ADMISSION RECEIPT / ALLOTMENT ORDER", ParagraphStyle('H2', parent=styles['Heading2'], alignment=1)),
        Spacer(1, 15),
        Paragraph("Student Name: Rahul Sharma", styles['Normal']),
        Paragraph("Admission No: 1RV22CS088", styles['Normal']),
        Paragraph("Course: Computer Science and Engineering", styles['Normal']),
        Paragraph("Academic Year: 2024-2025", styles['Normal']),
        Paragraph("Total Fee Paid: Rs. 85,000/- | Status: Confirmed Admission", styles['Normal'])
    ]
    doc.build(story)
    return str(filepath)

def generate_unreadable_document(filepath=None):
    if not filepath:
        filepath = SAMPLE_DIR / "unreadable_doc.pdf"
    doc = SimpleDocTemplate(str(filepath), pagesize=letter, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    story = [Spacer(1, 10)]
    doc.build(story)
    return str(filepath)

def generate_all_sample_documents():
    ensure_samples_dir()
    print("Generating all test documents...")
    files = {
        "valid_marks_card": generate_valid_marks_card(),
        "mismatched_usn_marks_card": generate_mismatched_usn_marks_card(),
        "mismatched_year_marks_card": generate_mismatched_year_marks_card(),
        "low_marks_card": generate_low_marks_card(),
        "valid_income_cert": generate_valid_income_certificate(),
        "expired_income_cert": generate_expired_income_certificate(),
        "exceeded_income_cert": generate_exceeded_income_certificate(),
        "mismatched_name_cert": generate_mismatched_name_certificate(),
        "valid_aadhaar_card": generate_valid_aadhaar_card(),
        "mismatched_aadhaar_card": generate_mismatched_aadhaar_card(),
        "valid_bonafide_cert": generate_valid_bonafide_certificate(),
        "valid_college_admission": generate_valid_college_admission(),
        "unreadable_doc": generate_unreadable_document()
    }
    print(f"Generated {len(files)} test documents in {SAMPLE_DIR}")
    return files

if __name__ == "__main__":
    generate_all_sample_documents()
