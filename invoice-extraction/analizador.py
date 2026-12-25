"""Parte 3 · Analizador personalizado de Azure Content Understanding para facturas de proveedores.

    python analizador.py crear      # crea (o reemplaza) el analizador y muestra su definición
    python analizador.py borrar
"""
from __future__ import annotations

import json
import sys

from azure.ai.contentunderstanding import ContentUnderstandingClient
from azure.identity import DefaultAzureCredential

from comun import ANALIZADOR, CU_ENDPOINT

DEFINICION = {
    "description": "Facturas de proveedores de Contoso Electrónica: cuatro campos de cabecera",
    "baseAnalyzerId": "prebuilt-document",          # OCR y análisis de diseño de documentos
    "config": {
        "returnDetails": True,
        "estimateFieldSourceAndConfidence": True,    # confianza y posición de cada campo en la página
    },
    "fieldSchema": {
        "name": "FacturaProveedor",
        "fields": {
            "NumeroFactura": {
                "type": "string", "method": "extract",
                "description": "Identificador de la factura tal como está escrito (por ejemplo FA-2026-0147). "
                               "Puede aparecer como 'Nº de factura', 'Factura' o 'Ref.'. No es el número de pedido ni el NIF.",
            },
            "FechaEmision": {
                "type": "date", "method": "extract",
                "description": "Fecha en que el proveedor emitió la factura ('Fecha de emisión', 'Expedido el', 'Fecha'). "
                               "Las fechas están en formato español día/mes/año. No es el vencimiento ni la fecha de entrega.",
            },
            "NombreProveedor": {
                "type": "string", "method": "extract",
                "description": "Razón social de la empresa que emite la factura y cobra. No es el cliente (Contoso Electrónica).",
            },
            "ImporteTotal": {
                "type": "number", "method": "extract",
                "description": "Importe total a pagar con impuestos incluidos ('Total', 'Total a pagar'). "
                               "No es la base imponible, el subtotal ni el IVA.",
            },
        },
    },
    "models": {"completion": "gpt-4.1", "embedding": "text-embedding-3-large"},
}


def cliente() -> ContentUnderstandingClient:
    assert CU_ENDPOINT, "Falta CU_ENDPOINT en .env"
    return ContentUnderstandingClient(endpoint=CU_ENDPOINT, credential=DefaultAzureCredential())


def crear() -> dict:
    c = cliente()
    # El analizador usa despliegues de modelos del propio recurso: se indican una vez como valores por defecto.
    c.update_defaults(model_deployments={"gpt-4.1": "gpt-4.1", "text-embedding-3-large": "text-embedding-3-large"})
    creado = c.begin_create_analyzer(analyzer_id=ANALIZADOR, resource=DEFINICION, allow_replace=True).result()
    return creado.as_dict()


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "crear"
    if orden == "crear":
        d = crear()
        print(json.dumps({k: d.get(k) for k in ("analyzerId", "status", "baseAnalyzerId", "createdAt")}, indent=2, default=str))
        for nombre, campo in d["fieldSchema"]["fields"].items():
            print(f"  {nombre:<16} {campo['type']:<7} {campo['method']}")
    elif orden == "borrar":
        cliente().delete_analyzer(ANALIZADOR)
        print("Analizador borrado:", ANALIZADOR)
