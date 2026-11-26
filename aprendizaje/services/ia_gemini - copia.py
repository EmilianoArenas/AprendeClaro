import base64
import importlib
import json
import os
import threading
import time

from aprendizaje.services.ia import ErrorIA


MODELO_POR_DEFECTO = 'gemini-3.8-flash'

# Si el modelo principal está saturado (errores 5xx), llegó a su límite de
# uso (429) o tarda demasiado, se intenta con este.
# GEMINI_MODELO_RESPALDO=ninguno lo desactiva.
MODELO_RESPALDO_POR_DEFECTO = 'gemini-3.5-flash'

# Tiempo máximo para el último modelo que se intenta.
TIEMPO_MAXIMO_MS = 90_000
# Cuando hay respaldo, al principal se le espera menos (GEMINI_ESPERA_PRINCIPAL).
ESPERA_PRINCIPAL_S = 45
# Un modelo que falló se salta durante este tiempo (GEMINI_ENFRIAMIENTO_MIN),
# así los reintentos y las siguientes tareas no vuelven a esperarlo.
ENFRIAMIENTO_MIN = 15
# "Alta demanda" suele ser un pico de segundos: el último modelo lo reintenta.
REINTENTOS = 3  # incluye el primer intento
CODIGOS_PARA_REINTENTAR = (500, 502, 503)

_saturados = {}
_candado = threading.Lock()


class _LimiteAlcanzado(ErrorIA):
    pass


def _entero_env(nombre, defecto):
    try:
        return int(os.environ.get(nombre, '') or defecto)
    except ValueError:
        return defecto


def espera_principal():
    return _entero_env('GEMINI_ESPERA_PRINCIPAL', ESPERA_PRINCIPAL_S)


def minutos_enfriamiento():
    return _entero_env('GEMINI_ENFRIAMIENTO_MIN', ENFRIAMIENTO_MIN)


def _marcar_saturado(nombre_modelo):
    with _candado:
        _saturados[nombre_modelo] = time.monotonic() + minutos_enfriamiento() * 60


def _esta_saturado(nombre_modelo):
    with _candado:
        return _saturados.get(nombre_modelo, 0) > time.monotonic()


def reiniciar_enfriamiento():
    with _candado:
        _saturados.clear()


def modelo():
    return os.environ.get('GEMINI_MODELO', '').strip() or MODELO_POR_DEFECTO


def modelos():
    principal = modelo()
    respaldo = (
        os.environ.get('GEMINI_MODELO_RESPALDO', '').strip()
        or MODELO_RESPALDO_POR_DEFECTO
    )
    if respaldo.lower() == 'ninguno' or respaldo == principal:
        return [principal]
    return [principal, respaldo]


def orden_de_intento():
    """Modelos a intentar, saltando los que fallaron hace poco."""
    candidatos = modelos()
    disponibles = [m for m in candidatos if not _esta_saturado(m)]
    # Si todos fallaron hace poco, se intentan igual (pudieron recuperarse).
    return disponibles or candidatos


