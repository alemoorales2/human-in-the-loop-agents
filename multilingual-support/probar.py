"""Las 4 pruebas del asistente, con comprobaciones automáticas.

    python probar.py        # las 4 pruebas (las pruebas 2 y 3 comparten el flujo del mensaje de voz)
    python probar.py 1 4    # solo las pruebas elegidas

Guarda resultados/pruebas.json y la salida de consola de cada prueba.
"""
from __future__ import annotations

import io
import json
import sys
import time
from contextlib import redirect_stdout

from asistente import AUDIO, RESULTADOS, analizar_texto, calidad_traduccion, codigo_pedido, traducir, wer
from consola import B, D, R, aviso, cita, comprobar, linea, paso, titulo
from flujo import procesar
from mensajes import CORREO_DE, CORREO_EN, REFERENCIA_DE_ES, RESPUESTA_ES, VOZ_FR


class Tee(io.TextIOBase):
    """Escribe a la vez en la consola y en un búfer."""

    def __init__(self, *destinos):
        self.destinos = destinos

    def write(self, s):
        for d in self.destinos:
            d.write(s)
        return len(s)


def prueba_1() -> dict:
    print(f"{B}Prueba 1 · Texto con entidades y datos personales ficticios{R}  {D}Azure Language · correo en inglés{R}")
    cita(CORREO_EN, tenue=True)
    sin_filtro = analizar_texto(CORREO_EN, categorias_pii=None)
    an = analizar_texto(CORREO_EN)
    linea("idioma", f"{an['idioma']['nombre']} ({an['idioma']['codigo']}) · confianza {an['idioma']['confianza']:.2f}")
    print(f"{D}    {'entidad':<36}{'categoría':<22}confianza{R}")
    for e in an["entidades"]:
        categoria = e["categoria"] + (f"/{e['subcategoria']}" if e["subcategoria"] else "")
        print(f"    {e['texto']:<36}{categoria:<22}{e['confianza']:.2f}")
    linea("datos personales", " · ".join(f"{e['texto']} [{e['categoria']}]" for e in an["pii"]))
    linea("texto anonimizado", an["texto_anonimizado"])
    fechas = [e["texto"] for e in sin_filtro["pii"] if e["categoria"] == "DateTime"]
    aviso(f"sin filtro de categorías, Language también anonimiza las fechas: {', '.join(fechas)}")

    categorias = {e["categoria"] for e in an["pii"]}
    checks = [
        comprobar(an["idioma"]["codigo"] == "en", "idioma: inglés"),
        comprobar({"Person", "PhoneNumber", "Email", "Address"} <= categorias, "detecta nombre, teléfono, correo y dirección"),
        comprobar(not any(e["texto"] in an["texto_anonimizado"] for e in an["pii"]), "ningún dato personal queda en el texto anonimizado"),
        comprobar("2 December" in an["texto_anonimizado"] and "CE-48213" in an["texto_anonimizado"], "la fecha y el pedido siguen visibles para el equipo"),
    ]
    return {"entrada": CORREO_EN, "resultado": an, "pii_sin_filtro": sin_filtro["pii"], "superada": all(checks)}


def pruebas_2_y_3() -> tuple[dict, dict]:
    print(f"\n{B}Pruebas 2 y 3 · Mensaje de voz en francés{R}  {D}flujo completo: Speech → Language → Translator → Speech{R}")
    respuesta = RESPUESTA_ES
    r = procesar(audio=AUDIO / VOZ_FR["fichero"], respuesta_es=respuesta, nombre_salida="respuesta_prueba3")
    stt, tts = r["voz_a_texto"], r["texto_a_voz"]
    wer_bruto = wer(VOZ_FR["guion"], stt["texto"])
    wer_norm = wer(VOZ_FR["guion"], stt["texto"], unir_numeros=True)
    print()
    linea("WER (prueba 2)", f"{wer_bruto:.0%} en bruto · {wer_norm:.0%} con los números normalizados (guion frente a transcripción)")
    c2 = [
        comprobar(stt["idioma"] == "fr-FR", "prueba 2: Speech detecta el francés sin indicarle el idioma"),
        comprobar(wer_norm <= 0.10, "prueba 2: WER normalizado de 10 % o menos"),
        comprobar(r["pedido"] == "CE-50342", "prueba 2: extrae el pedido CE-50342 de la transcripción"),
        comprobar(stt["confianza_minima"] >= 0.80, "prueba 2: confianza de 0,80 o más"),
    ]
    q = r["respuesta"]["calidad"]
    c3 = [
        comprobar(tts["voz"].startswith("fr-FR"), f"prueba 3: voz del idioma del cliente ({tts['voz']})"),
        comprobar(not q["datos_perdidos"], "prueba 3: la traducción conserva el pedido y los plazos"),
        comprobar(tts["wer"] <= 0.10, "prueba 3: el audio generado se entiende (WER de 10 % o menos al transcribirlo)"),
    ]
    p2 = {"entrada": VOZ_FR, "resultado": {k: r[k] for k in ("voz_a_texto", "analisis", "pedido", "traduccion_equipo")},
          "wer_bruto": wer_bruto, "wer_normalizado": wer_norm, "superada": all(c2)}
    p3 = {"entrada": r["respuesta"]["es"], "resultado": {"respuesta": r["respuesta"], "texto_a_voz": tts}, "superada": all(c3)}
    return p2, p3


