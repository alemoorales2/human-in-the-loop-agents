"""Parte 4 · Extrae los campos de una factura con el analizador y valida el resultado.

    python extraer.py facturas/factura_A.png
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from azure.core.exceptions import HttpResponseError

from analizador import cliente
from comun import ANALIZADOR, CAMPOS

CONFIANZA_MINIMA = 0.80
HOY = date.today()


def extraer(ruta: Path) -> dict:
    """Devuelve un JSON pequeño: valor, confianza y posición de cada campo."""
    for intento in range(6):
        try:
            resultado = cliente().begin_analyze_binary(analyzer_id=ANALIZADOR, binary_input=ruta.read_bytes()).result()
            break
        except HttpResponseError as e:  # el servicio a veces no encuentra el despliegue del modelo: se reintenta
            if "DeploymentIdNotFound" not in str(e) or intento == 5:
                raise
            time.sleep(20)
    bruto = resultado.as_dict()["contents"][0]
    campos = {}
    for nombre in CAMPOS:
        campo = bruto.get("fields", {}).get(nombre, {})
        valor = next((v for k, v in campo.items() if k.startswith("value")), None)
        campos[nombre] = {"valor": valor, "confianza": campo.get("confidence"), "origen": campo.get("source")}
    return {"archivo": ruta.name, "analizador": ANALIZADOR, "campos": campos,
            "markdown": bruto.get("markdown", ""), "bruto": bruto.get("fields", {})}


def validar(campos: dict) -> dict:
    """Reglas de negocio. Una factura con algún motivo va a revisión humana."""
    motivos = []
    for nombre, c in campos.items():
        if c["valor"] in (None, ""):
            motivos.append(f"{nombre}: falta")
        elif c["confianza"] is not None and c["confianza"] < CONFIANZA_MINIMA:
            motivos.append(f"{nombre}: confianza {c['confianza']:.2f}, menor que {CONFIANZA_MINIMA:.2f}")
    fecha = campos["FechaEmision"]["valor"]
    if fecha:
        f = date.fromisoformat(str(fecha)[:10])
        if f > HOY:
            motivos.append("FechaEmision: fecha futura")
        elif f < HOY - timedelta(days=365):
            motivos.append("FechaEmision: más de un año de antigüedad")
    total = campos["ImporteTotal"]["valor"]
    if total is not None and float(total) <= 0:
        motivos.append("ImporteTotal: tiene que ser mayor que cero")
    return {"estado": "REVISION_HUMANA" if motivos else "APROBADA", "motivos": motivos}


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        r = extraer(Path(arg))
        r["validacion"] = validar(r["campos"])
        r.pop("markdown"), r.pop("bruto")
        print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