def hay_clave():
    return bool(os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY'))


def _sdk():
    try:
        from google import genai
        from google.genai import errors, types
    except ImportError as error:
        raise ErrorIA(
            'Falta el paquete de Gemini. Ejecuta: pip install -r requirements.txt'
        ) from error

    return genai, types, errors


def _errores_de_red():
    clases = []

    for nombre in ('httpx2', 'httpx'):
        try:
            clases.append(importlib.import_module(nombre).TransportError)
        except (ImportError, AttributeError):
            pass

    return tuple(clases) or (OSError,)


def _errores_de_tiempo():
    clases = []

    for nombre in ('httpx2', 'httpx'):
        try:
            clases.append(importlib.import_module(nombre).TimeoutException)
        except (ImportError, AttributeError):
            pass

    return tuple(clases) or (TimeoutError,)


def obtener_cliente():
    genai, types, _ = _sdk()

    if not hay_clave():
        raise ErrorIA(
            'No se encontró la clave de Gemini. Define la variable de '
            'entorno GEMINI_API_KEY (se obtiene gratis en Google AI Studio).'
        )

    return genai.Client(http_options=types.HttpOptions(timeout=TIEMPO_MAXIMO_MS))


def _partes(contenido, types):
    if isinstance(contenido, str):
        return [types.Part.from_text(text=contenido)]

    partes = []

    for bloque in contenido:
        tipo = bloque.get('type') if isinstance(bloque, dict) else None

        if tipo == 'text':
            partes.append(types.Part.from_text(text=bloque['text']))

        elif tipo == 'image' and bloque['source'].get('type') == 'base64':
            partes.append(types.Part.from_bytes(
                data=base64.b64decode(bloque['source']['data']),
                mime_type=bloque['source']['media_type'],
            ))

        else:
            raise ErrorIA(f'Contenido no compatible con Gemini: {tipo!r}')

    return partes


def convertir_mensajes(mensajes, types):
    return [
        types.Content(
            role='model' if mensaje['role'] == 'assistant' else 'user',
            parts=_partes(mensaje['content'], types),
        )
        for mensaje in mensajes
    ]


def solicitar_json(system, mensajes, esquema, esfuerzo='high'):
    _, types, errors = _sdk()
    cliente = obtener_cliente()
    candidatos = orden_de_intento()

    for posicion, nombre_modelo in enumerate(candidatos):
        hay_otro = posicion < len(candidatos) - 1
        limite_ms = espera_principal() * 1000 if hay_otro else TIEMPO_MAXIMO_MS
        try:
            respuesta = _generar(
                cliente, nombre_modelo, system, mensajes, esquema, types, errors, limite_ms,
                # El último modelo reintenta los picos de demanda; el principal
                # no, para pasar rápido al respaldo.
                reintentar=not hay_otro,
            )
            break
        except errors.ServerError as error:
            _marcar_saturado(nombre_modelo)
            if hay_otro:
                continue
            raise ErrorIA(
                f'Error del servidor de Gemini ({error.code}). Inténtalo más tarde.'
            ) from error
        except _errores_de_tiempo() as error:
            _marcar_saturado(nombre_modelo)
            if hay_otro:
                continue
            raise ErrorIA(
                'Gemini tardó demasiado en responder. Inténtalo más tarde.'
            ) from error
        except _LimiteAlcanzado:
            _marcar_saturado(nombre_modelo)
            if hay_otro:
                continue
            raise

    return _leer_respuesta(respuesta, types)


def _generar(cliente, nombre_modelo, system, mensajes, esquema, types, errors,
             limite_ms=TIEMPO_MAXIMO_MS, reintentar=False):
    reintentos = types.HttpRetryOptions(
        attempts=REINTENTOS,
        initial_delay=3.0,
        max_delay=10.0,
        http_status_codes=list(CODIGOS_PARA_REINTENTAR),
    ) if reintentar else None

    try:
        return cliente.models.generate_content(
            model=nombre_modelo,
            contents=convertir_mensajes(mensajes, types),
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type='application/json',
                response_json_schema=esquema,
                http_options=types.HttpOptions(timeout=limite_ms, retry_options=reintentos),
            ),
        )

    except errors.ClientError as error:
        if error.code in (401, 403) or 'API key' in str(error.message):
            raise ErrorIA(
                'La clave de Gemini no es válida. Revisa GEMINI_API_KEY.'
            ) from error

        if error.code == 429:
            raise _LimiteAlcanzado(
                'Se alcanzó el límite gratuito de Gemini. Espera un minuto '
                '(o hasta mañana si fue el límite diario) e inténtalo de nuevo.'
            ) from error

        if error.code == 404:
            raise ErrorIA(
                f'Gemini no reconoce el modelo "{nombre_modelo}". '
                'Revisa la variable GEMINI_MODELO.'
            ) from error

        raise ErrorIA(f'Gemini rechazó la solicitud: {error.message}') from error

    except errors.ServerError:
        raise

    except errors.APIError as error:
        raise ErrorIA(f'Error de Gemini: {error.message}') from error

    except _errores_de_tiempo():
        raise

    except _errores_de_red() as error:
        raise ErrorIA(
            'No se pudo conectar con Gemini. Revisa tu conexión a internet.'
        ) from error


def _leer_respuesta(respuesta, types):
    bloqueo = getattr(respuesta.prompt_feedback, 'block_reason', None)

    if bloqueo:
        raise ErrorIA(
            f'Gemini bloqueó la solicitud ({getattr(bloqueo, "name", bloqueo)}). '
            'Revisa el tema del nivel.'
        )

    if not respuesta.candidates:
        raise ErrorIA('Gemini no devolvió ninguna respuesta.')

    razon = respuesta.candidates[0].finish_reason

    if razon == types.FinishReason.MAX_TOKENS:
        raise ErrorIA(
            'La respuesta de Gemini quedó incompleta (se alcanzó el máximo de tokens).'
        )

    if razon not in (None, types.FinishReason.STOP, types.FinishReason.FINISH_REASON_UNSPECIFIED):
        raise ErrorIA(
            f'Gemini no terminó la respuesta ({getattr(razon, "name", razon)}). '
            'Revisa el tema del nivel.'
        )

    texto = respuesta.text

    if not texto:
        raise ErrorIA('La respuesta de Gemini no contiene texto.')

    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as error:
        raise ErrorIA('La respuesta de Gemini no es un JSON válido.') from error

    return datos, texto
