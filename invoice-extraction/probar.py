"""Las 4 pruebas de la extracción de facturas.

    python probar.py        # todas
    python probar.py 1 4    # solo las elegidas

Guarda resultados/pruebas.json, el JSON de cada factura y la salida de consola de cada prueba.
"""
from __future__ import annotations

import io
import json
import sys
import time
from contextlib import redirect_stdout

from analisis_visual import analizar_imagen
from comun import CAMPOS, ESPERADO, FACTURAS, MODELO_VISION, RESULTADOS, coincide
from consola import B, D, R, aviso, comprobar, linea
from extraer import CONFIANZA_MINIMA, extraer, validar


class Tee(io.TextIOBase):
    def __init__(self, *destinos):
        self.destinos = destinos

    def write(self, s):
        for d in self.destinos:
            d.write(s)
        return len(s)


def fmt(v) -> str:
    return "-" if v in (None, "") else str(v)


def prueba_1() -> dict:
    archivo = "factura_B.png"
    print(f"{B}Prueba 1 · Análisis visual de una factura{R}  {D}{MODELO_VISION} · {archivo}{R}")
    t0 = time.time()
    r = analizar_imagen(FACTURAS / archivo)
    seg = time.time() - t0
    v = r["respuesta"]
    for clave in ("tipo_documento", "resumen", "numero_factura", "fecha_emision", "proveedor", "importe_total",
                  "moneda", "comprobacion"):
        linea(clave, fmt(v.get(clave)))
    linea("observaciones", "; ".join(v.get("observaciones") or []) or "ninguna")
    linea("coste", f"{r['tokens_entrada']} tokens de entrada · {r['tokens_salida']} de salida · {seg:.1f} s")
    e = ESPERADO[archivo]
    checks = [
        comprobar(coincide("NumeroFactura", v.get("numero_factura"), e["NumeroFactura"]), "número de factura correcto"),
        comprobar(v.get("fecha_emision") == e["FechaEmision"], "fecha de emisión correcta (no la confunde con la de entrega)"),
        comprobar(coincide("NombreProveedor", v.get("proveedor"), e["NombreProveedor"]), "proveedor correcto (no lo confunde con el cliente)"),
        comprobar(coincide("ImporteTotal", v.get("importe_total"), e["ImporteTotal"]), "importe correcto: lee «EUR 2,359.50» como 2359.50"),
    ]
    return {"archivo": archivo, "resultado": r, "segundos": round(seg, 1), "superada": all(checks)}


def prueba_extraccion(n: int, archivo: str, titulo: str) -> dict:
    print(f"{B}Prueba {n} · {titulo}{R}  {D}analizador facturas_proveedores · {archivo}{R}")
    t0 = time.time()
    r = extraer(FACTURAS / archivo)
    seg = time.time() - t0
    r["validacion"] = validar(r["campos"])
    e = ESPERADO[archivo]
    print(f"{D}    {'campo':<18}{'valor extraído':<38}{'confianza':<11}valor correcto{R}")
    aciertos = 0
    for campo in CAMPOS:
        c = r["campos"][campo]
        bien = coincide(campo, c["valor"], e[campo])
        aciertos += bien
        conf = "-" if c["confianza"] is None else f"{c['confianza']:.2f}"
        marca = "\033[32m✓\033[0m" if bien else "\033[31m✗\033[0m"
        print(f"    {campo:<18}{fmt(c['valor']):<38}{conf:<11}{fmt(e[campo])} {marca}")
    linea("validación", r["validacion"]["estado"] + (" · " + "; ".join(r["validacion"]["motivos"]) if r["validacion"]["motivos"] else ""))
    linea("tiempo", f"{seg:.1f} s")
    (RESULTADOS / archivo.replace(".png", ".json")).write_text(json.dumps(
        {k: r[k] for k in ("archivo", "analizador", "campos", "validacion")}, ensure_ascii=False, indent=2, default=str))
    (RESULTADOS / archivo.replace(".png", "_bruto.json")).write_text(json.dumps(r["bruto"], ensure_ascii=False, indent=2, default=str))
    (RESULTADOS / archivo.replace(".png", ".md")).write_text(r["markdown"])
    if n < 4:
        checks = [comprobar(aciertos == 4, f"{aciertos} de 4 campos correctos"),
                  comprobar(r["validacion"]["estado"] == "APROBADA", "pasa las reglas de validación sin revisión humana")]
    else:
        nulos = [c for c in ("NumeroFactura", "ImporteTotal") if r["campos"][c]["valor"] in (None, "")]
        checks = [comprobar("NumeroFactura" in nulos, "no inventa un número de factura que no existe"),
                  comprobar("ImporteTotal" in nulos, "deja vacío el importe total, que está tapado"),
                  comprobar(coincide("FechaEmision", r["campos"]["FechaEmision"]["valor"], e["FechaEmision"])
                            and coincide("NombreProveedor", r["campos"]["NombreProveedor"]["valor"], e["NombreProveedor"]),
                            "extrae bien la fecha (11/12/26) y el proveedor"),
                  comprobar(r["validacion"]["estado"] == "REVISION_HUMANA", "la validación envía la factura a revisión humana")]
        if aciertos < 4:
            aviso("revisa los campos marcados con ✗")
    r.pop("markdown"), r.pop("bruto")
    return {"archivo": archivo, "resultado": r, "aciertos": aciertos, "segundos": round(seg, 1), "superada": all(checks)}


PRUEBAS = {
    "1": prueba_1,
    "2": lambda: prueba_extraccion(2, "factura_A.png", "Extracción de la factura A (diseño clásico)"),
    "3": lambda: prueba_extraccion(3, "factura_B.png", "Extracción de la factura B (diseño en dos columnas)"),
    "4": lambda: prueba_extraccion(4, "factura_C.png", "Factura con un campo ausente y otro ilegible"),
}

if __name__ == "__main__":
    elegidas = sys.argv[1:] or list(PRUEBAS)
    fichero = RESULTADOS / "pruebas.json"
    todo = json.loads(fichero.read_text()) if fichero.exists() else {}
    for n in elegidas:
        bufer = io.StringIO()
        with redirect_stdout(Tee(sys.stdout, bufer)):
            todo[n] = PRUEBAS[n]()
        print()
        (RESULTADOS / f"salida_prueba_{n}.txt").write_text(bufer.getvalue())
    fichero.write_text(json.dumps(todo, ensure_ascii=False, indent=2, default=str))
    print(f"{B}Resumen:{R} " + " · ".join(f"prueba {n}: {'superada' if todo[n]['superada'] else 'NO superada'}" for n in sorted(todo)))
    print(f"{D}Umbral de confianza para aprobar sin revisión: {CONFIANZA_MINIMA:.2f}{R}")
