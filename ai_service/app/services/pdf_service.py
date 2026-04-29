import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from app.schemas.feedback import FeedbackResponse


BRAND_PRIMARY = HexColor("#1a73e8")
BRAND_DARK = HexColor("#1b1f23")
BRAND_LIGHT = HexColor("#f6f8fa")
BRAND_GREEN = HexColor("#2ea44f")
BRAND_RED = HexColor("#d73a49")
BRAND_ORANGE = HexColor("#e36209")
WHITE = HexColor("#ffffff")


def _recommendation_color(rec: str) -> HexColor:
    r = rec.lower().strip()
    if r == "hire":
        return BRAND_GREEN
    elif r == "reject":
        return BRAND_RED
    return BRAND_ORANGE


class PDFService:
    def generate_report(
        self,
        feedback: FeedbackResponse,
        candidate_name: str = "Candidate",
        transcript: str | None = None,
    ) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=20 * mm,
            bottomMargin=20 * mm,
        )

        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            "Title2", parent=styles["Title"],
            fontSize=22, textColor=BRAND_PRIMARY, spaceAfter=4 * mm,
        ))
        styles.add(ParagraphStyle(
            "Subtitle", parent=styles["Normal"],
            fontSize=11, textColor=BRAND_DARK, alignment=TA_CENTER, spaceAfter=8 * mm,
        ))
        styles.add(ParagraphStyle(
            "SectionHead", parent=styles["Heading2"],
            fontSize=13, textColor=BRAND_PRIMARY, spaceBefore=6 * mm, spaceAfter=3 * mm,
        ))
        styles.add(ParagraphStyle(
            "BulletItem", parent=styles["Normal"],
            fontSize=10, leftIndent=12, bulletIndent=4, spaceBefore=1 * mm,
        ))
        styles.add(ParagraphStyle(
            "Body", parent=styles["Normal"],
            fontSize=10, spaceAfter=2 * mm,
        ))

        elements = []

        elements.append(Paragraph("AI Interview Feedback Report", styles["Title2"]))
        elements.append(Paragraph(
            f"Candidate: {candidate_name} &nbsp;|&nbsp; "
            f"Date: {datetime.now().strftime('%B %d, %Y')}",
            styles["Subtitle"],
        ))
        elements.append(HRFlowable(width="100%", thickness=1, color=BRAND_PRIMARY))
        elements.append(Spacer(1, 4 * mm))

        elements.append(Paragraph("Performance Scores", styles["SectionHead"]))

        score_data = [
            ["Category", "Score", "Rating"],
            ["Technical", str(feedback.technical_score), self._rating_label(feedback.technical_score)],
            ["Problem-Solving & Coding", str(feedback.problem_solving_score), self._rating_label(feedback.problem_solving_score)],
            ["Communication", str(feedback.communication_score), self._rating_label(feedback.communication_score)],
            ["Confidence", str(feedback.confidence_score), self._rating_label(feedback.confidence_score)],
        ]
        score_table = Table(score_data, colWidths=[60 * mm, 30 * mm, 60 * mm])
        score_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ("BACKGROUND", (0, 1), (-1, -1), BRAND_LIGHT),
            ("GRID", (0, 0), (-1, -1), 0.5, BRAND_PRIMARY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(score_table)
        elements.append(Spacer(1, 4 * mm))

        rec_color = _recommendation_color(feedback.final_recommendation)
        rec_data = [["Final Recommendation", feedback.final_recommendation.upper()]]
        rec_table = Table(rec_data, colWidths=[80 * mm, 70 * mm])
        rec_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), BRAND_DARK),
            ("TEXTCOLOR", (0, 0), (0, 0), WHITE),
            ("BACKGROUND", (1, 0), (1, 0), rec_color),
            ("TEXTCOLOR", (1, 0), (1, 0), WHITE),
            ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 12),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        elements.append(rec_table)
        elements.append(Spacer(1, 4 * mm))

        elements.append(Paragraph("Performance Summary", styles["SectionHead"]))
        elements.append(Paragraph(feedback.description, styles["Body"]))
        elements.append(Spacer(1, 4 * mm))

        elements.append(Paragraph("Strengths", styles["SectionHead"]))
        for item in feedback.strengths:
            elements.append(Paragraph(f"• {item}", styles["BulletItem"]))

        elements.append(Paragraph("Weaknesses", styles["SectionHead"]))
        for item in feedback.weaknesses:
            elements.append(Paragraph(f"• {item}", styles["BulletItem"]))

        elements.append(Paragraph("Improvement Suggestions", styles["SectionHead"]))
        for item in feedback.improvement_suggestions:
            elements.append(Paragraph(f"• {item}", styles["BulletItem"]))

        if feedback.cleaned_interview:
            elements.append(Paragraph("Structured Interview Summary", styles["SectionHead"]))
            for topic in feedback.cleaned_interview:
                elements.append(Paragraph(f"<b>Topic: {topic.topic}</b>", styles["Body"]))
                elements.append(Paragraph(topic.summary, styles["Body"]))
                for point in topic.key_points:
                    elements.append(Paragraph(f"  - {point}", styles["BulletItem"]))
                elements.append(Spacer(1, 2 * mm))

        if transcript:
            elements.append(Paragraph("Full Interview Transcript", styles["SectionHead"]))
            for para in transcript.split("\n"):
                if para.strip():
                    elements.append(Paragraph(para.strip(), styles["Body"]))

        doc.build(elements)
        return buffer.getvalue()

    @staticmethod
    def _rating_label(score: int) -> str:
        if score >= 8:
            return "Excellent"
        elif score >= 6:
            return "Good"
        elif score >= 4:
            return "Average"
        return "Needs Improvement"
