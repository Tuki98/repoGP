import io
from datetime import datetime
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_excel_report(data, columns, sheet_name='Report'):
    output = io.BytesIO()
    df = pd.DataFrame(data, columns=columns)
    
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name=sheet_name, index=False)
        
        worksheet = writer.sheets[sheet_name]
        for idx, col in enumerate(df.columns):
            max_length = max(
                df[col].astype(str).map(len).max(),
                len(str(col))
            ) + 2
            worksheet.column_dimensions[chr(65 + idx)].width = min(max_length, 50)
    
    output.seek(0)
    return output.getvalue()


def generate_pdf_report(title, data, columns, filename=None):
    output = io.BytesIO()
    doc = SimpleDocTemplate(
        output,
        pagesize=landscape(letter),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30
    )
    
    elements = []
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=20
    )
    elements.append(Paragraph(title, title_style))
    
    date_style = ParagraphStyle(
        'DateStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_LEFT,
        spaceAfter=20
    )
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", date_style))
    elements.append(Spacer(1, 12))
    
    table_data = [columns]
    for row in data:
        table_data.append([str(cell) if cell is not None else '' for cell in row])
    
    col_widths = []
    available_width = 10 * inch
    col_count = len(columns)
    default_width = available_width / col_count
    col_widths = [default_width] * col_count
    
    table = Table(table_data, colWidths=col_widths)
    
    style = TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2c3e50')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#ecf0f1')]),
    ])
    table.setStyle(style)
    elements.append(table)
    
    doc.build(elements)
    output.seek(0)
    return output.getvalue()


def sales_to_dataframe(sales_orders):
    data = []
    for order in sales_orders:
        data.append({
            'Order Number': order.order_number,
            'Customer': order.customer_name,
            'Seller Location': order.seller_location,
            'Lot IDs': ', '.join(order.lot_ids) if order.lot_ids else '',
            'Total Pieces': order.total_pieces,
            'Total Amount': order.total_amount,
            'Third Party': 'Yes' if order.is_third_party else 'No',
            'Status': order.status,
            'Created At': order.created_at.strftime('%Y-%m-%d %H:%M') if order.created_at else ''
        })
    return pd.DataFrame(data)


def credits_to_dataframe(credits):
    data = []
    for credit in credits:
        data.append({
            'Credit Number': credit.credit_number,
            'Debtor Location': credit.debtor_location,
            'Creditor': credit.creditor_owned_by,
            'Amount': credit.amount,
            'Lot IDs': ', '.join(credit.lot_ids) if credit.lot_ids else '',
            'Status': credit.status,
            'Created At': credit.created_at.strftime('%Y-%m-%d %H:%M') if credit.created_at else ''
        })
    return pd.DataFrame(data)


def bundles_to_dataframe(bundles):
    data = []
    for bundle in bundles:
        data.append({
            'Lot ID': bundle.lot_id,
            'Owned By': bundle.owned_by,
            'Location': bundle.location,
            'Status': bundle.status,
            'Pieces': bundle.real_pieces,
            'Created At': bundle.created_at.strftime('%Y-%m-%d %H:%M') if bundle.created_at else ''
        })
    return pd.DataFrame(data)
