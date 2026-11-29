"""
Voz del pollito (texto a voz).

- El texto se normaliza aquí (sin emojis y con la pronunciación de las
  palabras en inglés adaptada para una voz en español), así la caché usa
  siempre la misma clave y los audios se pueden pregenerar con
  ``python manage.py pregenerar_voces``.
- Proveedor por defecto: Edge TTS (rápido y gratuito, ~2 s por frase nueva).
  Se puede elegir otro con VOZ_PROVEEDOR=gemini|elevenlabs en el .env;
  si falla o tarda demasiado, se usa Edge como respaldo.
- Todo audio generado se guarda en MEDIA_ROOT/voces y se reutiliza.
"""

import asyncio
import base64
import hashlib
import os
import re
import struct
from pathlib import Path

import requests
from django.conf import settings

try:
    import edge_tts
except ImportError:
    edge_tts = None


VERSION_CACHE = 'v9'
LONGITUD_MAXIMA = 600

VOZ_EDGE_POR_DEFECTO = 'es-MX-DaliaNeural'
PITCH_EDGE_POR_DEFECTO = '+12Hz'
RATE_EDGE_POR_DEFECTO = '-4%'
TIEMPO_MAXIMO_EDGE = 8  # segundos

VOZ_ELEVENLABS_POR_DEFECTO = 'jBpfuIE2acCO8z3wKNLl'
TIEMPO_MAXIMO_ELEVENLABS = 8  # segundos

MODELO_GEMINI_TTS = 'gemini-3.8-flash-lite-tts'
VOZ_GEMINI_POR_DEFECTO = 'Leda'
TIEMPO_MAXIMO_GEMINI = 10  # segundos


# ---------------------------------------------------------------------------
# Normalización del texto
# ---------------------------------------------------------------------------

_EMOJIS = re.compile(
    '['
    '\U0001F000-\U0001FAFF'
    '←-⇿'
    '⌀-⏿'
    '☀-➿'
    '⬀-⯿'
    '️‍⃣'
    '©®‼⁉™ℹ〰〽㊗㊙'
    ']'
)

_SE_PRONUNCIA = re.compile(
    r'''\(\s*se pronuncia\s*[«"']?[^»"')]*[»"']?\s*\)''',
    re.IGNORECASE,
)

FONETICA_FRASES = [
    ("i'm fine, thank you", 'áim fáin, zénkiu'),
    ('i am six years old', 'ái am siks íers old'),
    ('my name is ana', 'mái néim is ana'),
    ('my name is', 'mái néim is'),
    ('how are you', 'jáu ar iú'),
    ('i like ice cream', 'ái láik áis crim'),
    ('i like apples', 'ái láik ápols'),
    ('i like dogs', 'ái láik dogs'),
    ('i want water', 'ái uánt uáter'),
    ('i have a dog', 'ái jav a dog'),
    ('wash your hands', 'uash iór jands'),
    ('open the door', 'ópen de dor'),
    ('see you later', 'si iú léiter'),
    ('i love you', 'ái lov iú'),
    ("i'm hungry", 'áim jángri'),
    ('i am happy', 'ái am jápi'),
    ('i am sad', 'ái am sad'),
    ('i am six', 'ái am siks'),
    ("i'm six", 'áim siks'),
    ("it's sunny", 'its sáni'),
    ("let's play", 'lets pléi'),
    ('sit down', 'sit dáun'),
    ('stand up', 'stand ap'),
    ('good morning', 'gud mórnin'),
    ('good night', 'gud náit'),
    ('good job', 'gud yob'),
    ('thank you', 'zénkiu'),
    ('ice cream', 'áis crim'),
    ('teddy bear', 'tédi ber'),
]

