"""Parte 2 · Análisis visual de una factura con un modelo multimodal (gpt-4.1-mini en Foundry).

    python analisis_visual.py facturas/factura_B.png
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

from comun import FOUNDRY_ENDPOINT, MODELO_VISION

INSTRUCCIONES = (
    "Eres un asistente del departamento de cuentas a pagar de Contoso Electrónica. "
    "Recibes la imagen de un documento que ha enviado un proveedor y ayudas a una persona a entenderlo. "
    "Responde en español. Usa solo lo que se ve en la imagen: si un dato no aparece o no se lee bien, "
    "dilo y no lo deduzcas ni lo calcules."
)

PROMPT = """Mira la imagen y responde con un objeto JSON con estas claves:
- "tipo_documento": qué documento es (factura, albarán, presupuesto, otro).
- "resumen": dos frases como máximo: quién vende, a quién y qué.
- "numero_factura": el identificador de la factura tal como está escrito, o null.
- "fecha_emision": la fecha en que se emitió, en formato AAAA-MM-DD, o null. No la confundas con vencimientos ni entregas.
- "proveedor": la razón social de quien emite la factura (no del cliente), o null.
- "importe_total": el total a pagar con impuestos, como número con punto decimal, o null.
- "moneda": código ISO de la moneda, o null.
- "comprobacion": true si la base más los impuestos da el total, false si no, null si no se puede comprobar.
- "observaciones": lista de cosas que una persona debería revisar (datos tapados, formatos raros, dudas). Lista vacía si no hay."""


def cliente() -> OpenAI:
    recurso = urlparse(FOUNDRY_ENDPOINT).hostname.split(".")[0]
    token = get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default")
    return OpenAI(base_url=f"https://{recurso}.openai.azure.com/openai/v1", api_key=token)


def analizar_imagen(ruta: Path) -> dict:
    datos = base64.b64encode(ruta.read_bytes()).decode()
    respuesta = cliente().responses.create(
        model=MODELO_VISION,
        temperature=0,
        text={"format": {"type": "json_object"}},
        input=[
            {"role": "developer", "content": INSTRUCCIONES},
            {"role": "user", "content": [
                {"type": "input_text", "text": PROMPT},
                {"type": "input_image", "image_url": f"data:image/png;base64,{datos}", "detail": "high"},
            ]},
        ],
    )
    return {"modelo": MODELO_VISION, "respuesta": json.loads(respuesta.output_text),
            "tokens_entrada": respuesta.usage.input_tokens, "tokens_salida": respuesta.usage.output_tokens}


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        print(arg)
        print(json.dumps(analizar_imagen(Path(arg)), ensure_ascii=False, indent=2))
