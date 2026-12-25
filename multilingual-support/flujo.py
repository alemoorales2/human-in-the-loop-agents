"""Flujo completo del asistente multilingüe para un mensaje de cliente (texto o voz).

    python flujo.py --audio audio/mensaje_cliente_fr.wav --respuesta "Hola, {nombre}. ..."
    python flujo.py --texto "Guten Tag, ..."

Pasos: [1] entrada (voz -> texto con Azure Speech) · [2] análisis con Azure Language ·
[3] traducción al español para el equipo · [4] respuesta del equipo traducida al idioma del cliente ·
[5] respuesta hablada con Azure Speech y comprobación del audio.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from asistente import (AQUI, CONFIANZA_MINIMA_STT, IDIOMA_EQUIPO, IDIOMAS_VOZ, LOCALE, RESULTADOS,
                       analizar_texto, calidad_traduccion, codigo_pedido, texto_a_voz, traducir, voz_a_texto, wer)
from consola import aviso, cita, linea, paso, titulo


def resumen_calidad(q: dict) -> str:
    perdidos = q["datos_perdidos"]
    claves = ", ".join(q["datos_clave"]) or "ninguno"
    estado = "todos conservados" if not perdidos else f"PERDIDOS: {', '.join(perdidos)}"
    return f"chrF de la retrotraducción {q['chrf_retrotraduccion']:.2f} · datos clave ({claves}): {estado}"


def procesar(texto: str | None = None, audio: Path | None = None, respuesta_es: str | None = None,
             nombre_salida: str = "respuesta") -> dict:
    r: dict = {}
    titulo("Asistente multilingüe de atención al cliente · Contoso Electrónica (ficticia)")

    # [1] Entrada: si es voz, Azure Speech la convierte en texto y detecta el idioma.
    if audio:
        audio = Path(audio).resolve()
        stt = voz_a_texto(audio)
        r["voz_a_texto"] = stt
        paso(1, "Azure Speech · voz a texto", f"{audio.relative_to(AQUI)} · {stt['duracion_s']} s")
        linea("idioma detectado", f"{stt['idioma']}   (candidatos: {', '.join(IDIOMAS_VOZ)})")
        linea("confianza", f"{stt['confianza_minima']:.2f}   (mínimo aceptado: {CONFIANZA_MINIMA_STT:.2f})")
        cita(stt["texto"])
        if stt["confianza_minima"] < CONFIANZA_MINIMA_STT:
            aviso("confianza baja: el asistente pide al cliente que confirme el pedido y el teléfono")
        texto = stt["texto"]
    else:
        paso(1, "Entrada de texto")
        cita(texto)
    r["texto"] = texto

    # [2] Azure Language: idioma, entidades y datos personales.
    an = analizar_texto(texto)
    pedido = codigo_pedido(texto)
    r["analisis"], r["pedido"] = an, pedido
    idioma = an["idioma"]["codigo"]
    paso(2, "Azure Language · análisis del texto")
    linea("idioma", f"{an['idioma']['nombre']} ({idioma}) · confianza {an['idioma']['confianza']:.2f}")
    linea("entidades", " · ".join(f"{e['texto']} [{e['categoria']}]" for e in an["entidades"]))
    linea("datos personales", " · ".join(f"{e['texto']} [{e['categoria']} {e['confianza']:.2f}]" for e in an["pii"]) or "ninguno")
    linea("texto anonimizado", an["texto_anonimizado"])
    linea("pedido", f"{pedido or 'no encontrado'}   (regla propia: Language no conoce los códigos de pedido)")

    # [3] Azure Translator: el equipo lee el mensaje anonimizado en español.
    if idioma != IDIOMA_EQUIPO:
        tr = traducir(an["texto_anonimizado"], IDIOMA_EQUIPO, idioma)
        q = calidad_traduccion(an["texto_anonimizado"], tr["texto"], idioma)
        r["traduccion_equipo"] = {**tr, "calidad": q}
        paso(3, f"Azure Translator · {idioma} → {IDIOMA_EQUIPO}", "mensaje anonimizado para el equipo")
        cita(tr["texto"])
        linea("calidad", resumen_calidad(q))

    if not respuesta_es:
        return r

    # [4] La persona del equipo responde en español; Translator lo pasa al idioma del cliente.
    personas = [e["texto"] for e in an["pii"] if e["categoria"] == "Person"]
    nombre = personas[0].split()[0] if personas else ""
    resp_es = respuesta_es.format(nombre=nombre, pedido=pedido or "")
    paso(4, f"Respuesta del equipo · Azure Translator {IDIOMA_EQUIPO} → {idioma}")
    cita(resp_es, tenue=True)
    if idioma != IDIOMA_EQUIPO:
        resp = traducir(resp_es, idioma, IDIOMA_EQUIPO)
        q2 = calidad_traduccion(resp_es, resp["texto"], IDIOMA_EQUIPO)
        cita(resp["texto"])
        linea("calidad", resumen_calidad(q2))
    else:
        resp, q2 = {"texto": resp_es}, None
    r["respuesta"] = {"es": resp_es, "cliente": resp["texto"], "calidad": q2}

    # [5] Azure Speech: respuesta hablada con una voz del idioma del cliente, y comprobación del audio.
    if idioma not in LOCALE:
        aviso(f"no hay voz configurada para '{idioma}': la respuesta se envía solo por escrito")
        return r
    RESULTADOS.joinpath("audio").mkdir(parents=True, exist_ok=True)
    salida = RESULTADOS / "audio" / f"{nombre_salida}_{idioma}.wav"
    tts = texto_a_voz(resp["texto"], idioma, salida)
    comprobacion = voz_a_texto(salida, idioma=tts["locale"])
    w = wer(resp["texto"], comprobacion["texto"], unir_numeros=True)
    r["texto_a_voz"] = {**tts, "transcripcion": comprobacion["texto"], "wer": w}
    paso(5, "Azure Speech · texto a voz")
    linea("voz", f"{tts['voz']}   (elegida entre {tts['voces_disponibles']} voces {tts['locale']})")
    linea("audio", f"{tts['fichero']} · {tts['duracion_s']} s · WAV 24 kHz mono")
    linea("comprobación", f"Speech vuelve a transcribir el audio generado: WER {w:.0%}")
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--texto")
    grupo.add_argument("--audio", type=Path)
    ap.add_argument("--respuesta", help="respuesta del equipo en español; admite {nombre} y {pedido}")
    args = ap.parse_args()
    resultado = procesar(texto=args.texto, audio=args.audio, respuesta_es=args.respuesta)
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / "flujo_ultimo.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2))
