import io
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import red, orange, blue, green

def generate_brief_pdf(brief: dict, analytics) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    
    styles = getSampleStyleSheet()
    title_style = styles['Heading1']
    h2_style = styles['Heading2']
    normal_style = styles['Normal']
    
    urgency_color = red if brief.get("urgency") == "CRITICAL" else orange if brief.get("urgency") == "HIGH" else blue
    
    urgency_style = ParagraphStyle(
        'Urgency',
        parent=styles['Heading2'],
        textColor=urgency_color
    )
    
    story = []
    
    # Header
    story.append(Paragraph("Regulatory Change Impact Brief", title_style))
    story.append(Paragraph(f"Source: {analytics.source} | Title: {analytics.title}", normal_style))
    story.append(Spacer(1, 12))
    
    # Urgency
    story.append(Paragraph(f"Urgency: {brief.get('urgency', 'MEDIUM')}", urgency_style))
    story.append(Paragraph(brief.get("urgency_rationale", ""), normal_style))
    story.append(Spacer(1, 12))
    
    # Summary
    story.append(Paragraph("Summary", h2_style))
    story.append(Paragraph(brief.get("summary", ""), normal_style))
    story.append(Spacer(1, 12))
    
    # Key Changes
    story.append(Paragraph("Key Changes", h2_style))
    bullet_items = [ListItem(Paragraph(kc, normal_style)) for kc in brief.get("key_changes", [])]
    if bullet_items:
        story.append(ListFlowable(bullet_items, bulletType='bullet'))
    story.append(Spacer(1, 12))
    
    # Action Required
    story.append(Paragraph("Required Actions", h2_style))
    act_items = [ListItem(Paragraph(act, normal_style)) for act in brief.get("actions_required", [])]
    if act_items:
        story.append(ListFlowable(act_items, bulletType='bullet'))
    story.append(Spacer(1, 12))
    
    # Metadata
    story.append(Paragraph("Metadata", h2_style))
    story.append(Paragraph(f"Affected Industries: {', '.join(brief.get('affected_industries', []))}", normal_style))
    story.append(Paragraph(f"Effective Date: {brief.get('effective_date', 'N/A')}", normal_style))
    
    story.append(Spacer(1, 24))
    story.append(Paragraph("Generated automatically by Regulatory Change Impact Analyzer System", styles['Italic']))
    
    doc.build(story)
    
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
