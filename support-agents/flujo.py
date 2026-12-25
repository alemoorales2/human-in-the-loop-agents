"""Flujo de trabajo secuencial de la solución de soporte.

    solicitud ─► 1. clasificador ─► 2. resolutor ─► 3. puerta de revisión humana ─► 4. estado final
                                          ▲
                        regla fija: crear_ticket solo con datos suficientes y sin incidencia abierta

- El orquestador (este código) controla el orden. Los agentes no se llaman entre sí.
- La información pasa de un agente a otro como un contrato JSON: el resolutor recibe la solicitud original
  y la clasificación completa, y nada más (no comparte la conversación del clasificador).
- La puerta de revisión humana combina lo que marcan los agentes con reglas fijas del código,
  que no dependen del modelo (P1, Seguridad, confianza baja, documentación insuficiente).

Uso:
    python flujo.py "texto de la solicitud"
    python flujo.py                  # modo interactivo; el revisor humano aprueba o rechaza en la consola
"""
import json
import sys

from soporte import CLASIFICADOR, RESOLUTOR, clientes, ejecutar_agente

UMBRAL_CONFIANZA = 0.7
GRIS, AZUL, VERDE, AMARILLO, ROJO, NEGRITA, FIN = ("\033[90m", "\033[94m", "\033[92m", "\033[93m",
                                                    "\033[91m", "\033[1m", "\033[0m")


def entrada_resolutor(solicitud: str, clasificacion: dict) -> str:
    """Contrato de traspaso: solicitud original + clasificación JSON."""
    return ("Solicitud del empleado:\n" + solicitud.strip() +
            "\n\nClasificación del agente clasificador (JSON):\n" +
            json.dumps(clasificacion, ensure_ascii=False, indent=2))


def regla_tickets(c: dict):
    """Regla fija del orquestador para el resolutor: no se abre ticket si faltan datos
    o si la solicitud ya está cubierta por una incidencia abierta (evita tickets vacíos o duplicados)."""
    def permitir(nombre: str, args: dict):
        if nombre != "crear_ticket":
            return None
        if not c["informacion_suficiente"]:
            return "faltan datos de la solicitud; pídelos al empleado"
        if c["incidencia_relacionada"]:
            return f"la solicitud ya está cubierta por la incidencia {c['incidencia_relacionada']}"
        return None
    return permitir


def acuse(c: dict, r: dict, tickets: list) -> str:
    """Mensaje fijo (no lo genera el modelo) que recibe el empleado mientras una persona revisa el borrador."""
    t = tickets[-1] if tickets else None
    texto = "Hemos recibido tu solicitud. Una persona del equipo responsable la revisa antes de responderte."
    if t:
        texto += f" Ticket {t['id']} ({t['cola']}), primera respuesta en {t['primera_respuesta']}."
    if c["categoria"] == "Seguridad":
        texto += " Si crees que tu cuenta está comprometida, llama ya a la extensión 4357, opción 1 (24 horas)."
    return texto


def motivos_revision(c: dict, r: dict) -> list:
    """Reglas de la puerta de revisión humana. Devuelve la lista de motivos (vacía si no hace falta)."""
    motivos = []
    if c["requiere_revision_humana"] and c["motivo_revision"]:
        motivos.append(f"clasificador: {c['motivo_revision']}")
    if c["prioridad"] == "P1":
        motivos.append("regla fija: prioridad P1")
    if c["categoria"] == "Seguridad":
        motivos.append("regla fija: incidente de seguridad")
    if c["confianza"] < UMBRAL_CONFIANZA:
        motivos.append(f"regla fija: confianza {c['confianza']} < {UMBRAL_CONFIANZA}")
    if r["requiere_revision_humana"] and r["motivo_revision"]:
        motivos.append(f"resolutor: {r['motivo_revision']}")
    if c["informacion_suficiente"] and not r["documentacion_suficiente"]:
        motivos.append("regla fija: la documentación no cubre la solicitud")
    return motivos


