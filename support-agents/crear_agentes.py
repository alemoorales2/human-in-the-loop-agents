"""Crea (o actualiza) los dos agentes de la solución de soporte en Microsoft Foundry.

1. Sube la documentación ficticia de ./docs a un vector store (fuente de conocimiento de file_search).
2. Crea una versión nueva del agente clasificador: instrucciones, función consultar_estado_servicios
   y salida JSON con esquema estricto.
3. Crea una versión nueva del agente resolutor: instrucciones, file_search, función crear_ticket
   y salida JSON con esquema estricto.
"""
import json

from azure.ai.projects.models import (FileSearchTool, PromptAgentDefinition,
                                      PromptAgentDefinitionTextOptions, TextResponseFormatJsonSchema)

from soporte import (BASE, CLASIFICADOR, ESQUEMA_CLASIFICACION, ESQUEMA_RESOLUCION, ESTADO_TOOL,
                     INSTRUCCIONES_CLASIFICADOR, INSTRUCCIONES_RESOLUTOR, MODEL, RESOLUTOR, STATE_FILE,
                     TICKET_TOOL, clientes)

project, openai_client = clientes()
estado = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}

# 1. Fuente de conocimiento: vector store con 6 documentos internos (se reutiliza si ya existe)
if "vector_store_id" not in estado:
    vs = openai_client.vector_stores.create(name="contoso-soporte-documentacion")
    docs = sorted((BASE / "docs").glob("*.md"))
    for path in docs:                       # uno a uno: el sondeo de file_batches da 404 en este endpoint
        with path.open("rb") as f:
            fichero = openai_client.vector_stores.files.upload_and_poll(vector_store_id=vs.id, file=f)
        print(f"  {path.name}: {fichero.status}")
    estado["vector_store_id"] = vs.id
    print(f"Vector store {vs.id}: {len(docs)} documentos indexados")
else:
    print("Vector store reutilizado:", estado["vector_store_id"])


def salida_json(nombre: str, esquema: dict) -> PromptAgentDefinitionTextOptions:
    return PromptAgentDefinitionTextOptions(
        format=TextResponseFormatJsonSchema(name=nombre, schema=esquema, strict=True))


# 2. Agente clasificador
clasificador = project.agents.create_version(
    agent_name=CLASIFICADOR,
    definition=PromptAgentDefinition(
        model=MODEL,
        instructions=INSTRUCCIONES_CLASIFICADOR,
        temperature=0,                                  # clasificación estable
        tools=[ESTADO_TOOL],
        text=salida_json("clasificacion", ESQUEMA_CLASIFICACION),
    ),
    description="Clasifica las solicitudes de soporte interno: categoría, prioridad y revisión humana.",
)

# 3. Agente resolutor
resolutor = project.agents.create_version(
    agent_name=RESOLUTOR,
    definition=PromptAgentDefinition(
        model=MODEL,
        instructions=INSTRUCCIONES_RESOLUTOR,
        temperature=0.2,
        tools=[FileSearchTool(vector_store_ids=[estado["vector_store_id"]], max_num_results=5), TICKET_TOOL],
        text=salida_json("resolucion", ESQUEMA_RESOLUCION),
    ),
    description="Propone la solución con la documentación interna y abre tickets.",
)

estado["versiones"] = {CLASIFICADOR: clasificador.version, RESOLUTOR: resolutor.version}
STATE_FILE.write_text(json.dumps(estado, indent=2))
for a in (clasificador, resolutor):
    print(f"Agente {a.name} versión {a.version} con modelo {MODEL}")
