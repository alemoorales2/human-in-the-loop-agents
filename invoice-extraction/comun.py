"""Configuración y datos comunes del procesamiento de facturas de proveedores.

Todo es ficticio: Contoso Electrónica (cliente) y sus tres proveedores.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent
FACTURAS = RAIZ / "facturas"
RESULTADOS = RAIZ / "resultados"
RESULTADOS.mkdir(exist_ok=True)

load_dotenv(RAIZ.parent / ".env")

# Modelo con visión: despliegue del recurso de Foundry.
FOUNDRY_ENDPOINT = os.environ["FOUNDRY_ENDPOINT"].rstrip("/")
MODELO_VISION = os.environ.get("MODEL_DEPLOYMENT", "gpt-4.1-mini")

# Content Understanding: recurso de Foundry en una región donde el servicio existe.
CU_ENDPOINT = os.environ.get("CU_ENDPOINT", "").rstrip("/")
ANALIZADOR = "facturas_proveedores"

# Valores correctos de cada factura.
ESPERADO = {
    "factura_A.png": {"NumeroFactura": "FA-2026-0147", "FechaEmision": "2026-12-03",
                      "NombreProveedor": "Suministros Lumen, S.L.", "ImporteTotal": 1510.08},
    "factura_B.png": {"NumeroFactura": "TGA/26/00389", "FechaEmision": "2026-12-09",
                      "NombreProveedor": "Talleres Gráficos Aurora, S.Coop.", "ImporteTotal": 2359.50},
    # Factura C: no tiene número y una mancha tapa el importe total.
    "factura_C.png": {"NumeroFactura": None, "FechaEmision": "2026-12-11",
                      "NombreProveedor": "Ferretería El Ancla", "ImporteTotal": None},
}
CAMPOS = ["NumeroFactura", "FechaEmision", "NombreProveedor", "ImporteTotal"]


def _texto(valor) -> str:
    """Normaliza un texto para compararlo: minúsculas, sin puntuación ni acentos."""
    import unicodedata
    s = unicodedata.normalize("NFD", str(valor).lower())
    return "".join(c for c in s if c.isalnum())


def coincide(campo: str, obtenido, esperado) -> bool:
    if esperado is None or obtenido is None:
        return esperado is None and obtenido is None
    if campo == "ImporteTotal":
        try:
            return abs(float(obtenido) - float(esperado)) < 0.005
        except (TypeError, ValueError):
            return False
    if campo == "NombreProveedor":  # vale el nombre comercial o la razón social completa
        a, b = _texto(obtenido), _texto(esperado)
        return a in b or b in a
    return _texto(obtenido) == _texto(esperado)
