"""Générateur de devis PDF professionnel avec fpdf2."""

from __future__ import annotations

import base64
import io
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from fpdf import FPDF


def _find_windows_fonts() -> tuple[str | None, str | None]:
    fonts_dir = Path(r"C:\Windows\Fonts")
    candidates = [
        ("segoeui.ttf", "segoeuib.ttf"),
        ("arial.ttf", "arialbd.ttf"),
        ("calibri.ttf", "calibrib.ttf"),
    ]
    for regular, bold in candidates:
        reg_path = fonts_dir / regular
        bold_path = fonts_dir / bold
        if reg_path.exists():
            return str(reg_path), str(bold_path if bold_path.exists() else reg_path)
    return None, None


class QuotePDF(FPDF):
    """Document PDF structuré pour un devis d'impression 3D."""

    def __init__(self) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        reg_font, bold_font = _find_windows_fonts()
        if reg_font and bold_font:
            self.add_font("AppFont", "", reg_font)
            self.add_font("AppFont", "B", bold_font)
            self.font_family_name = "AppFont"
            self.euro = "€"
        else:
            self.font_family_name = "Helvetica"
            self.euro = "EUR"

    def fmt_eur(self, value: float) -> str:
        formatted = f"{value:,.2f}".replace(",", " ").replace(".", ",")
        return f"{formatted} {self.euro}"

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(self.font_family_name, "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="C")


PDF_THEMES: dict[str, dict[str, tuple[int, int, int]]] = {
    "ember": {"header": (24, 24, 27), "accent": (232, 108, 44), "table": (35, 35, 40)},
    "cyber": {"header": (15, 23, 42), "accent": (6, 182, 212), "table": (23, 37, 64)},
    "emerald": {"header": (15, 31, 24), "accent": (16, 185, 129), "table": (22, 46, 36)},
    "royal": {"header": (23, 18, 38), "accent": (139, 92, 246), "table": (38, 29, 64)},
    "light": {"header": (30, 58, 138), "accent": (37, 99, 235), "table": (37, 99, 235)},
}

PDF_LABELS: dict[str, dict[str, str]] = {
    "fr": {
        "DEVIS": "DEVIS",
        "FACTURE": "FACTURE",
        "BON DE LIVRAISON": "BON DE LIVRAISON",
        "tracking": "Suivi colis",
        "sig_delivery": "Reçu conforme le (Date et signature) :",
        "issue_date": "Date d'émission",
        "valid_until": "Valable jusqu'au",
        "invoice_ref": "Réf. devis",
        "invoice_sub": "Facture acquittée / à régler",
        "emitter": "ÉMETTEUR",
        "client": "CLIENT",
        "tel": "Tél",
        "email": "Email",
        "col_desc": "Désignation",
        "col_qty": "Qté",
        "col_pu": "P.U. HT",
        "col_vat": "TVA",
        "col_tot": "Total HT",
        "subtotal": "Sous-total HT",
        "discount": "Remise",
        "after_discount": "Total HT après remise",
        "total_vat": "Total TVA",
        "total_ttc": "TOTAL TTC",
        "delay": "Délai estimé",
        "terms": "Conditions",
        "notes": "Remarques :",
        "sig": "Bon pour accord (Date et signature) :",
        "iban": "IBAN",
        "pay_link": "Lien de paiement",
    },
    "en": {
        "DEVIS": "QUOTE",
        "FACTURE": "INVOICE",
        "BON DE LIVRAISON": "DELIVERY NOTE",
        "tracking": "Tracking #",
        "sig_delivery": "Received in good order (Date & Signature):",
        "issue_date": "Issue date",
        "valid_until": "Valid until",
        "invoice_ref": "Quote ref.",
        "invoice_sub": "Invoice payable upon receipt",
        "emitter": "FROM",
        "client": "BILL TO",
        "tel": "Phone",
        "email": "Email",
        "col_desc": "Description",
        "col_qty": "Qty",
        "col_pu": "Unit Price",
        "col_vat": "VAT",
        "col_tot": "Total Excl.",
        "subtotal": "Subtotal Excl. VAT",
        "discount": "Discount",
        "after_discount": "Total after discount",
        "total_vat": "Total VAT",
        "total_ttc": "TOTAL INCL. VAT",
        "delay": "Estimated lead time",
        "terms": "Payment terms",
        "notes": "Notes:",
        "sig": "Accepted & Signed (Date & Signature):",
        "iban": "IBAN",
        "pay_link": "Payment link",
    },
}


def generate_quote_pdf(quote_data: dict[str, Any], output_path: Path) -> Path:
    """Génère un devis ou une facture PDF complet aux couleurs du thème choisi."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pdf = QuotePDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    ff = pdf.font_family_name

    company = quote_data.get("company", {})
    client = quote_data.get("client", {})
    items = quote_data.get("items", [])

    lang = str(quote_data.get("language") or "fr").lower()
    tr = PDF_LABELS.get(lang, PDF_LABELS["fr"])
    theme_key = str(quote_data.get("theme") or "ember").lower()
    theme = PDF_THEMES.get(theme_key, PDF_THEMES["ember"])
    hdr_rgb = theme["header"]
    acc_rgb = theme["accent"]
    tbl_rgb = theme["table"]

    doc_type = str(quote_data.get("doc_type") or "DEVIS").upper()
    is_invoice = doc_type == "FACTURE"
    is_delivery = doc_type == "BON DE LIVRAISON"
    doc_title = tr["BON DE LIVRAISON"] if is_delivery else (tr["FACTURE"] if is_invoice else tr["DEVIS"])

    quote_number = quote_data.get("quote_number") or (
        "BL-2026-001" if is_delivery else ("FAC-2026-001" if is_invoice else "DEV-2026-001")
    )
    issue_date_str = quote_data.get("issue_date") or datetime.now().strftime("%d/%m/%Y")
    validity_days = int(company.get("validity_days", 30) or 30)
    valid_until_str = quote_data.get("valid_until") or (
        datetime.now() + timedelta(days=validity_days)
    ).strftime("%d/%m/%Y")

    # Bandeau supérieur aux couleurs du thème
    pdf.set_fill_color(*hdr_rgb)
    pdf.rect(0, 0, 210, 34, style="F")
    pdf.set_fill_color(*acc_rgb)
    pdf.rect(0, 34, 210, 1.5, style="F")

    logo_path_str = str(company.get("logo_path") or "").strip()
    if logo_path_str and Path(logo_path_str).exists():
        try:
            from PIL import Image

            with Image.open(logo_path_str) as im:
                iw, ih = im.size
            max_w, max_h = 62.0, 22.0
            scale = min(max_w / max(1, iw), max_h / max(1, ih))
            draw_w = iw * scale
            draw_h = ih * scale
            draw_y = 5.5 + (max_h - draw_h) / 2.0
            pdf.image(logo_path_str, x=14, y=draw_y, w=draw_w, h=draw_h)
        except Exception:
            try:
                pdf.image(logo_path_str, x=14, y=5.5, h=22)
            except Exception:
                pass

    # Titre centré au milieu du bandeau (évite tout chevauchement avec un logo large)
    pdf.set_xy(75, 11)
    pdf.set_font(ff, "B", 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(60, 10, doc_title, align="C")

    pdf.set_xy(136, 8)
    pdf.set_font(ff, "B", 11)
    pdf.set_text_color(*acc_rgb)
    pdf.cell(60, 6, f"N° {quote_number}", align="R")

    pdf.set_xy(136, 15)
    pdf.set_font(ff, "", 9)
    pdf.set_text_color(220, 224, 230)
    pdf.cell(60, 5, f"{tr['issue_date']} : {issue_date_str}", align="R")
    pdf.set_xy(136, 20.5)
    if is_delivery:
        ref_quote = quote_data.get("source_quote_number") or ""
        trk = str(quote_data.get("tracking_number") or "").strip()
        sub_line = f"{tr['tracking']} : {trk}" if trk else (f"{tr['invoice_ref']} : {ref_quote}" if ref_quote else "")
        if sub_line:
            pdf.cell(60, 5, sub_line, align="R")
    elif is_invoice:
        ref_quote = quote_data.get("source_quote_number") or ""
        sub_line = f"{tr['invoice_ref']} : {ref_quote}" if ref_quote else tr["invoice_sub"]
        pdf.cell(60, 5, sub_line, align="R")
    else:
        pdf.cell(60, 5, f"{tr['valid_until']} : {valid_until_str}", align="R")

    # Blocs Émetteur & Client
    y_blocks = 43
    pdf.set_xy(14, y_blocks)
    pdf.set_font(ff, "B", 9)
    pdf.set_text_color(*acc_rgb)
    pdf.cell(88, 6, tr["emitter"])

    pdf.set_xy(110, y_blocks)
    pdf.cell(86, 6, tr["client"])

    # Lignes émetteur
    pdf.set_xy(14, y_blocks + 6)
    pdf.set_font(ff, "B", 10.5)
    pdf.set_text_color(30, 30, 35)
    pdf.cell(88, 5.5, str(company.get("name") or "Mon Atelier 3D"))

    pdf.set_font(ff, "", 9)
    pdf.set_text_color(70, 70, 78)
    emitter_lines = []
    if company.get("address"):
        emitter_lines.append(str(company["address"]))
    if company.get("phone"):
        emitter_lines.append(f"{tr['tel']} : {company['phone']}")
    if company.get("email"):
        emitter_lines.append(f"{tr['email']} : {company['email']}")
    if company.get("siret"):
        emitter_lines.append(f"SIRET : {company['siret']}")

    y_cur = y_blocks + 12
    for line in emitter_lines:
        pdf.set_xy(14, y_cur)
        pdf.multi_cell(88, 4.8, line)
        y_cur = pdf.get_y()

    # Lignes client
    pdf.set_xy(110, y_blocks + 6)
    pdf.set_font(ff, "B", 10.5)
    pdf.set_text_color(30, 30, 35)
    pdf.cell(86, 5.5, str(client.get("name") or "Client"))

    pdf.set_font(ff, "", 9)
    pdf.set_text_color(70, 70, 78)
    client_lines = []
    if client.get("address"):
        client_lines.append(str(client["address"]))
    if client.get("phone"):
        client_lines.append(f"{tr['tel']} : {client['phone']}")
    if client.get("email"):
        client_lines.append(f"{tr['email']} : {client['email']}")

    y_cli = y_blocks + 12
    for line in client_lines:
        pdf.set_xy(110, y_cli)
        pdf.multi_cell(86, 4.8, line)
        y_cli = pdf.get_y()

    y_table = max(y_cur, y_cli, y_blocks + 30) + 8

    # Tableau des prestations
    if is_delivery:
        col_w = [154, 28]  # total = 182 mm (Désignation + Qté)
        headers = [tr["col_desc"], tr["col_qty"]]
    else:
        col_w = [86, 18, 28, 18, 32]  # total = 182 mm (14 -> 196)
        headers = [tr["col_desc"], tr["col_qty"], tr["col_pu"], tr["col_vat"], tr["col_tot"]]

    pdf.set_xy(14, y_table)
    pdf.set_fill_color(*tbl_rgb)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(ff, "B", 9)

    for idx, header in enumerate(headers):
        align = "L" if idx == 0 else "R"
        pdf.cell(col_w[idx], 8.5, header, border=0, align=align, fill=True)
    pdf.ln()

    subtotal_ht = 0.0
    total_vat = 0.0

    for row_idx, item in enumerate(items):
        qty = max(1, int(item.get("quantity", 1)))
        unit_ht = float(item.get("unit_ht", 0.0))
        vat_pct = float(item.get("vat_percent", 0.0))
        line_ht = round(unit_ht * qty, 2)
        line_vat = round(line_ht * (vat_pct / 100.0), 2)

        subtotal_ht += line_ht
        total_vat += line_vat

        title = str(item.get("title") or "Pièce imprimée en 3D")
        details = str(item.get("details") or "").strip()
        thumb_data = str(item.get("thumbnail") or "").strip()
        thumb_bytes: bytes | None = None
        if thumb_data.startswith("data:image/") and "," in thumb_data:
            try:
                thumb_bytes = base64.b64decode(thumb_data.split(",", 1)[1])
            except Exception:
                thumb_bytes = None

        text_x = 32 if thumb_bytes else 14
        text_w = col_w[0] - (20 if thumb_bytes else 2)

        fill = row_idx % 2 == 1
        pdf.set_fill_color(246, 246, 248)
        pdf.set_text_color(25, 25, 30)

        y_row_start = pdf.get_y()
        pdf.set_xy(text_x, y_row_start + 2)
        pdf.set_font(ff, "B", 9.5)
        pdf.multi_cell(text_w, 4.8, title)

        if details:
            pdf.set_x(text_x)
            pdf.set_font(ff, "", 8)
            pdf.set_text_color(105, 105, 115)
            pdf.multi_cell(text_w, 4.0, details)

        min_row_h = 14.5 if thumb_bytes else 10
        y_row_end = max(pdf.get_y() + 2, y_row_start + min_row_h)
        row_h = y_row_end - y_row_start

        if fill:
            pdf.set_fill_color(248, 248, 250)
            pdf.rect(14, y_row_start, sum(col_w), row_h, style="F")
            # Redraw text over fill
            pdf.set_xy(text_x, y_row_start + 2)
            pdf.set_font(ff, "B", 9.5)
            pdf.set_text_color(25, 25, 30)
            pdf.multi_cell(text_w, 4.8, title)
            if details:
                pdf.set_x(text_x)
                pdf.set_font(ff, "", 8)
                pdf.set_text_color(105, 105, 115)
                pdf.multi_cell(text_w, 4.0, details)

        if thumb_bytes:
            try:
                pdf.image(io.BytesIO(thumb_bytes), x=15, y=y_row_start + 2, w=15, h=10.5)
            except Exception:
                pass

        # Numeric cells
        pdf.set_xy(14 + col_w[0], y_row_start + 2)
        pdf.set_font(ff, "", 9)
        pdf.set_text_color(30, 30, 35)
        pdf.cell(col_w[1], 5, str(qty), align="R")
        if not is_delivery:
            pdf.cell(col_w[2], 5, pdf.fmt_eur(unit_ht), align="R")
            pdf.cell(col_w[3], 5, f"{vat_pct:g} %", align="R")
            pdf.set_font(ff, "B", 9)
            pdf.cell(col_w[4], 5, pdf.fmt_eur(line_ht), align="R")

        pdf.set_draw_color(225, 225, 230)
        pdf.line(14, y_row_end, 196, y_row_end)
        pdf.set_y(y_row_end)

    if not is_delivery:
        # Remise & Totaux
        discount_pct = max(0.0, float(quote_data.get("discount_percent", 0.0) or 0.0))
        discount_amount = round(subtotal_ht * (discount_pct / 100.0), 2)
        total_ht = round(subtotal_ht - discount_amount, 2)
        effective_vat = round(total_vat * (1.0 - discount_pct / 100.0), 2) if subtotal_ht > 0 else 0.0
        total_ttc = round(total_ht + effective_vat, 2)

        y_totals = pdf.get_y() + 6
        if y_totals > 225:
            pdf.add_page()
            y_totals = 20

        def _total_line(label: str, value: str, bold: bool = False) -> None:
            nonlocal y_totals
            pdf.set_xy(120, y_totals)
            pdf.set_font(ff, "B" if bold else "", 9.5)
            pdf.set_text_color(60, 60, 68)
            pdf.cell(38, 6, label, align="L")
            pdf.set_text_color(20, 20, 25)
            pdf.cell(38, 6, value, align="R")
            y_totals += 6.2

        _total_line(tr["subtotal"], pdf.fmt_eur(subtotal_ht))
        if discount_amount > 0:
            _total_line(f"{tr['discount']} ({discount_pct:g} %)", f"- {pdf.fmt_eur(discount_amount)}")
            _total_line(tr["after_discount"], pdf.fmt_eur(total_ht))
        _total_line(tr["total_vat"], pdf.fmt_eur(effective_vat))

        y_totals += 1.5
        pdf.set_fill_color(*hdr_rgb)
        pdf.rect(118, y_totals, 78, 10, style="F")
        pdf.set_xy(121, y_totals + 2)
        pdf.set_font(ff, "B", 11)
        pdf.set_text_color(*acc_rgb)
        pdf.cell(36, 6, tr["total_ttc"], align="L")
        pdf.set_text_color(255, 255, 255)
        pdf.cell(36, 6, pdf.fmt_eur(total_ttc), align="R")

        # Notes & Conditions
        y_notes = y_totals + 16
        pdf.set_xy(14, y_notes)
        pdf.set_font(ff, "", 8.5)
        pdf.set_text_color(90, 90, 98)

        vat_mention = str(company.get("vat_mention") or "").strip()
        if effective_vat == 0 and vat_mention:
            pdf.multi_cell(182, 4.5, vat_mention)

        delivery_delay = str(quote_data.get("delivery_delay") or "").strip()
        if delivery_delay:
            pdf.set_x(14)
            pdf.multi_cell(182, 4.5, f"{tr['delay']} : {delivery_delay}")

        payment_terms = str(company.get("payment_terms") or "").strip()
        if payment_terms:
            pdf.set_x(14)
            pdf.multi_cell(182, 4.5, f"{tr['terms']} : {payment_terms}")

        iban = str(company.get("iban") or "").strip()
        if iban:
            pdf.set_x(14)
            pdf.multi_cell(182, 4.5, f"{tr['iban']} : {iban}")

        pay_link = str(company.get("payment_link") or "").strip()
        if pay_link:
            pdf.set_x(14)
            pdf.multi_cell(182, 4.5, f"{tr['pay_link']} : {pay_link}")

        notes = str(quote_data.get("notes") or "").strip()
        if notes:
            pdf.set_x(14)
            pdf.ln(1.5)
            pdf.set_x(14)
            pdf.set_font(ff, "B", 8.5)
            pdf.cell(182, 4.5, tr["notes"])
            pdf.ln()
            pdf.set_x(14)
            pdf.set_font(ff, "", 8.5)
            pdf.multi_cell(182, 4.5, notes)

    # Zone signature client (devis ou bon de livraison)
    if not is_invoice:
        y_sig = max(pdf.get_y() + 10, 245)
        if y_sig > 260:
            pdf.add_page()
            y_sig = 25
        pdf.set_draw_color(200, 200, 205)
        pdf.rect(120, y_sig, 76, 22)
        pdf.set_xy(123, y_sig + 2)
        pdf.set_font(ff, "B", 8.5)
        pdf.set_text_color(60, 60, 68)
        pdf.cell(70, 4.5, tr["sig_delivery"] if is_delivery else tr["sig"])

    pdf.output(str(output_path))
    return output_path
