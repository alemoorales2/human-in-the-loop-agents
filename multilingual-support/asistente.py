"""Asistente multilingüe de atención al cliente de Contoso Electrónica.

Cada paso del flujo usa un servicio de Foundry Tools del mismo recurso de Foundry:

    voz_a_texto      Azure Speech      STT continuo con detección automática del idioma
    analizar_texto   Azure Language    idioma, entidades y datos personales (PII)
    traducir         Azure Translator  traducción de texto
    elegir_voz       Azure Speech      lista de voces del idioma y elección de la voz
    texto_a_voz      Azure Speech      TTS con SSML

Autenticación: Microsoft Entra ID (DefaultAzureCredential). No hay claves en el código ni en el .env.
"""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
import wave
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from dotenv import load_dotenv

AQUI = Path(__file__).resolve().parent
load_dotenv(AQUI.parent / ".env")

import azure.cognitiveservices.speech as speechsdk  # noqa: E402
from azure.ai.textanalytics import PiiEntityCategory, TextAnalyticsClient  # noqa: E402
from azure.ai.translation.text import TextTranslationClient  # noqa: E402
from azure.ai.translation.text.models import InputTextItem  # noqa: E402
from azure.identity import DefaultAzureCredential  # noqa: E402
from nltk.translate.chrf_score import sentence_chrf  # noqa: E402

# Endpoint del RECURSO de Foundry (sin /api/projects/...). Language acepta services.ai.azure.com;
# Speech y Translator con Entra ID necesitan el subdominio cognitiveservices.azure.com.
ENDPOINT = os.environ["FOUNDRY_ENDPOINT"].rstrip("/")
RECURSO = urlparse(ENDPOINT).hostname.split(".")[0]
CS_ENDPOINT = f"https://{RECURSO}.cognitiveservices.azure.com/"

IDIOMA_EQUIPO = "es"  # el equipo de atención al cliente trabaja en español
# Candidatos de la detección automática del idioma en la voz (modo "at-start": máximo 4).
IDIOMAS_VOZ = ["es-ES", "en-GB", "fr-FR", "de-DE"]
LOCALE = {"es": "es-ES", "en": "en-GB", "fr": "fr-FR", "de": "de-DE"}
# Voz preferida por idioma: neuronal, clara y neutra para un servicio de atención al cliente.
VOZ_PREFERIDA = {"es": "es-ES-ElviraNeural", "en": "en-GB-SoniaNeural", "fr": "fr-FR-DeniseNeural", "de": "de-DE-KatjaNeural"}
CONFIANZA_MINIMA_STT = 0.80  # por debajo, el asistente pide al cliente que confirme los datos

# Categorías de datos personales que se anonimizan. Sin este filtro, Azure Language también anonimiza
# las fechas (DateTime) y el equipo pierde información útil ("llegó ayer", "pedido del 2 de diciembre").
P = PiiEntityCategory
PII_CATEGORIAS = [
    P.PERSON, P.PHONE_NUMBER, P.EMAIL, P.ADDRESS, P.IP_ADDRESS,
    P.CREDIT_CARD_NUMBER, P.EU_DEBIT_CARD_NUMBER, P.INTERNATIONAL_BANKING_ACCOUNT_NUMBER,
    P.EU_NATIONAL_IDENTIFICATION_NUMBER, P.EU_PASSPORT_NUMBER, P.ES_TAX_IDENTIFICATION_NUMBER,
    P.FR_NATIONAL_ID, P.DE_IDENTITY_CARD_NUMBER, P.UK_NATIONAL_INSURANCE_NUMBER,
]

AUDIO = AQUI / "audio"
RESULTADOS = AQUI / "resultados"

credencial = DefaultAzureCredential()
language_client = TextAnalyticsClient(endpoint=ENDPOINT, credential=credencial)
translator_client = TextTranslationClient(endpoint=CS_ENDPOINT, credential=credencial)


def speech_config() -> speechsdk.SpeechConfig:
    return speechsdk.SpeechConfig(token_credential=credencial, endpoint=CS_ENDPOINT)


# ---------------------------------------------------------------- Azure Speech: voz a texto

