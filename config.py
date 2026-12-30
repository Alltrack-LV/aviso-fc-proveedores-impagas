"""Carga de configuracion (config.yaml) y resolucion de rutas."""

from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass

import yaml

RAIZ = pathlib.Path(__file__).resolve().parent


@dataclass
class Config:
    odoo_env_path: pathlib.Path
    email_destinatarios: list[str]
    email_remitente: str
    service_account_json: pathlib.Path
    log_file: pathlib.Path
    estado_avisos_enviados: pathlib.Path

    @classmethod
    def cargar(cls, ruta_config: pathlib.Path | None = None) -> "Config":
        # FC_NEW_TO_MAIL_CONFIG permite correr los scripts contra un config
        # distinto (ej. de prueba) sin tocarlos ni pasar argumentos nuevos.
        env_config = os.environ.get("FC_NEW_TO_MAIL_CONFIG")
        ruta_config = ruta_config or (pathlib.Path(env_config) if env_config else None) or (RAIZ / "config.yaml")

        with open(ruta_config, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        def resolver(rel: str) -> pathlib.Path:
            p = pathlib.Path(rel)
            return p if p.is_absolute() else (RAIZ / p)

        return cls(
            odoo_env_path=resolver(raw["odoo"]["env_path"]),
            email_destinatarios=raw["email"]["destinatarios"],
            email_remitente=raw["email"]["remitente"],
            service_account_json=resolver(raw["credenciales"]["service_account_json"]),
            log_file=resolver(raw["logs"]["archivo"]),
            estado_avisos_enviados=resolver(raw["estado"]["archivo_avisos_enviados"]),
        )
