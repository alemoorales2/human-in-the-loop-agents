"""Genera el mensaje de voz ficticio del cliente francés con la voz "Thomas" de macOS (say).

WAV PCM de 16 kHz, 16 bits y mono: el formato que Azure Speech espera por defecto.
"""
import subprocess

from asistente import AUDIO, duracion_wav
from mensajes import VOZ_FR

AUDIO.mkdir(exist_ok=True)
salida = AUDIO / VOZ_FR["fichero"]
subprocess.run(["say", "-v", VOZ_FR["voz_say"], "--data-format=LEI16@16000", "-o", str(salida), VOZ_FR["guion"]], check=True)
print(f"{salida.name}: {duracion_wav(salida)} s")
