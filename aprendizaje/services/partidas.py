import random

from aprendizaje.models import Actividad, Pregunta, OpcionRespuesta
from aprendizaje.services import pollito
from aprendizaje.services.ejercicios import (
    seleccionar_preguntas,
    preparar_pregunta,
    respuesta_escrita_correcta,
    respuesta_pronunciacion_correcta,
)

TOTAL_PREGUNTAS = 6

PUNTOS_POR_ACIERTO = {0: 10, 1: 5}


def estrellas_por_puntos(puntos, total=TOTAL_PREGUNTAS):
    maximo = total * PUNTOS_POR_ACIERTO[0]
    proporcion = puntos / maximo if maximo else 0

    if proporcion >= 0.9:
        return 3
    if proporcion >= 0.6:
        return 2
    return 1


# Una partida puede ser de un nivel o de una tarea del tutor (Actividad).
# Todo lo demás (pistas, explicaciones, repaso de errores) funciona igual.

def _es_actividad(juego):
    return isinstance(juego, Actividad)


def obtener_clave_partida(juego):
    if _es_actividad(juego):
        return f'actividad_{juego.id}'
    return f'partida_{juego.id}'


def guardar_partida(request, juego, partida):
    request.session[obtener_clave_partida(juego)] = partida
    request.session.modified = True


def preguntas_de_actividad(actividad):
    # Se respetan en el orden en que se escribieron (de fácil a difícil).
    preguntas = list(actividad.preguntas.filter(activa=True).order_by('codigo'))
    if not preguntas:
        raise ValueError('Esta tarea todavía no tiene preguntas.')
    return preguntas


def iniciar_partida(request, juego):
    if _es_actividad(juego):
        preguntas = preguntas_de_actividad(juego)
        origen = {'actividad_id': juego.id}
    else:
        preguntas = seleccionar_preguntas(juego)
        origen = {'nivel_id': juego.id}

    partida = {
        **origen,
        'total_inicial': len(preguntas),
        'preguntas': [p.id for p in preguntas],
        'pendientes': [],
        'acertadas': [],
        'indice': 0,
        'puntos': 0,
        'finalizada': False,
        'semilla': random.randint(1, 1_000_000),
        'errores_actual': 0,
        'intentos_texto': [],
        'en_repaso': False,
        'retro': None,
    }

    guardar_partida(request, juego, partida)
    return partida


def obtener_partida(request, juego):
    return request.session.get(obtener_clave_partida(juego))


def _filtro_preguntas(juego):
    if _es_actividad(juego):
        return {'actividad': juego}
    return {'nivel': juego}


def _pregunta_actual(partida, nivel):
    if not partida or partida['finalizada']:
        return None

    indice = partida['indice']

    if indice >= len(partida['preguntas']):
        return None

    try:
        return Pregunta.objects.get(
            id=partida['preguntas'][indice],
            activa=True,
            **_filtro_preguntas(nivel)
        )
    except Pregunta.DoesNotExist:
        return None


def obtener_pregunta_actual(request, nivel):
    partida = obtener_partida(request, nivel)
    pregunta = _pregunta_actual(partida, nivel)

    if pregunta is None:
        return None

    datos = preparar_pregunta(pregunta, semilla=partida.get('semilla', 0))
    retro = partida.get('retro') or {}
    estado = retro.get('estado')

    correcta_id = None
    if estado == pollito.EXPLICACION:
        if pregunta.tipo == 'texto':
            datos['respuesta_guia'] = pregunta.respuesta_esperada.strip()
        elif pregunta.tipo == 'ordenar':
            datos['orden_guia'] = list(
                pregunta.opciones
                .order_by('orden_correcto')
                .values_list('id', flat=True)
            )
        else:
            correcta_id = (
                pregunta.opciones
                .filter(es_correcta=True)
                .values_list('id', flat=True)
                .first()
            )

    for opcion in datos['opciones']:
        if estado == pollito.EXPLICACION:
            opcion['estado'] = (
                'resaltada' if opcion['id'] == correcta_id else 'apagada'
            )
        elif estado == pollito.PISTA and opcion['id'] == retro.get('descartada'):
            opcion['estado'] = 'descartada'
        else:
            opcion['estado'] = 'normal'

    return datos