FONETICA_PALABRAS = {
    'hello': 'jelóu', 'goodbye': 'gudbái', 'bye': 'bái', 'please': 'plis',
    'yes': 'iés', 'sorry': 'sóri', 'friend': 'frend', 'teacher': 'tícher',
    'girl': 'guerl', 'boy': 'bói',
    'one': 'uán', 'two': 'tu', 'three': 'zri', 'tree': 'tri', 'four': 'for',
    'five': 'fáiv', 'six': 'siks', 'seven': 'séven', 'eight': 'éit',
    'eighteen': 'eitín', 'nine': 'náin', 'eleven': 'iléven',
    'blue': 'blu', 'green': 'grin', 'yellow': 'iélou', 'black': 'blak',
    'white': 'uáit', 'pink': 'pink', 'orange': 'óranch', 'purple': 'pérpol',
    'brown': 'bráun', 'gray': 'gréi',
    'dog': 'dog', 'dogs': 'dogs', 'cat': 'kat', 'bird': 'berd', 'fish': 'fish',
    'frog': 'frog', 'cow': 'cáu', 'horse': 'jors', 'duck': 'dak', 'pig': 'pig',
    'lion': 'láion', 'tiger': 'táiguer', 'monkey': 'mónki', 'snake': 'snéik',
    'rabbit': 'rábit', 'bear': 'ber', 'elephant': 'élefant', 'giraffe': 'yiráf',
    'meow': 'miáu', 'woof': 'gúf',
    'mom': 'mam', 'dad': 'dad', 'sister': 'síster', 'brother': 'bróder',
    'grandma': 'grándma', 'grandpa': 'grándpa', 'baby': 'béibi',
    'family': 'fámili', 'aunt': 'ant', 'uncle': 'ánkol', 'cousin': 'cásin',
    'pencil': 'pénsil', 'book': 'buk', 'chair': 'cher', 'table': 'téibol',
    'door': 'dor', 'bag': 'bag', 'pen': 'pen', 'backpack': 'bákpak',
    'scissors': 'sísors', 'eraser': 'iréiser', 'ruler': 'rúler', 'glue': 'glu',
    'crayons': 'créions', 'notebook': 'nóutbuk', 'school': 'skul',
    'head': 'jed', 'hand': 'jand', 'hands': 'jands', 'foot': 'fut',
    'feet': 'fit', 'eyes': 'áis', 'nose': 'nóus', 'mouth': 'máuz',
    'ears': 'írs', 'arm': 'arm', 'leg': 'leg', 'hair': 'jer',
    'fingers': 'fínguers', 'toes': 'tóus', 'teeth': 'tiz',
    'water': 'uáter', 'milk': 'milk', 'juice': 'yus', 'bread': 'bred',
    'egg': 'eg', 'cheese': 'chis', 'cake': 'kéik', 'rice': 'ráis',
    'soup': 'sup', 'chicken': 'chíken', 'cookie': 'cúki', 'food': 'fud',
    'good': 'gud',
    'apple': 'ápol', 'apples': 'ápols', 'banana': 'banána',
    'strawberry': 'stróberri', 'cherry': 'chérri', 'lemon': 'lémon',
    'melon': 'mélon', 'grapes': 'gréips', 'carrot': 'kárrot', 'corn': 'korn',
    'potato': 'potéito', 'tomato': 'toméito', 'watermelon': 'uátermelon',
    'pineapple': 'páinapol', 'pear': 'per', 'lettuce': 'létus',
    'ball': 'bol', 'doll': 'dol', 'car': 'kar', 'kite': 'káit',
    'balloon': 'balún', 'shirt': 'shert', 'shoes': 'shus', 'hat': 'jat',
    'dress': 'dres', 'pants': 'pants', 'socks': 'soks', 'jacket': 'yáket',
    'shorts': 'shorts', 'sandals': 'sándals',
    'happy': 'jápi', 'sad': 'sad', 'like': 'láik', 'play': 'pléi',
    'sunny': 'sáni',
}

