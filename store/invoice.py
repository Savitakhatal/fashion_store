from textwrap import wrap


def _pdf_escape(text):
    """Escape characters for PDF literal strings using Latin-1 / WinAnsi safe text."""
    clean = (
        str(text)
        .replace('₹', 'Rs. ')
        .replace('—', '-')
        .replace('–', '-')
        .replace('×', 'x')
        .encode('latin-1', 'replace')
        .decode('latin-1')
    )
    return clean.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def build_order_invoice_pdf(order, contact_email='savitakhatl96@gmail.com', contact_phone='+91 9175018820'):
    """Generate a single-page PDF 1.4 invoice for a SAVIRA order."""
    commands = []

    def add_rect(x, y, w, h, fill_rgb=None, stroke_rgb=None, line_width=0.6):
        commands.append(f'{line_width:.2f} w')
        if fill_rgb is not None:
            commands.append(f'{fill_rgb[0]:.3f} {fill_rgb[1]:.3f} {fill_rgb[2]:.3f} rg')
        if stroke_rgb is not None:
            commands.append(f'{stroke_rgb[0]:.3f} {stroke_rgb[1]:.3f} {stroke_rgb[2]:.3f} RG')
        op = 'B' if (fill_rgb is not None and stroke_rgb is not None) else ('f' if fill_rgb is not None else 'S')
        commands.append(f'{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {op}')

    def add_line(x1, y1, x2, y2, rgb=(0.88, 0.85, 0.81), width=0.7):
        commands.append(f'{width:.2f} w {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} RG {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S')

    def add_text(x, y, text, size=10, bold=False, rgb=(0.14, 0.13, 0.12)):
        font = '/F2' if bold else '/F1'
        commands.append(
            f'BT {font} {size} Tf {rgb[0]:.3f} {rgb[1]:.3f} {rgb[2]:.3f} rg '
            f'1 0 0 1 {x:.2f} {y:.2f} Tm ({_pdf_escape(text)}) Tj ET'
        )

    # Top header band
    add_rect(0, 742, 612, 100, fill_rgb=(0.098, 0.094, 0.090))
    add_text(44, 792, 'SAVIRA', size=24, bold=True, rgb=(1.0, 1.0, 1.0))
    add_text(44, 772, 'STYLE THAT SPEAKS  |  TAX INVOICE & ORDER SUMMARY', size=9, rgb=(0.82, 0.78, 0.72))
    add_text(430, 796, f'INVOICE #SAV-INV-{order.pk}', size=10, bold=True, rgb=(1.0, 1.0, 1.0))
    add_text(430, 778, f'Order ID: #{order.pk}', size=9, rgb=(0.82, 0.78, 0.72))
    add_text(430, 764, f'Date: {order.ordered_date.strftime("%d %b %Y")}', size=9, rgb=(0.82, 0.78, 0.72))

    # Order metadata summary box
    add_rect(44, 658, 524, 64, fill_rgb=(0.97, 0.96, 0.94), stroke_rgb=(0.90, 0.88, 0.85))
    add_text(58, 704, 'ORDER STATUS', size=8, bold=True, rgb=(0.54, 0.45, 0.37))
    add_text(58, 687, order.display_status, size=11, bold=True)
    if order.tracking_number:
        add_text(58, 671, f'Tracking: {order.tracking_number}', size=8, rgb=(0.42, 0.40, 0.38))

    add_text(240, 704, 'PAYMENT METHOD', size=8, bold=True, rgb=(0.54, 0.45, 0.37))
    add_text(240, 687, order.payment_method or 'Recorded', size=11, bold=True)
    add_text(240, 671, f'Payment Status: {order.payment_status}', size=8, rgb=(0.42, 0.40, 0.38))

    add_text(430, 704, 'TOTAL AMOUNT', size=8, bold=True, rgb=(0.54, 0.45, 0.37))
    add_text(430, 685, f'Rs. {order.total_price:,.2f}', size=13, bold=True)
    add_text(430, 671, f'Customer: {order.user.get_full_name() or order.user.username}', size=8, rgb=(0.42, 0.40, 0.38))

    # Billing & Shipping Address blocks
    billing_lines = order.get_billing_lines() or ['On file with SAVIRA account']
    shipping_lines = order.get_shipping_lines() or ['On file with SAVIRA account']

    add_text(44, 632, 'BILLING ADDRESS', size=8, bold=True, rgb=(0.54, 0.45, 0.37))
    y_bill = 616
    for line in billing_lines[:5]:
        add_text(44, y_bill, line[:55], size=9, rgb=(0.22, 0.20, 0.19))
        y_bill -= 13

    add_text(318, 632, 'SHIPPING ADDRESS', size=8, bold=True, rgb=(0.54, 0.45, 0.37))
    y_ship = 616
    for line in shipping_lines[:5]:
        add_text(318, y_ship, line[:55], size=9, rgb=(0.22, 0.20, 0.19))
        y_ship -= 13

    # Items Table Header
    table_top = 532
    add_rect(44, table_top, 524, 24, fill_rgb=(0.95, 0.94, 0.91), stroke_rgb=(0.88, 0.85, 0.81))
    add_text(56, table_top + 8, 'ITEM', size=8, bold=True, rgb=(0.30, 0.28, 0.26))
    add_text(340, table_top + 8, 'UNIT PRICE', size=8, bold=True, rgb=(0.30, 0.28, 0.26))
    add_text(430, table_top + 8, 'QTY', size=8, bold=True, rgb=(0.30, 0.28, 0.26))
    add_text(490, table_top + 8, 'AMOUNT', size=8, bold=True, rgb=(0.30, 0.28, 0.26))

    y = table_top - 18
    items = list(order.orderitem_set.select_related('product'))
    for item in items:
        if y < 170:
            add_text(56, y, '... Additional items listed in your SAVIRA account order history.', size=9, rgb=(0.45, 0.42, 0.39))
            y -= 20
            break
        wrapped_name = wrap(item.product.name, width=42) or [item.product.name]
        add_text(56, y, wrapped_name[0], size=9, bold=True)
        add_text(340, y, f'Rs. {item.price_each:,.2f}', size=9)
        add_text(436, y, str(item.quantity), size=9)
        add_text(490, y, f'Rs. {item.line_total:,.2f}', size=9, bold=True)
        for extra_line in wrapped_name[1:3]:
            y -= 12
            add_text(56, y, extra_line, size=9, rgb=(0.35, 0.33, 0.30))
        y -= 10
        add_line(44, y, 568, y, rgb=(0.92, 0.90, 0.87), width=0.5)
        y -= 16

    # Totals summary
    totals_y = max(y - 8, 120)
    add_rect(340, totals_y - 54, 228, 68, fill_rgb=(0.98, 0.97, 0.95), stroke_rgb=(0.88, 0.85, 0.81))
    add_text(354, totals_y - 4, 'Subtotal', size=9, rgb=(0.42, 0.40, 0.38))
    add_text(485, totals_y - 4, f'Rs. {order.total_price:,.2f}', size=9)
    add_text(354, totals_y - 20, 'Shipping', size=9, rgb=(0.42, 0.40, 0.38))
    add_text(485, totals_y - 20, 'Complimentary', size=9)
    add_line(354, totals_y - 30, 554, totals_y - 30, rgb=(0.84, 0.80, 0.75), width=0.6)
    add_text(354, totals_y - 44, 'Grand Total', size=10, bold=True)
    add_text(485, totals_y - 44, f'Rs. {order.total_price:,.2f}', size=10, bold=True)

    # Footer
    add_line(44, 68, 568, 68, rgb=(0.88, 0.85, 0.81), width=0.6)
    add_text(44, 52, f'Thank you for shopping with SAVIRA. Questions? Email {contact_email} or call {contact_phone}.', size=8, rgb=(0.45, 0.42, 0.39))
    add_text(44, 39, 'Maharashtra, India  |  This is a computer-generated invoice from your SAVIRA account.', size=8, rgb=(0.56, 0.53, 0.49))

    stream_bytes = '\n'.join(commands).encode('latin-1')
    objects = [
        b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
        b'2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
        b'3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n',
        b'4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n',
        b'5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n',
        f'6 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n'.encode('latin-1') + stream_bytes + b'\nendstream\nendobj\n',
    ]

    pdf = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f'xref\n0 {len(objects) + 1}\n'.encode('latin-1'))
    pdf.extend(b'0000000000 65535 f \n')
    for offset in offsets[1:]:
        pdf.extend(f'{offset:010d} 00000 n \n'.encode('latin-1'))
    pdf.extend(
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n'.encode('latin-1')
    )
    return bytes(pdf)
