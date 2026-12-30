"""Construccion de clientes Gmail y armado/envio de los mails de aviso.

Gmail se autentica via domain-wide delegation impersonando al remitente
configurado (subject=remitente), con la Service Account ya usada por
fc_mail_to_folder/procesa_resumen_tc (scope gmail.send ya autorizado para
ese Client ID, ver README). No requiere flujo OAuth ni token que gestionar.
"""

from __future__ import annotations

import base64
import datetime as dt
from email.mime.text import MIMEText

from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES_GMAIL = ["https://www.googleapis.com/auth/gmail.send"]

ESTADO_PAGO_LABEL = {
    "approved": "Pagado",
    "Not Paid": "Impaga",
    "partial": "Pago Parcial",
    "to_approve": "Pendiente de Aprobación",
    False: "Sin estado",
}

_ESTILO = "font-family: -apple-system, Segoe UI, Roboto, Arial, sans-serif; color: #1a1a1a;"


def cliente_gmail(service_account_json, remitente: str):
    creds = service_account.Credentials.from_service_account_file(
        str(service_account_json), scopes=SCOPES_GMAIL, subject=remitente
    )
    return build("gmail", "v1", credentials=creds)


def enviar_html(gmail, remitente: str, destinatarios: list[str], asunto: str, html: str) -> None:
    mensaje = MIMEText(html, "html", "utf-8")
    mensaje["To"] = ", ".join(destinatarios)
    mensaje["From"] = remitente
    mensaje["Subject"] = asunto
    raw = base64.urlsafe_b64encode(mensaje.as_bytes()).decode("utf-8")
    gmail.users().messages().send(userId="me", body={"raw": raw}).execute()


def _fmt_moneda(valor: float, moneda: str) -> str:
    signo = "-" if valor < 0 else ""
    entero, dec = f"{abs(valor):,.2f}".split(".")
    entero = entero.replace(",", ".")
    prefijo = "US$" if moneda == "USD" else "$"
    return f"{signo}{prefijo} {entero},{dec}"


def _fmt_fecha(valor: str | bool) -> str:
    if not valor:
        return "-"
    return dt.date.fromisoformat(valor).strftime("%d/%m/%Y")


def construir_html_aviso(factura: dict, link: str) -> str:
    moneda = factura["currency_id"][1] if factura["currency_id"] else "ARS"
    return f"""
    <div style="{_ESTILO} max-width:640px;">
      <h2 style="margin:0 0 4px 0;">Nueva factura con Origen/Forma de Pago = OTRO</h2>
      <p style="margin:0 0 20px 0;color:#555;">Requiere gestionar el pago fuera de ML/TC.</p>
      <table style="border-collapse:collapse;width:100%;">
        <tr><td style="padding:6px 10px;color:#555;">Proveedor</td><td style="padding:6px 10px;font-weight:bold;">{factura['partner_id'][1] if factura['partner_id'] else '-'}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Factura</td><td style="padding:6px 10px;">{factura['name']}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Referencia</td><td style="padding:6px 10px;">{factura.get('ref') or '-'}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Fecha factura</td><td style="padding:6px 10px;">{_fmt_fecha(factura['invoice_date'])}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Fecha vencimiento</td><td style="padding:6px 10px;">{_fmt_fecha(factura['invoice_date_due'])}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Tipo de costo</td><td style="padding:6px 10px;">{factura['x_studio_sub_tipo_costo_1'][1] if factura.get('x_studio_sub_tipo_costo_1') else '-'}</td></tr>
        <tr><td style="padding:6px 10px;color:#555;">Importe a pagar</td><td style="padding:6px 10px;font-weight:bold;font-size:16px;">{_fmt_moneda(factura['amount_total'], moneda)}</td></tr>
      </table>
      <p style="margin:20px 0 0 0;"><a href="{link}" style="color:#0f3872;">Ver factura en Odoo</a></p>
    </div>
    """


def construir_html_resumen(facturas: list[dict], links: dict[int, str]) -> str:
    totales: dict[str, float] = {}
    filas = []
    for f in sorted(facturas, key=lambda f: f["invoice_date_due"] or ""):
        moneda = f["currency_id"][1] if f["currency_id"] else "ARS"
        totales[moneda] = totales.get(moneda, 0.0) + f["amount_total"]
        estado = ESTADO_PAGO_LABEL.get(f["x_studio_estado_pagos_factura"], f["x_studio_estado_pagos_factura"] or "Sin estado")
        filas.append(
            f"<tr>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #f0f0f0;'><a href='{links[f['id']]}' style='color:#0f3872;'>{f['name']}</a></td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #f0f0f0;'>{f['partner_id'][1] if f['partner_id'] else '-'}</td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #f0f0f0;'>{_fmt_fecha(f['invoice_date_due'])}</td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #f0f0f0;'>{estado}</td>"
            f"<td style='padding:6px 10px;border-bottom:1px solid #f0f0f0;text-align:right;font-variant-numeric:tabular-nums;'>{_fmt_moneda(f['amount_total'], moneda)}</td>"
            f"</tr>"
        )

    filas_total = "".join(
        f"<tr style='font-weight:bold;background:#f0f4fa;'>"
        f"<td colspan='4' style='padding:8px 10px;'>Total {moneda}</td>"
        f"<td style='padding:8px 10px;text-align:right;'>{_fmt_moneda(total, moneda)}</td>"
        f"</tr>"
        for moneda, total in totales.items()
    )

    return f"""
    <div style="{_ESTILO} max-width:760px;">
      <h2 style="margin:0 0 4px 0;">Facturas OTRO pendientes de pago</h2>
      <p style="margin:0 0 20px 0;color:#555;">{len(facturas)} factura(s) con Origen/Forma de Pago = OTRO sin pagar.</p>
      <table style="border-collapse:collapse;width:100%;font-size:13px;">
        <thead>
          <tr style="background:#0f3872;color:#fff;">
            <th style="padding:8px 10px;text-align:left;">Factura</th>
            <th style="padding:8px 10px;text-align:left;">Proveedor</th>
            <th style="padding:8px 10px;text-align:left;">Vencimiento</th>
            <th style="padding:8px 10px;text-align:left;">Estado</th>
            <th style="padding:8px 10px;text-align:right;">Importe</th>
          </tr>
        </thead>
        <tbody>{"".join(filas)}</tbody>
        <tfoot>{filas_total}</tfoot>
      </table>
    </div>
    """
