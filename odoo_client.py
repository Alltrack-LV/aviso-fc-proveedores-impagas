"""Cliente Odoo (XML-RPC) y las consultas sobre facturas con Origen/Forma de
Pago = OTRO (campo Studio x_studio_origenforma_de_pago en account.move).
Reutiliza las credenciales de ../fc_to_odoo/.env (ver config.yaml), igual
patron que procesa_resumen_tc/src/conciliacion/odoo_client.py.
"""

from __future__ import annotations

import pathlib
import xmlrpc.client

CAMPOS_FACTURA = [
    "id",
    "name",
    "ref",
    "invoice_date",
    "invoice_date_due",
    "amount_total",
    "amount_residual",
    "currency_id",
    "partner_id",
    "x_studio_estado_pagos_factura",
    "x_studio_sub_tipo_costo_1",
    "invoice_line_ids",
]

# Solo facturas de proveedor, sin notas de credito (a pedido del usuario,
# 2026-12-30: las NC de proveedor (in_refund) quedan fuera de ambos avisos).
TIPOS_FACTURA_PROVEEDOR = ["in_invoice"]


def leer_env_odoo(ruta: pathlib.Path) -> dict:
    if not ruta.exists():
        raise SystemExit(
            f"No se encontro {ruta}. Este proyecto reutiliza las credenciales de Odoo "
            "de fc_to_odoo/.env - si ese proyecto no esta en esta PC/servidor, o esta "
            "clonado en otra ruta, ajustar odoo.env_path en config.yaml."
        )
    valores = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        valores[clave.strip()] = valor.strip()
    faltantes = [k for k in ("ODOO_URL", "ODOO_DB", "ODOO_USERNAME", "ODOO_API_KEY") if not valores.get(k)]
    if faltantes:
        raise SystemExit(f"Faltan variables en {ruta}: {', '.join(faltantes)}")
    return valores


class OdooRPC:
    def __init__(self, env: dict):
        self.url = env["ODOO_URL"].rstrip("/")
        self.db = env["ODOO_DB"]
        self.username = env["ODOO_USERNAME"]
        self.api_key = env["ODOO_API_KEY"]
        self._common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common")
        self._models = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object")
        self.uid = self._common.authenticate(self.db, self.username, self.api_key, {})
        if not self.uid:
            raise SystemExit("No se pudo autenticar en Odoo. Revisar el .env referenciado en config.yaml")

    def execute(self, modelo, metodo, *args, **kwargs):
        return self._models.execute_kw(self.db, self.uid, self.api_key, modelo, metodo, list(args), kwargs)

    def link_factura(self, move_id: int) -> str:
        return f"{self.url}/web#id={move_id}&model=account.move&view_type=form"


def _agregar_resumen_lineas(odoo: OdooRPC, facturas: list[dict]) -> None:
    """Agrega a cada factura `resumen_lineas`: las descripciones de sus
    lineas de producto/servicio (sin secciones ni notas), para que el aviso
    muestre un resumen de que se esta pagando."""
    ids_lineas = [lid for f in facturas for lid in (f.get("invoice_line_ids") or [])]
    if not ids_lineas:
        for f in facturas:
            f["resumen_lineas"] = ""
        return
    lineas = odoo.execute(
        "account.move.line", "read", ids_lineas, fields=["move_id", "name", "display_type"],
    )
    descripciones_por_factura: dict[int, list[str]] = {}
    for linea in lineas:
        # Las lineas de producto reales tienen display_type "product"/"cogs"
        # (o directamente False en facturas viejas) -- solo "line_section" y
        # "line_note" son encabezados/notas sin un costo real detras.
        if linea.get("display_type") in ("line_section", "line_note"):
            continue
        nombre = (linea.get("name") or "").strip()
        if not nombre:
            continue
        move_id = linea["move_id"][0]
        descripciones_por_factura.setdefault(move_id, []).append(nombre)
    for f in facturas:
        vistas = descripciones_por_factura.get(f["id"], [])
        f["resumen_lineas"] = "; ".join(dict.fromkeys(vistas))  # sin duplicados, preserva orden


def buscar_facturas_otro_nuevas(odoo: OdooRPC, ids_excluir: set[int]) -> list[dict]:
    """Facturas de proveedor con Origen/Forma de Pago = OTRO que todavia
    no esten en `ids_excluir` (ya avisadas en una corrida anterior)."""
    ids = odoo.execute(
        "account.move",
        "search",
        [
            ("x_studio_origenforma_de_pago", "=", "OTRO"),
            ("move_type", "in", TIPOS_FACTURA_PROVEEDOR),
        ],
        order="id asc",
    )
    ids_nuevos = [i for i in ids if i not in ids_excluir]
    if not ids_nuevos:
        return []
    facturas = odoo.execute("account.move", "read", ids_nuevos, fields=CAMPOS_FACTURA)
    _agregar_resumen_lineas(odoo, facturas)
    return facturas


def buscar_facturas_otro_impagas(odoo: OdooRPC) -> list[dict]:
    """Facturas de proveedor con Origen/Forma de Pago = OTRO cuyo estado
    de pagos (x_studio_estado_pagos_factura) no sea 'approved' (Pagado)."""
    ids = odoo.execute(
        "account.move",
        "search",
        [
            ("x_studio_origenforma_de_pago", "=", "OTRO"),
            ("move_type", "in", TIPOS_FACTURA_PROVEEDOR),
            ("x_studio_estado_pagos_factura", "!=", "approved"),
        ],
        order="invoice_date_due asc",
    )
    if not ids:
        return []
    return odoo.execute("account.move", "read", ids, fields=CAMPOS_FACTURA)