_LETRAS = 'a-záéíóúüñ'
_PATRONES_FRASES = [
    (
        re.compile(
            rf'(^|[^{_LETRAS}]){re.escape(frase)}(?=[^{_LETRAS}]|$)',
            re.IGNORECASE,
        ),
        fonetica,
    )
    for frase, fonetica in FONETICA_FRASES
]
_PALABRA = re.compile(r'[a-zA-ZáéíóúÁÉÍÓÚüÜñÑ]+')


# Ajustes puntuales solo para palabras en inglés que es-MX-DaliaNeural
# no pronuncie bien de forma directa (se pueden afinar al probarlas).
AJUSTES_DALIA = {}


def limpiar_texto_base(texto):
    """Limpia emojis, guiones y notas de pronunciación sin alterar el idioma."""
    resultado = _EMOJIS.sub('', texto or '')
    resultado = re.sub(r'_+', ' … ', resultado)
    resultado = _SE_PRONUNCIA.sub('', resultado)
    resultado = resultado.replace('«', '').replace('»', '')
    resultado = re.sub(r'\s+', ' ', resultado).strip()
    return re.sub(r'\s+([.,!?;:])', r'\1', resultado)


def preparar_texto_edge(texto):
    """Prepara el texto para es-MX-DaliaNeural conservando el inglés directo."""
    resultado = limpiar_texto_base(texto)
    if AJUSTES_DALIA:
        resultado = _PALABRA.sub(
            lambda m: AJUSTES_DALIA.get(m.group(0).lower(), m.group(0)),
            resultado,
        )
    return resultado


def normalizar_texto(texto):
    """Prepara el texto tal como lo va a pronunciar el pollito (respaldo)."""
    resultado = limpiar_texto_base(texto)

    for patron, fonetica in _PATRONES_FRASES:
        resultado = patron.sub(lambda m, f=fonetica: m.group(1) + f, resultado)

    resultado = _PALABRA.sub(
        lambda m: FONETICA_PALABRAS.get(m.group(0).lower(), m.group(0)),
        resultado,
    )

    return re.sub(r'\s+', ' ', resultado).strip()


# ---------------------------------------------------------------------------
# Configuración y caché
# ---------------------------------------------------------------------------

_env_cargado = False


def _cargar_env():
    global _env_cargado
    if _env_cargado:
        return
    ruta_env = Path(getattr(settings, 'BASE_DIR', '.')) / '.env'
    if ruta_env.exists():
        for linea in ruta_env.read_text(encoding='utf-8').splitlines():
            linea = linea.strip()
            if linea and not linea.startswith('#') and '=' in linea:
                k, v = linea.split('=', 1)
                valor = v.strip().strip('"').strip("'")
                if valor:
                    os.environ.setdefault(k.strip(), valor)
    _env_cargado = True


def _carpeta_cache():
    ruta = Path(getattr(settings, 'MEDIA_ROOT', 'media')) / 'voces'
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta


def _config_edge():
    voz = os.environ.get('POLLITO_VOZ', '').strip() or VOZ_EDGE_POR_DEFECTO
    pitch = os.environ.get('POLLITO_PITCH', '').strip() or PITCH_EDGE_POR_DEFECTO
    rate = os.environ.get('POLLITO_RATE', '').strip() or RATE_EDGE_POR_DEFECTO
    return voz, pitch, rate


def proveedor_activo():
    _cargar_env()
    preferido = os.environ.get('VOZ_PROVEEDOR', '').strip().lower()
    if preferido == 'gemini' and (
        os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')
    ):
        return 'gemini'
    if preferido == 'elevenlabs' and os.environ.get('ELEVENLABS_API_KEY'):
        return 'elevenlabs'
    return 'edge'


def _firma_voz(proveedor):
    if proveedor == 'gemini':
        return os.environ.get('GEMINI_VOZ', '').strip() or VOZ_GEMINI_POR_DEFECTO
    if proveedor == 'elevenlabs':
        return (
            os.environ.get('ELEVENLABS_VOICE_ID', '').strip()
            or VOZ_ELEVENLABS_POR_DEFECTO
        )
    return '|'.join(_config_edge())