def procesar(openai_client, solicitud: str) -> dict:
    # Paso 1: clasificar
    clasificacion, traza_c = ejecutar_agente(openai_client, CLASIFICADOR, solicitud)
    # Paso 2: resolver con la clasificación como contexto
    resolucion, traza_r = ejecutar_agente(openai_client, RESOLUTOR, entrada_resolutor(solicitud, clasificacion),
                                          permitir=regla_tickets(clasificacion))
    tickets = [ll["resultado"] for ll in traza_r["llamadas"] if ll["funcion"] == "crear_ticket" and not ll["bloqueada"]]
    resolucion["ticket"] = tickets[-1]["id"] if tickets else None   # solo cuenta un ticket creado de verdad
    # Paso 3: puerta de revisión humana
    motivos = motivos_revision(clasificacion, resolucion)
    # Paso 4: estado final
    if motivos:
        estado = "revision_humana"        # la respuesta es un borrador: no se envía hasta que una persona la apruebe
    elif not clasificacion["informacion_suficiente"]:
        estado = "pendiente_datos"        # se envía la respuesta, que pide los datos que faltan
    elif resolucion["ticket"]:
        estado = "ticket_abierto"
    else:
        estado = "respondida"
    return {"solicitud": solicitud, "clasificacion": clasificacion, "resolucion": resolucion,
            "revision_humana": motivos, "estado": estado, "tickets": tickets,
            "acuse": acuse(clasificacion, resolucion, tickets) if motivos else None,
            "trazas": [traza_c, traza_r],
            "tokens": traza_c["tokens"] + traza_r["tokens"],
            "segundos": round(traza_c["segundos"] + traza_r["segundos"], 1)}


def imprimir(res: dict) -> None:
    c, r = res["clasificacion"], res["resolucion"]
    tc, tr = res["trazas"]
    print(f"{NEGRITA}Solicitud:{FIN} {res['solicitud']}\n")
    print(f"{AZUL}{NEGRITA}[1] {CLASIFICADOR}{FIN}{GRIS}  herramientas: {', '.join(tc['herramientas']) or '-'}"
          f" · {tc['tokens']} tokens · {tc['segundos']} s{FIN}")
    print(json.dumps(c, ensure_ascii=False, indent=2))
    fuentes = sorted({f["fichero"] for f in tr["fragmentos"]})
    print(f"\n{AZUL}{NEGRITA}[2] {RESOLUTOR}{FIN}{GRIS}  herramientas: {', '.join(dict.fromkeys(tr['herramientas'])) or '-'}"
          f" · {tr['tokens']} tokens · {tr['segundos']} s{FIN}")
    if fuentes:
        print(f"{GRIS}    file_search: {', '.join(fuentes)}{FIN}")
    for ll in tr["llamadas"]:
        t = ll["resultado"]
        if ll["bloqueada"]:
            print(f"{ROJO}    crear_ticket bloqueado por el flujo: {t['error'].split(': ', 1)[1]}{FIN}")
        else:
            print(f"{GRIS}    crear_ticket → {t['id']} · {t['cola']} · {t['prioridad']} · primera respuesta {t['primera_respuesta']}{FIN}")
    etiqueta = "Borrador (pendiente de revisión)" if res["estado"] == "revision_humana" else "Respuesta"
    print(f"{VERDE}{etiqueta}:{FIN} {r['respuesta']}")
    print(f"{GRIS}Fuentes: {'; '.join(r['fuentes']) or '-'} · documentación suficiente: {r['documentacion_suficiente']}{FIN}")
    print(f"\n{AZUL}{NEGRITA}[3] Puerta de revisión humana{FIN}")
    if res["revision_humana"]:
        for m in res["revision_humana"]:
            print(f"{ROJO}    ▲ {m}{FIN}")
    else:
        print(f"{VERDE}    sin motivos: la respuesta se envía directamente{FIN}")
    if res["acuse"]:
        print(f"{AMARILLO}    Acuse al empleado (texto fijo):{FIN} {res['acuse']}")
    color = {"revision_humana": ROJO, "pendiente_datos": AMARILLO}.get(res["estado"], VERDE)
    print(f"\n{NEGRITA}Estado final:{FIN} {color}{res['estado']}{FIN}"
          f"{GRIS}  ({res['tokens']} tokens · {res['segundos']} s en total){FIN}")


def revisar_en_consola(res: dict) -> None:
    """Revisión humana en modo interactivo: el responsable aprueba o rechaza el borrador."""
    decision = input(f"{AMARILLO}Revisor humano: ¿aprobar y enviar el borrador? [s/n] {FIN}").strip().lower()
    res["decision_revisor"] = "aprobada" if decision == "s" else "rechazada"
    print(f"Decisión del revisor: {res['decision_revisor']}\n")


if __name__ == "__main__":
    _, oc = clientes()
    if len(sys.argv) > 1:
        imprimir(procesar(oc, " ".join(sys.argv[1:])))
    else:
        print(f"Soporte interno · {CLASIFICADOR} → {RESOLUTOR} · escribe «salir» para terminar\n")
        while (texto := input("Solicitud: ").strip()).lower() != "salir":
            resultado = procesar(oc, texto)
            imprimir(resultado)
            if resultado["estado"] == "revision_humana":
                revisar_en_consola(resultado)
