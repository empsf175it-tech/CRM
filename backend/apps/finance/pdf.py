import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def generate_invoice_pdf(invoice) -> bytes:
    """Render an enterprise-grade PDF invoice using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InvoiceTitle", parent=styles["Heading1"], fontSize=22, textColor=colors.HexColor("#1e1b4b"), spaceAfter=4
    )
    muted_style = ParagraphStyle(
        "Muted", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#64748b")
    )
    bold_style = ParagraphStyle(
        "BoldLabel", parent=styles["Normal"], fontSize=10, leading=14
    )

    elements = []
    company = invoice.company
    customer = invoice.customer

    # Header block
    header_data = [
        [
            Paragraph(f"<b>{company.name}</b>", title_style),
            Paragraph(f"<b>INVOICE</b><br/>{invoice.invoice_number}", ParagraphStyle("Right", parent=styles["Heading2"], alignment=2, textColor=colors.HexColor("#4f46e5"))),
        ],
        [
            Paragraph(
                f"{company.address_line1}<br/>{company.city} {company.state} {company.country}<br/>{company.email} | {company.phone}<br/>Tax ID: {company.tax_id or 'N/A'}",
                muted_style,
            ),
            Paragraph(
                f"<b>Status:</b> {invoice.get_status_display()}<br/><b>Issue Date:</b> {invoice.issue_date}<br/><b>Due Date:</b> {invoice.due_date}<br/><b>Currency:</b> {invoice.currency}",
                ParagraphStyle("RightInfo", parent=styles["Normal"], alignment=2, fontSize=9),
            ),
        ],
    ]
    header_table = Table(header_data, colWidths=[3.8 * inch, 3.3 * inch])
    header_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elements.append(header_table)
    elements.append(Spacer(1, 0.3 * inch))

    # Bill To
    elements.append(Paragraph("<b>BILL TO</b>", muted_style))
    elements.append(
        Paragraph(
            f"<b>{customer.name}</b><br/>{customer.address}<br/>{customer.city} {customer.country}<br/>{customer.email} | {customer.phone}",
            bold_style,
        )
    )
    elements.append(Spacer(1, 0.25 * inch))

    # Line Items Table
    rows = [["Description", "Qty", "Unit Price", "Tax %", "Line Total"]]
    for item in invoice.items.all():
        rows.append([
            item.description,
            f"{item.quantity:,.2f}",
            f"{invoice.currency} {item.unit_price:,.2f}",
            f"{item.tax_rate:,.2f}%",
            f"{invoice.currency} {item.line_total:,.2f}",
        ])
    if len(rows) == 1:
        rows.append(["CRM Services", "1.00", f"{invoice.currency} {invoice.subtotal:,.2f}", f"{invoice.tax_rate}%", f"{invoice.currency} {invoice.subtotal:,.2f}"])

    item_table = Table(rows, colWidths=[3.2 * inch, 0.7 * inch, 1.15 * inch, 0.8 * inch, 1.25 * inch])
    item_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e1b4b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 1), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 6),
        ])
    )
    elements.append(item_table)
    elements.append(Spacer(1, 0.25 * inch))

    # Totals summary
    totals_rows = [
        ["", "Subtotal:", f"{invoice.currency} {invoice.subtotal:,.2f}"],
        ["", "Discount:", f"-{invoice.currency} {invoice.discount_amount:,.2f}"],
        ["", f"Tax ({invoice.tax_rate}%):", f"{invoice.currency} {invoice.tax_amount:,.2f}"],
        ["", "Total Amount:", f"{invoice.currency} {invoice.total_amount:,.2f}"],
        ["", "Amount Paid:", f"{invoice.currency} {invoice.amount_paid:,.2f}"],
        ["", "Balance Due:", f"{invoice.currency} {invoice.balance_due:,.2f}"],
    ]
    totals_table = Table(totals_rows, colWidths=[4.1 * inch, 1.5 * inch, 1.5 * inch])
    totals_table.setStyle(
        TableStyle([
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("FONTNAME", (1, 3), (-1, 3), "Helvetica-Bold"),
            ("FONTNAME", (1, 5), (-1, 5), "Helvetica-Bold"),
            ("TEXTCOLOR", (1, 5), (-1, 5), colors.HexColor("#4f46e5")),
            ("LINEABOVE", (1, 3), (-1, 3), 1, colors.HexColor("#94a3b8")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    elements.append(totals_table)
    elements.append(Spacer(1, 0.3 * inch))

    if invoice.notes:
        elements.append(Paragraph(f"<b>Notes:</b> {invoice.notes}", muted_style))
        elements.append(Spacer(1, 0.1 * inch))
    if invoice.terms:
        elements.append(Paragraph(f"<b>Terms:</b> {invoice.terms}", muted_style))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
