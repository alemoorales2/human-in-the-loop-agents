"""Salida de consola con colores ANSI."""
import textwrap

B, D, R = "\033[1m", "\033[2m", "\033[0m"
CIAN, VERDE, AMARILLO, ROJO, AZUL = "\033[36m", "\033[32m", "\033[33m", "\033[31m", "\033[34m"
ANCHO = 108
SANGRIA = 22


def titulo(texto: str) -> None:
    print(f"{B}{texto}{R}")
    print(f"{D}{'─' * ANCHO}{R}")


def paso(n, servicio: str, detalle: str = "") -> None:
    print(f"\n{B}{CIAN}[{n}] {servicio}{R}  {D}{detalle}{R}")


def linea(etiqueta: str, valor: str) -> None:
    cabecera = f"    {etiqueta:<{SANGRIA - 4}}"
    lineas = textwrap.wrap(str(valor), ANCHO - SANGRIA) or [""]
    print(f"{D}{cabecera}{R}{lineas[0]}")
    for resto in lineas[1:]:
        print(" " * SANGRIA + resto)


def cita(texto: str, tenue: bool = False) -> None:
    color = D if tenue else ""
    for i, l in enumerate(textwrap.wrap(f"«{texto}»", ANCHO - 4)):
        print(f"    {color}{l}{R}")


def ok(texto: str) -> None:
    print(f"    {VERDE}✓ {texto}{R}")


def fallo(texto: str) -> None:
    print(f"    {ROJO}✗ {texto}{R}")


def aviso(texto: str) -> None:
    print(f"    {AMARILLO}▲ {texto}{R}")


def comprobar(condicion: bool, texto: str) -> bool:
    (ok if condicion else fallo)(texto)
    return bool(condicion)
