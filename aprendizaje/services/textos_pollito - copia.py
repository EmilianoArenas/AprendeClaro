import base64
import copy
import json
import mimetypes

from pathlib import Path

from aprendizaje.services import ia
from aprendizaje.services.generador_preguntas import (
    ErrorGeneracion,
    validar_textos_pollito,
)


MAX_BYTES_IMAGEN = 3 * 1024 * 1024

SYSTEM = """\
Eres parte del equipo pedagógico de AprendeClaro, una app educativa para \
una niña mexicana de 6 años con TDAH diagnosticado. Una mascota, un \
pollito, la acompaña en cada pregunta y nunca la castiga:

1. Si se equivoca la primera vez, el pollito dice una PISTA y ella vuelve \
a intentarlo.
2. Si se equivoca otra vez, el pollito dice una EXPLICACIÓN que enseña la \
respuesta; después la app marca la respuesta correcta y ella la toca.

Tu tarea es escribir la pista y la explicación de preguntas que ya existen. \
No cambies las preguntas: solo escribe lo que dice el pollito. Un adulto \
revisará tu borrador antes de que la niña lo escuche.

Pista ("pista"):
- Una frase corta y cálida que la ayude a pensar, sin decir la respuesta. \
Por ejemplo: "¡Casi! Toca cada manzana con tu dedo mientras cuentas."
- Si hay imagen, puedes referirte a lo que se ve en ella.

Explicación ("explicacion"):
- Máximo 2 frases cortas que muestren cómo llegar a la respuesta (por \
ejemplo, contando juntos) y digan cuál es.
- No empieces felicitando ("¡Muy bien!", "¡Correcto!"), porque se dice \
después de un error. La app agrega sola la instrucción para continuar.
- Si la explicación actual tiene errores o es confusa, corrígela.

Para las dos:
- Español de México, palabras sencillas y frases que suenen naturales en \
voz alta: el pollito las lee con una voz sintética.
- Nunca uses "incorrecto", "mal", "error", "te equivocaste" ni "fallaste": \
equivocarse es parte de aprender.
- No uses emojis: la voz no los lee.
"""


def esquema():
    return {
        'type': 'object',
        'properties': {
            'textos': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'codigo': {'type': 'string'},
                        'pista': {'type': 'string'},
                        'explicacion': {'type': 'string'},
                    },
                    'required': ['codigo', 'pista', 'explicacion'],
                    'additionalProperties': False,
                },
            },
        },
        'required': ['textos'],
        'additionalProperties': False,
    }


def respuesta_de(pregunta):
    respuesta = str(pregunta.get('respuesta_esperada', '')).strip()

    if respuesta:
        return respuesta

    for opcion in pregunta.get('opciones', []):
        if opcion.get('es_correcta'):
            return str(opcion.get('texto', '')).strip()

    return ''


def _bloque_imagen(ruta):
    tipo, _ = mimetypes.guess_type(ruta.name)

    if (
        tipo not in ('image/png', 'image/jpeg', 'image/gif', 'image/webp')
        or not ruta.is_file()
        or ruta.stat().st_size > MAX_BYTES_IMAGEN
    ):
        return None

    return {
        'type': 'image',
        'source': {
            'type': 'base64',
            'media_type': tipo,
            'data': base64.standard_b64encode(ruta.read_bytes()).decode('utf-8'),
        },
    }


def construir_contenido(preguntas, materia_nombre, titulo_nivel, media_root=None):
    bloques = [{
        'type': 'text',
        'text': (
            f'Materia: {materia_nombre}\n'
            f'Nivel: "{titulo_nivel}"\n\n'
            f'Estas son las {len(preguntas)} preguntas del nivel:'
        ),
    }]

    for pregunta in preguntas:
        resumen = {
            'codigo': pregunta['codigo'],
            'enunciado': pregunta['enunciado'],
            'tipo': pregunta['tipo'],
            'respuesta_correcta': respuesta_de(pregunta),
            'opciones': [o.get('texto', '') for o in pregunta.get('opciones', [])],
            'explicacion_actual': pregunta.get('explicacion', ''),
        }

        bloques.append({
            'type': 'text',
            'text': json.dumps(resumen, ensure_ascii=False),
        })

        if pregunta.get('imagen') and media_root:
            imagen = _bloque_imagen(Path(media_root) / pregunta['imagen'])

            if imagen:
                bloques.append({
                    'type': 'text',
                    'text': f'Imagen que ve la niña en {pregunta["codigo"]}:',
                })
                bloques.append(imagen)

    bloques.append({
        'type': 'text',
        'text': (
            'Escribe la pista y la explicación del pollito para cada una de '
            f'las {len(preguntas)} preguntas, usando su mismo "codigo".'
        ),
    })

    return bloques


def validar(textos, preguntas):
    errores = []
    por_codigo = {p['codigo']: p for p in preguntas}
    vistos = set()

    for texto in textos:
        codigo = texto.get('codigo')

        if codigo not in por_codigo:
            errores.append(f'El código {codigo!r} no existe en el nivel.')
            continue

        if codigo in vistos:
            errores.append(f'{codigo}: aparece más de una vez.')
            continue

        vistos.add(codigo)

        errores.extend(validar_textos_pollito(
            codigo,
            texto.get('pista', '').strip(),
            texto.get('explicacion', '').strip(),
            respuesta_de(por_codigo[codigo]),
        ))

    for codigo in por_codigo:
        if codigo not in vistos:
            errores.append(f'{codigo}: falta su pista y explicación.')

    return errores


def aplicar(preguntas, textos):
    por_codigo = {t['codigo']: t for t in textos}
    resultado = copy.deepcopy(preguntas)

    for pregunta in resultado:
        texto = por_codigo[pregunta['codigo']]
        pregunta['pista'] = texto['pista'].strip()
        pregunta['explicacion'] = texto['explicacion'].strip()

    return resultado


def generar_textos(preguntas, materia_nombre, titulo_nivel, media_root=None,
                   max_intentos=3, al_reintentar=None,
                   solicitar=ia.solicitar_json):

    mensajes = [{
        'role': 'user',
        'content': construir_contenido(
            preguntas, materia_nombre, titulo_nivel, media_root
        ),
    }]
    errores = []

    for intento in range(1, max_intentos + 1):
        datos, contenido = solicitar(SYSTEM, mensajes, esquema())
        textos = datos.get('textos', [])
        errores = validar(textos, preguntas)

        if not errores:
            return aplicar(preguntas, textos)

        if intento < max_intentos:
            if al_reintentar:
                al_reintentar(intento, errores)

            mensajes.append({'role': 'assistant', 'content': contenido})
            mensajes.append({
                'role': 'user',
                'content': (
                    'El borrador tiene estos problemas:\n- '
                    + '\n- '.join(errores)
                    + '\n\nDevuelve los textos de todas las preguntas con '
                    'esos problemas corregidos.'
                ),
            })

    raise ErrorGeneracion(errores)
