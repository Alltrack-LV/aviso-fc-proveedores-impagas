#!/usr/bin/env python3
"""Manda un mail semanal (pensado para correr por cron los martes a las
7:00) con el detalle de las facturas de proveedor con Origen/Forma de
Pago = OTRO que todavia no esten pagadas (x_studio_estado_pagos_factura
distinto de 'approved').

No lleva estado/dedup: cada corrida refleja la foto actual de Odoo, se
espera que se repitan facturas de una semana a la otra mientras sigan
impagas.

Uso:
    python resumen_semanal_otro.py
"""

from __future__ import annotations

import logging

from config import Config
from mailer import cliente_gmail, construir_html_resumen, enviar_html
from odoo_client import OdooRPC, buscar_facturas_otro_impagas, leer_env_odoo

log = logging.getLogger("fc_new_to_mail.resumen_semanal")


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
    facturas = buscar_facturas_otro_impagas(odoo)

    if not facturas:
        log.info("Sin facturas OTRO impagas. No se envia mail.")
        return

    links = {f["id"]: odoo.link_factura(f["id"]) for f in facturas}
    html = construir_html_resumen(facturas, links)

    gmail = cliente_gmail(cfg.service_account_json, cfg.email_remitente)
    enviar_html(gmail, cfg.email_remitente, cfg.email_destinatarios, "Facturas Proveedores Pendientes de Pago", html)
    log.info("Resumen semanal enviado: %d factura(s) OTRO impaga(s).", len(facturas))


if __name__ == "__main__":
    main()
