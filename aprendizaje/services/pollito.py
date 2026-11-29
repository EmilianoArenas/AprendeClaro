import random
import re


CORRECTA = 'correcta'
PISTA = 'pista'
EXPLICACION = 'explicacion'

POSE_SALUDA = 'saluda'
POSE_FELIZ = 'feliz'
POSE_PENSATIVO = 'pensativo'
POSE_ENSENA = 'ensena'

SALUDO = '¡Hola! ¿Qué quieres aprender hoy?'
SALUDO_PREGUNTA = '¡Escucha con calma y elige tu respuesta! Tócame si quieres escuchar la pregunta otra vez.'

MENSAJES_RESULTADO = {
    3: '¡Increíble! Completaste el nivel y lo hiciste muy bien.',
    2: '¡Muy bien! Completaste el nivel. Cada vez aprendes más.',
    1: '¡Lo lograste! Completaste el nivel. Practicar te hace más fuerte.',
}

FELICITACIONES = {
    0: [
        '¡Muy bien!',
        '¡Excelente!',
        '¡Lo lograste!',
        '¡Eso es!',
        '¡Qué bien lo hiciste!',
    ],
    1: [
        '¡Muy bien! Lo pensaste otra vez y lo lograste.',
        '¡Eso es! Pensarlo con calma funcionó.',
    ],
    2: [
        '¡Eso es! Ahora ya lo sabes.',
        '¡Muy bien! Más adelante la vamos a repasar juntos.',
    ],
}

PISTA_GENERAL = {
    'multiple': '¡Casi! Vuelve a mirar la pregunta con calma y elige otra vez.',
    'texto': '¡Casi! Vuelve a leer la pregunta con calma e inténtalo otra vez.',
    'pronunciacion': '¡Casi! Escucha cómo suena y dilo despacito con tu voz.',
    'ordenar': '¡Casi! Escucha otra vez la historia y toca las imágenes en el orden en que pasan.',
}

_FELICITACION_INICIAL = re.compile(r'^\s*¡[^!]*!\s*')


def mensaje_resultado(estrellas):
    return MENSAJES_RESULTADO.get(estrellas, MENSAJES_RESULTADO[1])


def mensaje_niveles(materia_nombre, siguiente_nivel=None):
    if siguiente_nivel:
        return (
            f'¡Vamos a aprender {materia_nombre}! '
            f'Toca el nivel {siguiente_nivel.numero}: {siguiente_nivel.titulo}.'
        )
    return f'¡Elige un nivel de {materia_nombre} para empezar a jugar!'


def mensaje_actividad(actividad):
    """Lo que dice el pollito en el inicio cuando hay una tarea pendiente."""
    return (
        f'¡Tu tutor te dejó una tarea de {actividad.materia.nombre}: '
        f'{actividad.tema}! Tócala para empezar.'
    )


def al_acertar(errores):
    return {
        'estado': CORRECTA,
        'pose': POSE_FELIZ,
        'mensaje': random.choice(FELICITACIONES[min(errores, 2)]),
    }


def dar_pista(pregunta, opcion_elegida=None):
    mensaje = pregunta.pista.strip() or PISTA_GENERAL.get(
        pregunta.tipo, PISTA_GENERAL['multiple']
    )

    return {
        'estado': PISTA,
        'pose': POSE_PENSATIVO,
        'mensaje': mensaje,
        'descartada': opcion_elegida.id if opcion_elegida else None,
    }


def explicar(pregunta):
    respuesta = pregunta.respuesta_esperada.strip()

    if not respuesta:
        correcta = pregunta.opciones.filter(es_correcta=True).first()
        respuesta = correcta.texto if correcta else ''

    explicacion = _FELICITACION_INICIAL.sub('', pregunta.explicacion or '').strip()

    if not explicacion:
        explicacion = f'La respuesta es {respuesta}.'

    if pregunta.tipo == 'texto':
        instruccion = f'Ahora escribe {respuesta} para seguir.'
    elif pregunta.tipo == 'ordenar':
        instruccion = 'Ahora toca las imágenes siguiendo los números 1, 2 y 3.'
    else:
        instruccion = 'Ahora toca la respuesta marcada para seguir.'

    return {
        'estado': EXPLICACION,
        'pose': POSE_ENSENA,
        'mensaje': f'{explicacion} {instruccion}',
    }


def frases_de_pregunta(pregunta):
    """Todo lo que el pollito puede decir en una pregunta (para pregenerar la voz)."""
    frases = [
        pregunta.enunciado,
        dar_pista(pregunta)['mensaje'],
        explicar(pregunta)['mensaje'],
    ]
    frases.extend(o.texto for o in pregunta.opciones.all() if o.texto)
    if pregunta.tipo == 'texto' and pregunta.respuesta_esperada:
        frases.append(pregunta.respuesta_esperada.strip())
    return frases