def voz_a_texto(wav: Path, candidatos: list[str] | None = None, idioma: str | None = None) -> dict:
    """Transcribe un fichero WAV completo (reconocimiento continuo).

    Sin `idioma`, Speech detecta el idioma entre los `candidatos`. Devuelve el texto, el idioma
    detectado y la confianza de cada frase (formato de salida detallado).
    """
    cfg = speech_config()
    cfg.output_format = speechsdk.OutputFormat.Detailed
    audio = speechsdk.audio.AudioConfig(filename=str(wav))
    if idioma:
        cfg.speech_recognition_language = idioma
        rec = speechsdk.SpeechRecognizer(speech_config=cfg, audio_config=audio)
    else:
        auto = speechsdk.languageconfig.AutoDetectSourceLanguageConfig(languages=candidatos or IDIOMAS_VOZ)
        rec = speechsdk.SpeechRecognizer(speech_config=cfg, auto_detect_source_language_config=auto, audio_config=audio)

    frases, errores, fin = [], [], threading.Event()

    def reconocido(evt):
        r = evt.result
        if r.reason == speechsdk.ResultReason.RecognizedSpeech and r.text:
            detalle = json.loads(r.json)
            frases.append({
                "texto": r.text,
                "idioma": idioma or speechsdk.AutoDetectSourceLanguageResult(r).language,
                "confianza": round(detalle["NBest"][0]["Confidence"], 2),
            })

    def cancelado(evt):
        if evt.cancellation_details.reason == speechsdk.CancellationReason.Error:
            errores.append(evt.cancellation_details.error_details)
        fin.set()

    rec.recognized.connect(reconocido)
    rec.canceled.connect(cancelado)
    rec.session_stopped.connect(lambda evt: fin.set())
    rec.start_continuous_recognition_async().get()
    fin.wait(timeout=120)
    rec.stop_continuous_recognition_async().get()
    if errores:
        raise RuntimeError(f"Azure Speech: {errores[0]}")
    return {
        "texto": " ".join(f["texto"] for f in frases),
        "idioma": frases[0]["idioma"] if frases else None,
        "confianza_minima": min((f["confianza"] for f in frases), default=0.0),
        "frases": frases,
        "duracion_s": duracion_wav(wav),
    }


# ---------------------------------------------------------------- Azure Language: análisis de texto

def analizar_texto(texto: str, categorias_pii: list | None = PII_CATEGORIAS) -> dict:
    """Detecta el idioma, reconoce entidades y detecta datos personales (con texto anonimizado).

    `categorias_pii=None` usa todas las categorías del servicio (comportamiento por defecto).
    """
    det = language_client.detect_language(documents=[texto])[0]
    if det.is_error:
        raise RuntimeError(f"Azure Language: {det.error}")
    idioma = det.primary_language
    iso = idioma.iso6391_name

    ner = language_client.recognize_entities(documents=[texto], language=iso)[0]
    filtro = {"categories_filter": categorias_pii} if categorias_pii else {}
    pii = language_client.recognize_pii_entities(documents=[texto], language=iso, **filtro)[0]
    for doc in (ner, pii):
        if doc.is_error:
            raise RuntimeError(f"Azure Language: {doc.error}")

    def lista(entidades):
        return [{"texto": e.text, "categoria": e.category, "subcategoria": e.subcategory,
                 "confianza": round(e.confidence_score, 2)} for e in entidades]

    return {
        "idioma": {"nombre": idioma.name, "codigo": iso, "confianza": idioma.confidence_score},
        "entidades": lista(ner.entities),
        "pii": lista(pii.entities),
        "texto_anonimizado": pii.redacted_text,
    }


# ---------------------------------------------------------------- Azure Translator

def traducir(texto: str, destino: str, origen: str | None = None) -> dict:
    """Traduce `texto` a `destino`. Sin `origen`, Translator detecta el idioma."""
    r = translator_client.translate(body=[InputTextItem(text=texto)], to_language=[destino], from_language=origen)[0]
    det = r.detected_language
    return {
        "texto": r.translations[0].text,
        "origen": det.language if det else origen,
        "confianza_origen": det.score if det else None,
        "destino": destino,
    }


def datos_clave(texto: str) -> list[str]:
    """Códigos de pedido, correos, teléfonos y números: datos que una traducción nunca debe cambiar."""
    patrones = [r"\bCE-\d{5}\b", r"[\w.+-]+@[\w-]+\.[\w.]+", r"\+?\d[\d ]{6,}\d", r"\b\d+\b"]
    encontrados, ocupado = [], set()
    for p in patrones:
        for m in re.finditer(p, texto):
            posiciones = set(range(m.start(), m.end()))
            if not posiciones & ocupado:  # un número dentro de un código o teléfono ya encontrado no cuenta aparte
                ocupado |= posiciones
                encontrados.append(m.group().strip())
    return encontrados