def _clave_cache(texto_normalizado, proveedor):
    base = f'{VERSION_CACHE}|{proveedor}|{_firma_voz(proveedor)}|{texto_normalizado}'
    return hashlib.sha256(base.encode('utf-8')).hexdigest()[:24]


def _extension(datos):
    return 'wav' if datos[:4] == b'RIFF' else 'mp3'


def _leer_cache(clave):
    carpeta = _carpeta_cache()
    for ext in ('mp3', 'wav'):
        archivo = carpeta / f'{clave}.{ext}'
        if archivo.exists():
            datos = archivo.read_bytes()
            if datos:
                return datos
    return None


def _guardar_cache(clave, datos):
    try:
        (_carpeta_cache() / f'{clave}.{_extension(datos)}').write_bytes(datos)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Proveedores
# ---------------------------------------------------------------------------

def _ajustar_frecuencia_wav(wav_bytes, factor=1.14):
    if len(wav_bytes) < 44 or wav_bytes[:4] != b'RIFF':
        return wav_bytes

    frecuencia_actual = struct.unpack_from('<I', wav_bytes, 24)[0]
    block_align = struct.unpack_from('<H', wav_bytes, 32)[0]
    nueva_frecuencia = int(frecuencia_actual * factor)
    nuevo_byte_rate = nueva_frecuencia * block_align

    mutable = bytearray(wav_bytes)
    struct.pack_into('<I', mutable, 24, nueva_frecuencia)
    struct.pack_into('<I', mutable, 28, nuevo_byte_rate)
    return bytes(mutable)


def _sintetizar_elevenlabs(texto):
    api_key = os.environ.get('ELEVENLABS_API_KEY', '').strip()
    if not api_key:
        return None

    voice_id = (
        os.environ.get('ELEVENLABS_VOICE_ID', '').strip()
        or VOZ_ELEVENLABS_POR_DEFECTO
    )
    url = f'https://api.elevenlabs.io/v1/text-to-speech/{voice_id}'
    headers = {
        'xi-api-key': api_key,
        'Content-Type': 'application/json',
        'Accept': 'audio/mpeg',
    }
    payload = {
        'text': texto,
        'model_id': 'eleven_multilingual_v2',
        'voice_settings': {
            'stability': 0.38,
            'similarity_boost': 0.82,
            'style': 0.65,
            'use_speaker_boost': True,
        },
    }
    try:
        resp = requests.post(
            url, json=payload, headers=headers, timeout=TIEMPO_MAXIMO_ELEVENLABS
        )
    except requests.RequestException:
        return None
    if resp.status_code == 200 and resp.content:
        return resp.content
    return None


def _sintetizar_gemini(texto):
    api_key = (
        os.environ.get('GEMINI_API_KEY', '').strip()
        or os.environ.get('GOOGLE_API_KEY', '').strip()
    )
    if not api_key:
        return None

    try:
        from google import genai
        from google.genai import types

        cliente = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=TIEMPO_MAXIMO_GEMINI * 1000),
        )
        voz = os.environ.get('GEMINI_VOZ', '').strip() or VOZ_GEMINI_POR_DEFECTO

        interaccion = cliente.interactions.create(
            model=MODELO_GEMINI_TTS,
            input=texto,
            api_version='v1beta',
            response_modalities=['audio'],
            generation_config={
                'speech_config': [
                    {
                        'voice': voz,
                        'language': 'es-MX',
                    }
                ]
            },
        )
        audio = getattr(interaccion, 'output_audio', None)
        if audio and getattr(audio, 'data', None):
            wav_bytes = (
                base64.b64decode(audio.data)
                if isinstance(audio.data, str)
                else bytes(audio.data)
            )
            return _ajustar_frecuencia_wav(wav_bytes, factor=1.14)
    except Exception:
        pass

    return None


