"""Tracking de facturas OTRO ya avisadas, para no repetir el aviso
inmediato en corridas posteriores del cron. Un id de factura por linea,
mismo mecanismo que fc_ml_to_folder/src/state.py."""

import os
import pathlib


def cargar_ids(archivo: pathlib.Path) -> set[int]:
    try:
        with open(archivo, "r", encoding="utf-8") as f:
            return {int(line.strip()) for line in f if line.strip()}
    except FileNotFoundError:
        return set()


def marcar_id(archivo: pathlib.Path, move_id: int) -> None:
    os.makedirs(archivo.parent, exist_ok=True)
    with open(archivo, "a", encoding="utf-8") as f:
        f.write(f"{move_id}\n")