def calidad_traduccion(original: str, traduccion: str, idioma_original: str, referencia: str | None = None) -> dict:
    """Tres comprobaciones automáticas de la calidad de una traducción.

    - chrF frente a una traducción de referencia hecha por una persona (si la hay).
    - Retrotraducción: se traduce el resultado al idioma original y se compara con el texto original.
    - Datos clave: los códigos, números y correos del original tienen que seguir en la traducción.
    chrF (F-score de n-gramas de caracteres, beta = 2) va de 0 a 1: 1 es un texto idéntico. Sirve para comparar
    traducciones del mismo texto, no como nota absoluta. Mi criterio de aceptación en las pruebas: 0,6 o más.
    """
    vuelta = traducir(traduccion, idioma_original)["texto"]
    claves = datos_clave(original)
    q = {
        "retrotraduccion": vuelta,
        "chrf_retrotraduccion": round(sentence_chrf(original, vuelta, beta=2.0), 2),
        "datos_clave": claves,
        "datos_perdidos": [d for d in claves if d not in traduccion],
    }
    if referencia:
        q["referencia"] = referencia
        q["chrf_referencia"] = round(sentence_chrf(referencia, traduccion, beta=2.0), 2)
    return q


# ---------------------------------------------------------------- Azure Speech: texto a voz

def elegir_voz(idioma: str) -> dict:
    """Pide a Speech las voces del idioma y elige la preferida; si no existe, la primera voz neuronal."""
    locale = LOCALE[idioma]
    synth = speechsdk.SpeechSynthesizer(speech_config=speech_config(), audio_config=None)
    voces = synth.get_voices_async(locale).get().voices
    nombres = [v.short_name for v in voces]
    preferida = VOZ_PREFERIDA.get(idioma)
    if preferida in nombres:
        voz = preferida
    else:
        voz = next(v.short_name for v in voces if v.voice_type == speechsdk.SynthesisVoiceType.OnlineNeural)
    return {"locale": locale, "voz": voz, "voces_disponibles": len(voces)}


def texto_a_voz(texto: str, idioma: str, salida: Path) -> dict:
    """Genera la respuesta hablada en un WAV de 24 kHz con la voz adecuada al idioma."""
    eleccion = elegir_voz(idioma)
    ssml = (
        f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{eleccion["locale"]}">'
        f'<voice name="{eleccion["voz"]}"><prosody rate="-5%">{escape(texto)}</prosody></voice></speak>'
    )
    cfg = speech_config()
    cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm)
    synth = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=speechsdk.audio.AudioOutputConfig(filename=str(salida)))
    r = synth.speak_ssml_async(ssml).get()
    del synth  # libera el fichero
    if r.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        raise RuntimeError(f"Azure Speech: {r.reason} {r.cancellation_details.error_details if r.cancellation_details else ''}")
    return {**eleccion, "ssml": ssml, "fichero": str(salida.relative_to(AQUI)), "duracion_s": duracion_wav(salida),
            "bytes": salida.stat().st_size}


# ---------------------------------------------------------------- utilidades

def duracion_wav(path: Path) -> float:
    with wave.open(str(path)) as w:
        return round(w.getnframes() / w.getframerate(), 1)


def normalizar(texto: str, unir_numeros: bool = False) -> list[str]:
    """Minúsculas y sin puntuación. Con `unir_numeros`, "06 12 34 56 78" y "0612345678" son la misma palabra."""
    texto = unicodedata.normalize("NFKC", texto.lower()).replace("’", "'")
    texto = re.sub(r"[^\w\s']", " ", texto)
    palabras = texto.split()
    if unir_numeros:
        unidas = []
        for p in palabras:
            if p.isdigit() and unidas and unidas[-1].isdigit():
                unidas[-1] += p
            else:
                unidas.append(p)
        palabras = unidas
    return palabras


def wer(referencia: str, hipotesis: str, unir_numeros: bool = False) -> float:
    """Word Error Rate: (sustituciones + borrados + inserciones) / palabras de la referencia."""
    ref, hip = normalizar(referencia, unir_numeros), normalizar(hipotesis, unir_numeros)
    d = list(range(len(hip) + 1))
    for i, r in enumerate(ref, 1):
        prev, d[0] = d[0], i
        for j, h in enumerate(hip, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r != h))
    return round(d[len(hip)] / max(len(ref), 1), 3)


def codigo_pedido(texto: str) -> str | None:
    """Extrae el código de pedido aunque la transcripción lo parta ("CE 50342", "C.E. 50342"...)."""
    m = re.search(r"\bC\.?\s?E\.?[\s-]?(\d[\d ]{3,6}\d)\b", texto, flags=re.IGNORECASE)
    return f"CE-{m.group(1).replace(' ', '')}" if m else None
