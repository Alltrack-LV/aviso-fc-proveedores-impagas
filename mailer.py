"""Construccion de clientes Gmail y armado/envio de los mails de aviso.

Gmail se autentica via domain-wide delegation impersonando al remitente
configurado (subject=remitente), con la Service Account ya usada por
fc_mail_to_folder/procesa_resumen_tc (scope gmail.send ya autorizado para
ese Client ID, ver README). No requiere flujo OAuth ni token que gestionar.

Paleta e identidad visual: misma que el mail de notificacion de pago a
proveedores (naranja #F37021 / gris #333333), ver
../../odoo/payment_approval/payment_approval_status/data/mail_template_vendor_payment_notification.xml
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

NARANJA = "#F37021"
GRIS = "#333333"
GRIS_CLARO = "#777777"
FONDO_PAGINA = "#f4f4f4"
BORDE = "#e1e1e1"
DIVISOR = "#eeeeee"
FONDO_TOTAL = "#fff7f2"

_FUENTE = "'Segoe UI', Arial, sans-serif"


def cliente_gmail(service_account_json, remitente: str):
    creds = service_account.Credentials.from_service_account_file(
        str(service_account_json), scopes=SCOPES_GMAIL, subject=remitente
    )
    return build("gmail", "v1", credentials=creds)


def enviar_html(
    gmail,
    remitente: str,
    destinatarios: list[str],
    asunto: str,
    html: str,
    copia: list[str] | None = None,
) -> None:
    mensaje = MIMEText(html, "html", "utf-8")
    mensaje["To"] = ", ".join(destinatarios)
    if copia:
        mensaje["Cc"] = ", ".join(copia)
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


def _envolver_card(titulo: str, cuerpo_html: str) -> str:
    """Envoltorio comun de los mails: tarjeta blanca centrada, franja
    superior gris, titulo, y pie institucional naranja/gris."""
    return f"""
    <div style="margin:0;padding:0;background-color:{FONDO_PAGINA};font-family:{_FUENTE};color:{GRIS};">
      <table border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color:{FONDO_PAGINA};">
        <tr>
          <td align="center" style="padding:20px 0;">
            <table border="0" cellpadding="0" cellspacing="0" width="720" style="width:720px;background-color:#ffffff;border-radius:8px;overflow:hidden;box-shadow:0 4px 12px rgba(0,0,0,0.08);border:1px solid {DIVISOR};">
              <tr>
                <td height="6" style="background-color:{GRIS};font-size:0;line-height:0;">&#160;</td>
              </tr>
              <tr>
                <td style="padding:25px 30px 10px 30px;">
                  <h2 style="margin:0;font-size:19px;color:{GRIS};">{titulo}</h2>
                </td>
              </tr>
              <tr>
                <td style="padding:0 30px 25px 30px;">
                  {cuerpo_html}
                </td>
              </tr>
              <tr>
                <td style="padding:18px 30px;background-color:{GRIS};font-size:11px;color:#cccccc;text-align:center;line-height:16px;">
                  <strong style="color:#ffffff;font-size:12px;">AllTrack SA</strong><br/>
                  <span style="font-size:10px;color:#999999;">Aviso automatico de facturas de proveedor.</span>
                </td>
              </tr>
            </table>
          </td>
        </tr>
      </table>
    </div>
    """


def construir_html_aviso(factura: dict, link: str) -> str:
    moneda = factura["currency_id"][1] if factura["currency_id"] else "ARS"
    resumen = factura.get("resumen_lineas") or "-"
    cuerpo = f"""
      <p style="margin:0 0 18px 0;font-size:14px;color:{GRIS};line-height:20px;">
        Se cargó una factura nueva de proveedor que requiere gestionar el pago.
      </p>
      <table border="0" cellpadding="10" cellspacing="0" width="100%" style="background-color:#f9f9f9;border-left:4px solid {GRIS};border-radius:4px;font-size:13px;">
        <tr><td style="color:{GRIS_CLARO};width:40%;">Proveedor</td><td style="font-weight:bold;color:{GRIS};">{factura['partner_id'][1] if factura['partner_id'] else '-'}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Factura</td><td style="color:{GRIS};">{factura['name']}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Referencia</td><td style="color:{GRIS};">{factura.get('ref') or '-'}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Fecha factura</td><td style="color:{GRIS};">{_fmt_fecha(factura['invoice_date'])}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Fecha vencimiento</td><td style="color:{GRIS};">{_fmt_fecha(factura['invoice_date_due'])}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Tipo de costo</td><td style="color:{GRIS};">{factura['x_studio_sub_tipo_costo_1'][1] if factura.get('x_studio_sub_tipo_costo_1') else '-'}</td></tr>
        <tr><td style="color:{GRIS_CLARO};">Qué se está pagando</td><td style="color:{GRIS};">{resumen}</td></tr>
      </table>
      <table border="0" cellpadding="10" cellspacing="0" width="100%" style="margin-top:12px;background-color:{FONDO_TOTAL};border-radius:4px;">
        <tr><td style="color:{GRIS_CLARO};font-size:12px;">Importe a pagar</td><td align="right" style="font-weight:bold;font-size:18px;color:{NARANJA};">{_fmt_moneda(factura['amount_total'], moneda)}</td></tr>
      </table>
      <p style="margin:18px 0 0 0;"><a href="{link}" style="color:{NARANJA};font-weight:bold;text-decoration:none;">Ver factura en Odoo &rarr;</a></p>
    """
    return _envolver_card("Nueva factura de Proveedor pendiente de pago", cuerpo)


def construir_html_resumen(facturas: list[dict], links: dict[int, str]) -> str:
    totales: dict[str, float] = {}
    filas = []
    for f in sorted(facturas, key=lambda f: f["invoice_date_due"] or ""):
        moneda = f["currency_id"][1] if f["currency_id"] else "ARS"
        totales[moneda] = totales.get(moneda, 0.0) + f["amount_total"]
        estado = ESTADO_PAGO_LABEL.get(f["x_studio_estado_pagos_factura"], f["x_studio_estado_pagos_factura"] or "Sin estado")
        filas.append(
            f"<tr>"
            f"<td style='padding:8px;border-bottom:1px solid {DIVISOR};'><a href=\"{links[f['id']]}\" style=\"color:{GRIS};font-weight:600;text-decoration:none;\">{f['name']}</a></td>"
            f"<td style='padding:8px;border-bottom:1px solid {DIVISOR};color:{GRIS_CLARO};'>{f['partner_id'][1] if f['partner_id'] else '-'}</td>"
            f"<td style='padding:8px;border-bottom:1px solid {DIVISOR};color:{GRIS_CLARO};'>{_fmt_fecha(f['invoice_date_due'])}</td>"
            f"<td style='padding:8px;border-bottom:1px solid {DIVISOR};color:{GRIS_CLARO};'>{estado}</td>"
            f"<td style='padding:8px;border-bottom:1px solid {DIVISOR};text-align:right;font-weight:600;color:{GRIS};font-variant-numeric:tabular-nums;'>{_fmt_moneda(f['amount_total'], moneda)}</td>"
            f"</tr>"
        )

    filas_total = "".join(
        f"<tr style='background-color:{FONDO_TOTAL};'>"
        f"<td colspan='4' style='padding:10px 8px;font-weight:bold;color:{GRIS_CLARO};' align='right'>TOTAL {moneda}:</td>"
        f"<td style='padding:10px 8px;text-align:right;font-weight:bold;font-size:14px;color:{NARANJA};'>{_fmt_moneda(total, moneda)}</td>"
        f"</tr>"
        for moneda, total in totales.items()
    )

    cuerpo = f"""
      <table border="0" cellpadding="0" cellspacing="0" width="100%" style="font-size:13px;border:1px solid {BORDE};border-radius:6px;border-collapse:separate;border-spacing:0;overflow:hidden;">
        <thead>
          <tr style="background-color:{NARANJA};color:#ffffff;text-align:left;">
            <th style="padding:10px 8px;font-weight:bold;">Factura</th>
            <th style="padding:10px 8px;font-weight:bold;">Proveedor</th>
            <th style="padding:10px 8px;font-weight:bold;">Vencimiento</th>
            <th style="padding:10px 8px;font-weight:bold;">Estado</th>
            <th style="padding:10px 8px;font-weight:bold;text-align:right;">Importe</th>
          </tr>
        </thead>
        <tbody>{"".join(filas)}</tbody>
        <tfoot>{filas_total}</tfoot>
      </table>
    """
    return _envolver_card("Facturas Proveedores Pendientes de Pago", cuerpo)