def responder_pregunta(request, nivel, opcion_id=None, respuesta=None):
    partida = obtener_partida(request, nivel)

    if not partida:
        return {'error': 'No existe una partida activa'}

    if partida['finalizada']:
        return {'error': 'La partida ya terminó'}

    retro = partida.get('retro') or {}

    if retro.get('estado') == pollito.CORRECTA:
        return {'error': '¡Ya lo lograste! Toca "Continuar" para seguir.'}

    pregunta = _pregunta_actual(partida, nivel)

    if pregunta is None:
        return {'error': 'No se encontró la pregunta'}

    opcion_elegida = None

    # Evaluar según el tipo de pregunta
    if pregunta.tipo == 'multiple':

        if not opcion_id:
            return {'error': 'Debes seleccionar una opción'}

        try:
            opcion_elegida = OpcionRespuesta.objects.get(
                id=opcion_id,
                pregunta=pregunta
            )
        except (OpcionRespuesta.DoesNotExist, ValueError):
            return {'error': 'La opción seleccionada no es válida'}

        correcta = opcion_elegida.es_correcta

    elif pregunta.tipo == 'texto':

        if respuesta is None or not respuesta.strip():
            return {'error': 'Debes escribir una respuesta'}

        correcta = respuesta_escrita_correcta(
            respuesta,
            pregunta.respuesta_esperada
        )

    elif pregunta.tipo == 'pronunciacion':

        if respuesta is None or not respuesta.strip():
            return {'error': 'Toca el micrófono y di la palabra en voz alta.'}

        correcta = respuesta_pronunciacion_correcta(
            respuesta,
            pregunta.respuesta_esperada,
            pregunta.palabras_clave,
        )

    elif pregunta.tipo == 'ordenar':

        if not respuesta or not respuesta.strip():
            return {'error': 'Toca las 3 imágenes en el orden de la historia'}

        try:
            ids_usuario = [int(x) for x in respuesta.split(',') if x.strip()]
        except ValueError:
            return {'error': 'El orden seleccionado no es válido'}

        ids_correctos = list(
            pregunta.opciones
            .order_by('orden_correcto')
            .values_list('id', flat=True)
        )

        if len(ids_usuario) != len(ids_correctos):
            return {'error': 'Acomoda las 3 imágenes antes de comprobar'}

        correcta = (ids_usuario == ids_correctos)

    else:
        return {'error': 'Este tipo de pregunta todavía no está implementado'}

    errores = partida.get('errores_actual', 0)

    if correcta:
        # Otorgar puntos solamente una vez por pregunta
        if errores in PUNTOS_POR_ACIERTO and pregunta.id not in partida['acertadas']:
            partida['puntos'] += PUNTOS_POR_ACIERTO[errores]
            partida['acertadas'].append(pregunta.id)

        partida['retro'] = pollito.al_acertar(errores)

    else:
        if pregunta.tipo == 'texto' and respuesta and respuesta.strip():
            intento_limpio = respuesta.strip()
            intentos = partida.setdefault('intentos_texto', [])
            if intento_limpio not in intentos:
                intentos.append(intento_limpio)

        errores = min(errores + 1, 2)
        partida['errores_actual'] = errores

        if errores == 1:
            partida['retro'] = pollito.dar_pista(pregunta, opcion_elegida)
        else:
            partida['retro'] = pollito.explicar(pregunta)

            # Guardar la pregunta para volver a intentarla
            if pregunta.id not in partida['pendientes']:
                partida['pendientes'].append(pregunta.id)

    guardar_partida(request, nivel, partida)

    return {
        'correcta': correcta,
        'estado': partida['retro']['estado'],
        'puntos': partida['puntos'],
    }


def avanzar_pregunta(request, nivel):
    partida = obtener_partida(request, nivel)

    if not partida or partida['finalizada']:
        return {'error': 'No existe una partida activa'}

    retro = partida.get('retro') or {}

    if retro.get('estado') != pollito.CORRECTA:
        return {'error': 'Primero responde la pregunta.'}

    partida['indice'] += 1
    partida['errores_actual'] = 0
    partida['intentos_texto'] = []
    partida['retro'] = None
    nueva_ronda = False

    # Terminar la ronda actual
    if partida['indice'] >= len(partida['preguntas']):

        if partida['pendientes']:
            # Nueva ronda con las preguntas incorrectas
            partida['preguntas'] = partida['pendientes']
            partida['pendientes'] = []
            partida['indice'] = 0
            partida['en_repaso'] = True
            nueva_ronda = True

        else:
            partida['finalizada'] = True

    guardar_partida(request, nivel, partida)

    return {
        'finalizada': partida['finalizada'],
        'nueva_ronda': nueva_ronda,
        'puntos': partida['puntos'],
    }
