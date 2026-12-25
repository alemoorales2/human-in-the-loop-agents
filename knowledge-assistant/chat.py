"""Aplicación conversacional de consola para el agente «Pregunta a Contoso».

Una conversación de Foundry guarda el historial, así el agente entiende las preguntas de seguimiento.
Escribe «salir» para terminar.
"""
import openai

from asistente import AGENT_NAME, MODEL, clientes, responder

GRIS, AZUL, ROJO, FIN = "\033[90m", "\033[94m", "\033[91m", "\033[0m"

project, openai_client = clientes()
conversacion = openai_client.conversations.create()
print(f"Pregunta a Contoso · agente {AGENT_NAME} · modelo {MODEL}")
print("Escribe tu consulta (o «salir»).\n")

while True:
    pregunta = input("Tú: ").strip()
    if pregunta.lower() in {"salir", "exit", "quit"}:
        break
    if not pregunta:
        continue
    try:
        texto, traza = responder(openai_client, pregunta, conversacion.id)
    except openai.BadRequestError as e:
        if getattr(e, "code", None) == "content_filter":        # guardrail de Foundry (p. ej., Prompt Shields)
            print(f"{ROJO}[bloqueada por el filtro de contenido]{FIN} No puedo atender esa petición.\n")
            continue
        raise
    if traza["herramientas"]:
        principal = traza["fragmentos"][0]["fichero"] if traza["fragmentos"] else None   # mejor resultado
        print(f"{GRIS}[herramientas: {', '.join(dict.fromkeys(traza['herramientas']))}"
              f"{' · documento principal: ' + principal if principal else ''}]{FIN}")
    print(f"{AZUL}Asistente:{FIN} {texto}\n")
