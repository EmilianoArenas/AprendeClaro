import random
import re
import unicodedata
from difflib import SequenceMatcher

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

    datos = {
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

    if pregunta.tipo == 'pronunciacion':
        datos['respuesta_esperada'] = pregunta.respuesta_esperada

    return datos


def _normalizar_voz(texto):
    texto = unicodedata.normalize('NFKD', str(texto or '').casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-zñ0-9]+', texto))


def _fonetico_es(texto):
    """Normaliza equivalencias fonéticas comunes en español de México."""
    t = _normalizar_voz(texto)
    t = t.replace('v', 'b').replace('z', 's').replace('ll', 'y')
    t = re.sub(r'c([ei])', r's\1', t)
    t = t.replace('qu', 'k').replace('h', '')
    return t


def respuesta_pronunciacion_correcta(respuesta, esperada, palabras_clave=None):
    """
    Evalúa si lo reconocido por el micrófono coincide con la palabra o frase
    esperada, tolerando variaciones fonéticas y frases de apoyo ("es ...").
    """
    dicho = _normalizar_voz(respuesta)
    objetivo = _normalizar_voz(esperada)

    if not dicho or not objetivo:
        return False

    candidatos = [objetivo]
    for extra in (palabras_clave or []):
        norm = _normalizar_voz(extra)
        if norm:
            candidatos.append(norm)

    dicho_fon = _fonetico_es(dicho)

    for candidato in candidatos:
        if dicho == candidato or candidato in dicho.split():
            return True
        if len(candidato.split()) > 1 and candidato in dicho:
            return True

        cand_fon = _fonetico_es(candidato)
        if dicho_fon == cand_fon or (cand_fon and cand_fon in dicho_fon):
            return True

        if SequenceMatcher(None, dicho_fon, cand_fon).ratio() >= 0.78:
            return True

    return False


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
