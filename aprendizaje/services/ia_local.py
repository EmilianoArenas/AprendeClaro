"""
Modelo de IA propio con Ollama (https://ollama.com), por ejemplo en una laptop
con tarjeta gráfica dentro de la misma red.

Todavía no se usa: se activa con IA_PROVEEDOR=local en el .env.
Guía paso a paso: docs/modelo_local.md

Variables del .env:
    OLLAMA_URL       Dirección de Ollama. Por defecto http://localhost:11434
                     (otra laptop: http://192.168.x.x:11434).
    OLLAMA_MODELO    Modelo descargado con "ollama pull <modelo>". Obligatorio.
    OLLAMA_TIEMPO_MAXIMO  Segundos máximos por respuesta (por defecto 300).
"""

import json
import os
import re

import requests

from aprendizaje.services.ia import ErrorIA

URL_POR_DEFECTO = 'http://localhost:11434'
TIEMPO_MAXIMO_POR_DEFECTO = 300  # segundos; un modelo local puede ser lento
TEMPERATURA_POR_DEFECTO = 0.5
NUM_CTX_POR_DEFECTO = 2048

# Algunos modelos de razonamiento (p. ej. DeepSeek-R1) escriben su
# "pensamiento" antes de la respuesta.
_PENSAMIENTO = re.compile(r'^\s*<think>.*?</think>\s*', re.DOTALL)


def url():
    return (os.environ.get('OLLAMA_URL', '').strip() or URL_POR_DEFECTO).rstrip('/')


def modelo():
    return os.environ.get('OLLAMA_MODELO', '').strip() or '(sin modelo)'


def tiempo_maximo():
    try:
        return int(os.environ.get('OLLAMA_TIEMPO_MAXIMO', '') or TIEMPO_MAXIMO_POR_DEFECTO)
    except ValueError:
        return TIEMPO_MAXIMO_POR_DEFECTO


def num_ctx():
    try:
        return int(os.environ.get('OLLAMA_NUM_CTX', '') or NUM_CTX_POR_DEFECTO)
    except ValueError:
        return NUM_CTX_POR_DEFECTO


def temperatura():
    try:
        return float(os.environ.get('OLLAMA_TEMPERATURA', '') or TEMPERATURA_POR_DEFECTO)
    except ValueError:
        return TEMPERATURA_POR_DEFECTO


def _headers():
    clave = os.environ.get('OLLAMA_API_KEY', '').strip()
    return {'Authorization': f'Bearer {clave}'} if clave else {}


def _exigir_modelo():
    nombre = os.environ.get('OLLAMA_MODELO', '').strip()
    if not nombre:
        raise ErrorIA(
            'Falta elegir el modelo local. Agrega OLLAMA_MODELO=<modelo> al '
            '.env (el mismo que descargaste con "ollama pull").'
        )
    return nombre


def _sin_conexion():
    return ErrorIA(
        f'No se pudo conectar con el modelo local en {url()}. Revisa que la '
        'laptop esté encendida, en la misma red y con Ollama abierto.'
    )


def convertir_mensajes(system, mensajes):
    """
    Convierte los mensajes del generador (texto y, a veces, imágenes en
    base64) al formato de Ollama.
    """
    resultado = [{'role': 'system', 'content': system}]

    for mensaje in mensajes:
        contenido = mensaje['content']
        convertido = {'role': 'assistant' if mensaje['role'] == 'assistant' else 'user'}

        if isinstance(contenido, str):
            convertido['content'] = contenido
        else:
            textos, imagenes = [], []
            for bloque in contenido:
                tipo = bloque.get('type') if isinstance(bloque, dict) else None
                if tipo == 'text':
                    textos.append(bloque['text'])
                elif tipo == 'image' and bloque['source'].get('type') == 'base64':
                    imagenes.append(bloque['source']['data'])
                else:
                    raise ErrorIA(f'Contenido no compatible con el modelo local: {tipo!r}')
            convertido['content'] = '\n\n'.join(textos)
            if imagenes:
                # Solo los modelos con visión entienden imágenes.
                convertido['images'] = imagenes

        resultado.append(convertido)

    return resultado


def solicitar_json(system, mensajes, esquema, esfuerzo='high'):
    nombre = _exigir_modelo()

    cuerpo = {
        'model': nombre,
        'messages': convertir_mensajes(system, mensajes),
        'format': esquema,          # salida estructurada con el mismo esquema JSON
        'stream': False,
        'keep_alive': '10m',        # deja el modelo cargado entre reintentos
        'options': {
            'temperature': temperatura(),
            'num_ctx': num_ctx(),
        },
    }

    try:
        respuesta = requests.post(
            f'{url()}/api/chat',
            json=cuerpo,
            headers=_headers(),
            timeout=tiempo_maximo(),
        )
    except requests.Timeout as error:
        raise ErrorIA(
            f'El modelo local tardó más de {tiempo_maximo()} segundos. Prueba '
            'un modelo más pequeño o sube OLLAMA_TIEMPO_MAXIMO.'
        ) from error
    except requests.ConnectionError as error:
        raise _sin_conexion() from error
    except requests.RequestException as error:
        raise ErrorIA(f'Error al hablar con el modelo local: {error}') from error

    if respuesta.status_code != 200:
        try:
            detalle = respuesta.json().get('error', '')
        except ValueError:
            detalle = respuesta.text[:200]

        if respuesta.status_code == 404 or 'not found' in detalle.lower():
            raise ErrorIA(
                f'El modelo "{nombre}" no está descargado en la laptop. '
                f'Ejecuta allá: ollama pull {nombre}'
            )
        raise ErrorIA(f'El modelo local respondió con error ({respuesta.status_code}): {detalle}')

    try:
        datos = respuesta.json()
    except ValueError as error:
        raise ErrorIA('El modelo local devolvió una respuesta inválida.') from error

    if datos.get('done_reason') == 'length':
        raise ErrorIA(
            'La respuesta del modelo local quedó incompleta (se alcanzó el '
            'máximo de texto). Pide menos preguntas o usa otro modelo.'
        )

    texto = _PENSAMIENTO.sub('', (datos.get('message') or {}).get('content', '')).strip()

    if not texto:
        raise ErrorIA('El modelo local no devolvió texto.')

    try:
        return json.loads(texto), texto
    except json.JSONDecodeError as error:
        raise ErrorIA('La respuesta del modelo local no es un JSON válido.') from error


def diagnostico():
    """
    Revisa la conexión con Ollama y si el modelo está descargado.
    Devuelve (ok, mensaje). Lo usa el comando "probar_ia".
    """
    try:
        respuesta = requests.get(f'{url()}/api/tags', headers=_headers(), timeout=5)
        respuesta.raise_for_status()
    except requests.RequestException:
        return False, str(_sin_conexion())

    disponibles = [m.get('name', '') for m in respuesta.json().get('models', [])]
    nombre = os.environ.get('OLLAMA_MODELO', '').strip()

    if not nombre:
        return False, (
            'Ollama responde, pero falta OLLAMA_MODELO en el .env. '
            f'Modelos descargados: {", ".join(disponibles) or "ninguno"}.'
        )

    # "qwen:4b" coincide con "qwen:4b"; "qwen" coincide con "qwen:latest".
    if not any(d == nombre or d == f'{nombre}:latest' for d in disponibles):
        return False, (
            f'Ollama responde, pero el modelo "{nombre}" no está descargado. '
            f'Ejecuta: ollama pull {nombre}. '
            f'Descargados: {", ".join(disponibles) or "ninguno"}.'
        )

    return True, f'Ollama responde en {url()} y el modelo "{nombre}" está listo.'