def prueba_4() -> dict:
    print(f"\n{B}Prueba 4 · Traducción de texto{R}  {D}Azure Translator · correo en alemán → español{R}")
    cita(CORREO_DE, tenue=True)
    tr = traducir(CORREO_DE, "es")
    q = calidad_traduccion(CORREO_DE, tr["texto"], tr["origen"], referencia=REFERENCIA_DE_ES)
    linea("idioma de origen", f"{tr['origen']} (detectado por Translator, confianza {tr['confianza_origen']:.2f})")
    linea("traducción", tr["texto"])
    linea("referencia humana", REFERENCIA_DE_ES)
    linea("chrF", f"{q['chrf_referencia']:.2f} frente a la referencia · {q['chrf_retrotraduccion']:.2f} en la retrotraducción")
    linea("retrotraducción", q["retrotraduccion"])
    linea("datos clave", f"{', '.join(q['datos_clave'])}: " + ("conservados" if not q["datos_perdidos"] else f"perdidos {q['datos_perdidos']}"))
    checks = [
        comprobar(tr["origen"] == "de", "detecta el alemán"),
        comprobar(q["chrf_referencia"] >= 0.6, "chrF frente a la referencia de 0,6 o más"),
        comprobar(q["chrf_retrotraduccion"] >= 0.6, "chrF de la retrotraducción de 0,6 o más"),
        comprobar(not q["datos_perdidos"], "conserva el pedido y la fecha"),
    ]
    return {"entrada": CORREO_DE, "resultado": {**tr, "calidad": q}, "superada": all(checks)}


def main(elegidas: set[int]) -> None:
    RESULTADOS.mkdir(exist_ok=True)
    total, salida, resultados = io.StringIO(), {}, {}
    trabajos = [(1, prueba_1), ((2, 3), pruebas_2_y_3), (4, prueba_4)]
    for numeros, funcion in trabajos:
        nums = numeros if isinstance(numeros, tuple) else (numeros,)
        if not elegidas & set(nums):
            continue
        buffer = io.StringIO()
        inicio = time.time()
        with redirect_stdout(Tee(sys.__stdout__, buffer, total)):
            res = funcion()
            print(f"{D}    {time.time() - inicio:.1f} s{R}")
        for n, r in zip(nums, res if isinstance(res, tuple) else (res,)):
            resultados[n] = r
        nombre = "_".join(str(n) for n in nums)
        (RESULTADOS / f"salida_prueba_{nombre}.txt").write_text(buffer.getvalue())

    with redirect_stdout(Tee(sys.__stdout__, total)):
        print()
        titulo("Resumen")
        nombres = {1: "Texto con entidades y datos ficticios", 2: "Reconocimiento de voz", 3: "Síntesis de voz", 4: "Traducción de texto"}
        for n in sorted(resultados):
            comprobar(resultados[n]["superada"], f"Prueba {n} · {nombres[n]}")
    (RESULTADOS / "pruebas.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2))
    (RESULTADOS / "pruebas_salida.txt").write_text(total.getvalue())


if __name__ == "__main__":
    main({int(a) for a in sys.argv[1:]} or {1, 2, 3, 4})
