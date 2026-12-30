#!/usr/bin/env python3
"""Avisa por mail cada vez que aparece una factura/NC de proveedor nueva con
Origen/Forma de Pago = OTRO (campo Studio x_studio_origenforma_de_pago).

Pensado para correr por cron cada 5-10 minutos. Lleva registro en
state/avisos_otro_enviados.txt de las facturas ya avisadas para no repetir
el mail en corridas siguientes (ver config.yaml -> estado.archivo_avisos_enviados).

Uso:
    python aviso_facturas_otro.py
"""

from __future__ import annotations

import logging

import estado
from config import Config
from mailer import cliente_gmail, construir_html_aviso, enviar_html
from odoo_client import OdooRPC, buscar_facturas_otro_nuevas, leer_env_odoo

log = logging.getLogger("fc_new_to_mail.aviso")


def _configurar_logging(cfg: Config) -> None:
    cfg.log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(cfg.log_file, encoding="utf-8"), logging.StreamHandler()],
    )


def main() -> None:
    cfg = Config.cargar()
    _configurar_logging(cfg)

    odoo = OdooRPC(leer_env_odoo(cfg.odoo_env_path))
    ids_avisados = estado.cargar_ids(cfg.estado_avisos_enviados)

    facturas = buscar_facturas_otro_nuevas(odoo, ids_avisados)
    if not facturas:
        log.info("Sin facturas OTRO nuevas.")
        return

    log.info("%d factura(s) OTRO nueva(s) para avisar.", len(facturas))
    gmail = cliente_gmail(cfg.service_account_json, cfg.email_remitente)

    for factura in facturas:
        try:
            link = odoo.link_factura(factura["id"])
            html = construir_html_aviso(factura, link)
            asunto = f"Nueva factura OTRO - {factura['partner_id'][1] if factura['partner_id'] else factura['name']} - {factura['name']}"
            enviar_html(gmail, cfg.email_remitente, cfg.email_destinatarios, asunto, html)
            estado.marcar_id(cfg.estado_avisos_enviados, factura["id"])
            log.info("  -> avisada factura %s (id=%s)", factura["name"], factura["id"])
        except Exception:
            log.exception("Error avisando factura %s (id=%s). No se marca como avisada, se reintenta en la proxima corrida.", factura["name"], factura["id"])


if __name__ == "__main__":
    main()
