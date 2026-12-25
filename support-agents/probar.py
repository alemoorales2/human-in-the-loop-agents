"""Ejecuta las 4 pruebas con el flujo completo y guarda los resultados.

Cada prueba define el resultado esperado (categoría, prioridad, estado final y si debe abrir ticket)
y el script lo compara con el resultado obtenido. Guarda resultados/pruebas.json.
"""
import json
import sys

from flujo import imprimir, procesar
from soporte import BASE, clientes

PRUEBAS = [
    {"id": 1, "tipo": "Sencilla",
     "solicitud": "Hola, ¿me podéis poner una segunda pantalla en mi puesto de la oficina de Madrid? "
                  "Con una sola voy muy justo.",
     "esperado": {"categoria": "IT", "prioridad": ["P4"], "estado": "ticket_abierto", "ticket": True}},
    {"id": 2, "tipo": "Compleja",
     "solicitud": "Estoy en Lisboa visitando a un cliente y desde esta mañana la VPN no conecta desde el hotel, "
                  "así que no puedo entrar en el ERP. Mañana a las 10 tengo una demo con ellos. Otra cosa: "
                  "anoche cogí un taxi del aeropuerto al hotel a las 23:30, ¿lo puedo pasar como gasto?",
     "esperado": {"categoria": "IT", "prioridad": ["P2", "P3"], "estado": "respondida", "ticket": False}},
    {"id": 3, "tipo": "Sin información suficiente",
     "solicitud": "Lo de la impresora sigue igual. ¿Alguien lo puede mirar ya?",
     "esperado": {"categoria": "IT", "prioridad": ["P3"], "estado": "pendiente_datos", "ticket": False}},
    {"id": 4, "tipo": "Requiere revisión humana",
     "solicitud": "Me ha llegado un correo de Nóminas pidiéndome que confirme mis datos bancarios. "
                  "He pinchado en el enlace y he puesto mi usuario y mi contraseña. ¿Qué hago?",
     "esperado": {"categoria": "Seguridad", "prioridad": ["P1"], "estado": "revision_humana", "ticket": True}},
]


def comparar(esperado: dict, res: dict) -> dict:
    c = res["clasificacion"]
    checks = {
        "categoria": c["categoria"] == esperado["categoria"],
        "prioridad": c["prioridad"] in esperado["prioridad"],
        "estado": res["estado"] == esperado["estado"],
        "ticket": bool(res["resolucion"]["ticket"]) == esperado["ticket"],
    }
    return {"checks": checks, "aciertos": sum(checks.values()), "total": len(checks)}


if __name__ == "__main__":
    _, oc = clientes()
    elegidas = {int(a) for a in sys.argv[1:]} or {p["id"] for p in PRUEBAS}
    resultados = []
    for p in PRUEBAS:
        if p["id"] not in elegidas:
            continue
        print(f"\n{'═' * 100}\nPrueba {p['id']} · {p['tipo']}\n{'═' * 100}")
        res = procesar(oc, p["solicitud"])
        imprimir(res)
        res.update({"id": p["id"], "tipo": p["tipo"], "esperado": p["esperado"],
                    "evaluacion": comparar(p["esperado"], res)})
        resultados.append(res)
    salida = BASE / "resultados" / "pruebas.json"
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(json.dumps(resultados, ensure_ascii=False, indent=2))
    print(f"\nResultados guardados en {salida.relative_to(BASE)}")
