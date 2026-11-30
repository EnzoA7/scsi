"""CSV and PDF renderers for report data, including combined PDF output."""

import csv
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)


def csv_response(reports, filename):
    """Return one or more report tables as Excel-compatible UTF-8 CSV."""
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    for index, report in enumerate(reports):
        if len(reports) > 1:
            if index:
                writer.writerow([])
            writer.writerow([report['title']])
        writer.writerow(report['columns'])
        writer.writerows(report['rows'])
        if report['summary']:
            writer.writerow([])
            writer.writerow(['Resumo'])
            writer.writerows(report['summary'])
    return response


def _single_report_pdf(report, filter_labels):
    """Render a single report with a branded header, filters, and page footer."""
    output = BytesIO()
    page_size = landscape(A4)
    document = SimpleDocTemplate(
        output,
        pagesize=page_size,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=17 * mm,
        bottomMargin=16 * mm,
        title=report['title'],
        author='SCSI',
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Title'],
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        alignment=TA_LEFT,
        textColor=colors.HexColor('#1f2a44'),
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        'ReportMeta',
        parent=styles['Normal'],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor('#64748b'),
    )
    cell_style = ParagraphStyle(
        'ReportCell',
        parent=styles['BodyText'],
        fontName='Helvetica',
        fontSize=7,
        leading=9,
        wordWrap='CJK',
    )
    header_style = ParagraphStyle(
        'ReportHeader',
        parent=cell_style,
        fontName='Helvetica-Bold',
        textColor=colors.white,
    )
    story = [
        Paragraph('SCSI · Relatório de gestão', meta_style),
        Paragraph(escape(report['title']), title_style),
        Paragraph(
            'Filtros aplicados: ' + escape(' · '.join(filter_labels)),
            meta_style,
        ),
        Spacer(1, 5 * mm),
    ]
    table_data = [[Paragraph(escape(str(value)), header_style) for value in report['columns']]]
    table_data.extend([
        [Paragraph(escape(str(value)), cell_style) for value in row]
        for row in report['rows']
    ])
    available_width = page_size[0] - 28 * mm
    count_columns = max(len(report['columns']), 1)
    table = LongTable(
        table_data,
        repeatRows=1,
        colWidths=[available_width / count_columns] * count_columns,
        hAlign='LEFT',
    )
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3454d1')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [
            colors.white, colors.HexColor('#f5f7fb')
        ]),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#dce2ec')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(table)
    if report['summary']:
        story.extend([
            Spacer(1, 4 * mm),
            Paragraph('<b>Resumo</b>', styles['Heading3']),
            Paragraph(
                escape(' · '.join(
                    f'{label}: {value}' for label, value in report['summary']
                )),
                meta_style,
            ),
        ])
    if report.get('note'):
        story.extend([
            Spacer(1, 2 * mm),
            Paragraph(escape(report['note']), meta_style),
        ])

    def draw_footer(canvas, doc):
        """Stamp the brokerage-safe report footer and current page number."""
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor('#dce2ec'))
        canvas.line(14 * mm, 12 * mm, page_size[0] - 14 * mm, 12 * mm)
        canvas.setFont('Helvetica', 7)
        canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawString(14 * mm, 7 * mm, 'SCSI · Uso interno da corretora')
        canvas.drawRightString(page_size[0] - 14 * mm, 7 * mm, f'Página {doc.page}')
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    output.seek(0)
    return output


def pdf_response(reports, filter_labels, filename):
    """Return a report PDF, merging pages with PyPDF for combined exports."""
    writer = PdfWriter()
    for report in reports:
        reader = PdfReader(_single_report_pdf(report, filter_labels))
        writer.append(reader)
    output = BytesIO()
    writer.write(output)
    response = HttpResponse(output.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}.pdf"'
    return response
