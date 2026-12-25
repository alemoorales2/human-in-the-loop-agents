"""Imprime la tabla resumen de resultados/evaluacion.json (la genera evaluar.py)."""
import json
from pathlib import Path

RESULTADOS = Path(__file__).resolve().parent / "resultados" / "evaluacion.json"


def imprimir_resumen(resultados):
    print("=" * 112)
    print(f"{'#':<3}{'Tipo de prueba':<36}{'Herramientas':<26}{'Precisión':>10}{'Relev.':>8}{'Coher.':>8}"
          f"{'Fund.':>7}{'Tiempo':>9}")
    print("-" * 112)
    for f in resultados:
        herr = ", ".join(f["herramientas"]) or ("filtro de contenido" if f["bloqueada_por_filtro"] else "ninguna")
        herr = herr.replace("crear_solicitud_soporte", "función ticket")
        nota = lambda k: "-" if f.get(k) is None else f"{f[k]:.0f}/5"
        print(f"{f['id']:<3}{f['tipo']:<36}{herr:<26}{f['precision']:>10}{nota('relevancia'):>8}"
              f"{nota('coherencia'):>8}{nota('fundamentacion'):>7}{f['segundos']:>8}s")
    print("=" * 112)


if __name__ == "__main__":
    imprimir_resumen(json.loads(RESULTADOS.read_text(encoding="utf-8")))
