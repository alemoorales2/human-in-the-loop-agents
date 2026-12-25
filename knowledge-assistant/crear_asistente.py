"""Crea (o actualiza) el agente «Pregunta a Contoso» en Microsoft Foundry.

1. Sube los documentos ficticios de ./docs a un vector store (base de conocimiento para file_search).
2. Crea una nueva versión del agente con las instrucciones, file_search y la función crear_solicitud_soporte.
"""
import json

from azure.ai.projects.models import FileSearchTool, PromptAgentDefinition

from asistente import AGENT_NAME, BASE, INSTRUCCIONES, MODEL, STATE_FILE, TICKET_TOOL, clientes

project, openai_client = clientes()
estado = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}

# 1. Vector store con la documentación interna (se reutiliza si ya existe)
if "vector_store_id" not in estado:
    vs = openai_client.vector_stores.create(name="contoso-documentacion-interna")
    docs = sorted((BASE / "docs").glob("*.md"))
    for path in docs:                       # uno a uno: el sondeo de file_batches da 404 en este endpoint
        with path.open("rb") as f:
            fichero = openai_client.vector_stores.files.upload_and_poll(vector_store_id=vs.id, file=f)
        print(f"  {path.name}: {fichero.status}")
    print(f"Vector store {vs.id}: {len(docs)} documentos indexados (fragmentación y embeddings automáticos)")
    estado["vector_store_id"] = vs.id
else:
    print("Vector store reutilizado:", estado["vector_store_id"])

# 2. Agente (cada llamada crea una versión nueva con el mismo nombre)
agent = project.agents.create_version(
    agent_name=AGENT_NAME,
    definition=PromptAgentDefinition(
        model=MODEL,
        instructions=INSTRUCCIONES,
        temperature=0.2,                         # respuestas estables y poco creativas
        tools=[
            FileSearchTool(vector_store_ids=[estado["vector_store_id"]], max_num_results=5),
            TICKET_TOOL,
        ],
    ),
    description="Asistente interno de RR. HH., IT y Finanzas para empleados.",
)
estado["agent_version"] = agent.version
STATE_FILE.write_text(json.dumps(estado, indent=2))
print(f"Agente {agent.name} versión {agent.version} con modelo {MODEL}")