async def _edge_async(texto):
    voz, pitch, rate = _config_edge()
    comunicador = edge_tts.Communicate(texto, voice=voz, pitch=pitch, rate=rate)
    fragmentos = []
    async for bloque in comunicador.stream():
        if bloque.get('type') == 'audio':
            fragmentos.append(bloque['data'])
    return b''.join(fragmentos)


async def _edge_con_limite(texto):
    return await asyncio.wait_for(_edge_async(texto), timeout=TIEMPO_MAXIMO_EDGE)


def _sintetizar_edge(texto):
    if edge_tts is None:
        return None
    try:
        return asyncio.run(_edge_con_limite(texto)) or None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------

def sintetizar_audio(texto, idioma='es-MX'):
    """
    Devuelve ``(audio_bytes | None, texto_normalizado)``.
    """
    texto_edge = preparar_texto_edge(texto)
    es_ingles = (idioma or '').lower().startswith('en')
    normalizado = texto_edge if es_ingles else normalizar_texto(texto)
    if not texto_edge or len(texto_edge) > LONGITUD_MAXIMA:
        return None, normalizado

    proveedor = proveedor_activo()
    texto_clave = texto_edge if proveedor == 'edge' else normalizado
    clave = _clave_cache(texto_clave, proveedor)

    datos = _leer_cache(clave)
    if datos:
        return datos, normalizado

    if proveedor == 'elevenlabs':
        datos = _sintetizar_elevenlabs(texto_edge)
    elif proveedor == 'gemini':
        datos = _sintetizar_gemini(normalizado)

    if not datos and proveedor != 'edge':
        clave = _clave_cache(texto_edge, 'edge')
        datos = _leer_cache(clave)
        if datos:
            return datos, normalizado

    if not datos:
        datos = _sintetizar_edge(texto_edge)

    if not datos:
        return None, normalizado

    _guardar_cache(clave, datos)
    return datos, normalizado


def esta_en_cache(texto, idioma='es-MX'):
    texto_edge = preparar_texto_edge(texto)
    if not texto_edge:
        return True
    proveedor = proveedor_activo()
    texto_clave = texto_edge if proveedor == 'edge' else normalizar_texto(texto)
    return _leer_cache(_clave_cache(texto_clave, proveedor)) is not None


async def _pregenerar_async(textos, concurrencia, al_avanzar):
    semaforo = asyncio.Semaphore(concurrencia)

    async def uno(texto):
        async with semaforo:
            for intento in range(3):
                try:
                    datos = await _edge_con_limite(texto)
                except Exception:
                    datos = None
                if datos:
                    _guardar_cache(_clave_cache(texto, 'edge'), datos)
                    al_avanzar(texto, True)
                    return True
                await asyncio.sleep(1 + intento)
            al_avanzar(texto, False)
            return False

    return await asyncio.gather(*(uno(t) for t in textos))


def pregenerar_edge(textos, concurrencia=6, al_avanzar=lambda texto, ok: None):
    """
    Genera en paralelo (con Edge) los audios que aún no estén en caché.
    Devuelve (generados, fallidos).
    """
    _cargar_env()
    if edge_tts is None:
        raise RuntimeError('edge-tts no está instalado.')

    faltantes = []
    vistos = set()
    for entrada in textos:
        texto = entrada[0] if isinstance(entrada, tuple) else entrada
        texto_edge = preparar_texto_edge(texto)
        if (
            texto_edge
            and len(texto_edge) <= LONGITUD_MAXIMA
            and texto_edge not in vistos
            and _leer_cache(_clave_cache(texto_edge, 'edge')) is None
        ):
            vistos.add(texto_edge)
            faltantes.append(texto_edge)

    if not faltantes:
        return 0, 0

    resultados = asyncio.run(
        _pregenerar_async(faltantes, concurrencia, al_avanzar)
    )
    generados = sum(1 for r in resultados if r)
    return generados, len(resultados) - generados
