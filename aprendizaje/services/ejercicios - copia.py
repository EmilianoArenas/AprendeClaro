import random

from aprendizaje.models import Pregunta, OpcionRespuesta


def seleccionar_preguntas(nivel):
    """
    Selecciona 6 preguntas aleatorias de un nivel.
    No permite preguntas repetidas.
    """

    preguntas = list(
        Pregunta.objects.filter(
            nivel=nivel,
            activa=True,
            actividad__isnull=True,  # las de tareas del tutor no se mezclan
        )
    )

    if len(preguntas) < 6:
        raise ValueError(
            "El nivel no tiene suficientes preguntas activas."
        )

    seleccionadas = random.sample(preguntas, 6)

    return seleccionadas


def _idioma_opciones(pregunta):
    if (
        pregunta.codigo.startswith('ING-')
        and 'en inglés' in pregunta.enunciado.casefold()
    ):
        return 'en-US'
    return 'es-MX'


def preparar_opciones(pregunta, semilla=None):
    """
    Obtiene y mezcla las opciones de una pregunta.
    Nunca devuelve cuál es la respuesta correcta.
    """

    opciones = list(
        OpcionRespuesta.objects.filter(
            pregunta=pregunta
        )
    )

    if semilla is None:
        random.shuffle(opciones)
    else:
        random.Random(f'{semilla}-{pregunta.id}').shuffle(opciones)

    idioma = _idioma_opciones(pregunta)
    resultado = []

    for opcion in opciones:
        resultado.append({
            'id': opcion.id,
            'texto': opcion.texto,
            'idioma': idioma,
            'imagen': (
                opcion.imagen.url
                if opcion.imagen
                else None
            )
        })

    return resultado


def preparar_pregunta(pregunta, semilla=None):
    """
    Prepara los datos que podrá visualizar la niña.
    """

    return {
        'id': pregunta.id,
        'codigo': pregunta.codigo,
        'enunciado': pregunta.enunciado,
        'tipo': pregunta.tipo,
        'imagen': (
            pregunta.imagen.url
            if pregunta.imagen
            else None
        ),
        'opciones': preparar_opciones(pregunta, semilla)
    }


def respuesta_escrita_correcta(respuesta, esperada):
    respuesta = respuesta.strip()
    esperada = str(esperada).strip()

    if respuesta.isdigit() and esperada.isdigit():
        return int(respuesta) == int(esperada)

    return respuesta.casefold() == esperada.casefold()


def evaluar_opcion(pregunta, opcion_id):
    """
    Comprueba en el servidor si una opción es correcta.
    """

    try:
        opcion = OpcionRespuesta.objects.get(
            id=opcion_id,
            pregunta=pregunta
        )
    except OpcionRespuesta.DoesNotExist:
        return False

    return opcion.es_correcta
