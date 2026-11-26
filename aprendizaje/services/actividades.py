"""
Tareas del tutor.

Ciclo de vida:
    crear_actividad()  ->  GENERANDO  (la IA escribe el borrador en segundo plano)
                       ->  REVISION   (el tutor quita o cambia preguntas)
    aprobar()          ->  APROBADA   (se guardan las preguntas; la niña la ve)
    archivar()         ->  ARCHIVADA  (deja de verse; se puede volver a publicar)
Si la IA falla, la actividad queda en ERROR y se puede reintentar.
"""

import logging
import threading
from datetime import timedelta

from django.db import close_old_connections, transaction
from datetime import date, timedelta
from django.utils import timezone

from aprendizaje.models import Actividad, Nivel, OpcionRespuesta, Pregunta
from aprendizaje.services import generador_preguntas as generador
from aprendizaje.services import ia, pollito, voz

logger = logging.getLogger(__name__)

SLUG_POR_MATERIA = {
    'Inglés': 'ingles',
    'Español': 'espanol',
    'Matemáticas': 'matematicas',
}

MAX_TEMA = 120
MIN_DESCRIPCION = 10
MAX_DESCRIPCION = 1000
MINUTOS_MAXIMOS_GENERANDO = 5

# Las pruebas los apagan para que todo corra en el mismo hilo y sin red.
EN_SEGUNDO_PLANO = True
PREGENERAR_VOZ = True


class ErrorActividad(Exception):
    pass


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _slug_materia(materia):
    try:
        return SLUG_POR_MATERIA[materia.nombre]
    except KeyError:
        raise ErrorActividad(
            f'La materia {materia.nombre} todavía no admite tareas generadas.'
        )


def contexto_de(actividad):
    return generador.ContextoActividad(
        materia_slug=_slug_materia(actividad.materia),
        materia_nombre=actividad.materia.nombre,
        titulo_nivel=actividad.nivel.titulo,
        dificultad=actividad.get_dificultad_display(),
        tema=actividad.tema,
        descripcion=actividad.descripcion,
        cantidad=actividad.cantidad,
    )


def _en_segundo_plano(funcion, *args):
    if not EN_SEGUNDO_PLANO:
        funcion(*args)
        return

    def correr():
        try:
            funcion(*args)
        finally:
            close_old_connections()

    threading.Thread(target=correr, daemon=True).start()


def _exigir_estado(actividad, *estados):
    if actividad.estado not in estados:
        raise ErrorActividad(
            f'Esta tarea está "{actividad.get_estado_display()}" y no '
            'admite ese cambio.'
        )


def _mensaje_de_generacion(error):
    return (
        'La IA no logró escribir una tarea que cumpla las reglas para la '
        'niña. Puedes volver a intentarlo o cambiar un poco la descripción.'
        '\n\nDetalles:\n- ' + '\n- '.join(error.errores[:6])
    )


# ---------------------------------------------------------------------------
# Crear y generar
# ---------------------------------------------------------------------------

def crear_actividad(materia, nivel, tema, descripcion, dificultad, cantidad,fecha_publicacion):
    tema = (tema or '').strip()
    descripcion = (descripcion or '').strip()

    if nivel.materia_id != materia.id:
        raise ErrorActividad('El nivel no pertenece a la materia seleccionada.')
    _slug_materia(materia)

    if not tema:
        raise ErrorActividad('Escribe el tema de la tarea.')
    if len(tema) > MAX_TEMA:
        raise ErrorActividad(f'El tema debe tener como máximo {MAX_TEMA} caracteres.')
    if len(descripcion) < MIN_DESCRIPCION:
        raise ErrorActividad(
            'Describe con un poco más de detalle qué quieres que practique '
            '(por ejemplo: "sumas con manzanas, resultados hasta 10").'
        )
    if len(descripcion) > MAX_DESCRIPCION:
        raise ErrorActividad(
            f'La descripción debe tener como máximo {MAX_DESCRIPCION} caracteres.'
        )
        
    try:
        if isinstance(fecha_publicacion, str):
            fecha_publicacion = date.fromisoformat(fecha_publicacion)
    except (TypeError, ValueError):
        raise ErrorActividad('Selecciona una fecha de publicación válida.')

    if not isinstance(fecha_publicacion, date):
        raise ErrorActividad('Selecciona una fecha de publicación.')

    if fecha_publicacion < timezone.localdate():
        raise ErrorActividad(
            'La fecha de publicación no puede ser anterior a hoy.'
        )
    
    if dificultad not in Nivel.Dificultad.values:
        raise ErrorActividad('Selecciona una dificultad válida.')
    try:
        cantidad = int(cantidad)
    except (TypeError, ValueError):
        raise ErrorActividad('Selecciona la cantidad de ejercicios.')
    if not 1 <= cantidad <= generador.MAX_PREGUNTAS_ACTIVIDAD:
        raise ErrorActividad(
            f'La cantidad debe estar entre 1 y {generador.MAX_PREGUNTAS_ACTIVIDAD} ejercicios.'
        )

    actividad = Actividad.objects.create(
        materia=materia,
        nivel=nivel,
        tema=tema,
        descripcion=descripcion,
        dificultad=dificultad,
        cantidad=cantidad,
        fecha_publicacion=fecha_publicacion,
    )
    lanzar_generacion(actividad)
    return actividad


def lanzar_generacion(actividad):
    _exigir_estado(
        actividad,
        Actividad.Estado.GENERANDO,
        Actividad.Estado.REVISION,
        Actividad.Estado.ERROR,
    )
    actividad.estado = Actividad.Estado.GENERANDO
    actividad.error = ''
    actividad.borrador = []
    actividad.save(update_fields=['estado', 'error', 'borrador', 'actualizada'])
    _en_segundo_plano(_generar, actividad.id)


def _generar(actividad_id):
    actividad = Actividad.objects.select_related('materia', 'nivel').get(id=actividad_id)
    cambios = {'borrador': [], 'proveedor_ia': ''}

    try:
        cambios['proveedor_ia'] = ia.descripcion()
        cambios['borrador'] = generador.generar_actividad(contexto_de(actividad))
        cambios['estado'] = Actividad.Estado.REVISION
        cambios['error'] = ''

    except ia.ErrorIA as error:
        cambios.update(estado=Actividad.Estado.ERROR, error=str(error))

    except generador.ErrorGeneracion as error:
        cambios.update(estado=Actividad.Estado.ERROR, error=_mensaje_de_generacion(error))

    except ErrorActividad as error:
        cambios.update(estado=Actividad.Estado.ERROR, error=str(error))

    except Exception as error:  # noqa: BLE001 - se muestra al tutor
        logger.exception('Error inesperado al generar la actividad %s', actividad_id)
        cambios.update(
            estado=Actividad.Estado.ERROR,
            error=f'Ocurrió un error inesperado: {error}',
        )

    # Solo si sigue esperando (el tutor pudo haberla borrado o reintentado).
    Actividad.objects.filter(
        id=actividad_id, estado=Actividad.Estado.GENERANDO
    ).update(actualizada=timezone.now(), **cambios)


def revisar_si_se_interrumpio(actividad):
    """Si el servidor se reinició a media generación, deja reintentar."""
    limite = timezone.now() - timedelta(minutes=MINUTOS_MAXIMOS_GENERANDO)
    if actividad.estado == Actividad.Estado.GENERANDO and actividad.actualizada < limite:
        actividad.estado = Actividad.Estado.ERROR
        actividad.error = (
            'La generación se interrumpió (por ejemplo, porque se reinició '
            'el servidor). Vuelve a intentarlo.'
        )
        actividad.save(update_fields=['estado', 'error', 'actualizada'])
    return actividad


# ---------------------------------------------------------------------------
# Revisión del borrador
# ---------------------------------------------------------------------------

def _indice_valido(actividad, indice):
    try:
        indice = int(indice)
    except (TypeError, ValueError):
        raise ErrorActividad('Pregunta no válida.')
    if not 0 <= indice < len(actividad.borrador):
        raise ErrorActividad('Pregunta no válida.')
    return indice


def quitar_pregunta(actividad, indice):
    _exigir_estado(actividad, Actividad.Estado.REVISION)
    indice = _indice_valido(actividad, indice)

    if len(actividad.borrador) <= 1:
        raise ErrorActividad('La tarea necesita al menos una pregunta.')

    actividad.borrador = actividad.borrador[:indice] + actividad.borrador[indice + 1:]
    actividad.save(update_fields=['borrador', 'actualizada'])


def cambiar_pregunta(actividad, indice):
    """Pide a la IA otra versión de una pregunta (tarda unos segundos)."""
    _exigir_estado(actividad, Actividad.Estado.REVISION)
    indice = _indice_valido(actividad, indice)

    try:
        nueva = generador.generar_reemplazo(
            contexto_de(actividad),
            actividad.borrador,
            actividad.borrador[indice],
        )
    except ia.ErrorIA as error:
        raise ErrorActividad(str(error))
    except generador.ErrorGeneracion:
        raise ErrorActividad(
            'La IA no logró escribir otra versión que cumpla las reglas. '
            'Inténtalo de nuevo.'
        )

    borrador = list(actividad.borrador)
    borrador[indice] = nueva
    actividad.borrador = borrador
    actividad.save(update_fields=['borrador', 'actualizada'])


# ---------------------------------------------------------------------------
# Publicar
# ---------------------------------------------------------------------------
def activar_programadas():
    """
    Publica automáticamente las tareas cuya fecha ya llegó.
    """
    ahora = timezone.now()

    Actividad.objects.filter(
        estado=Actividad.Estado.PROGRAMADA,
        fecha_publicacion__lte=timezone.localdate()
    ).update(
        estado=Actividad.Estado.APROBADA,
        publicada=ahora,
        actualizada=ahora
    )



def aprobar(actividad):
    _exigir_estado(actividad, Actividad.Estado.REVISION)

    if not actividad.borrador:
        raise ErrorActividad('La tarea no tiene preguntas.')

    with transaction.atomic():
        actividad.preguntas.all().delete()

        for numero, datos in enumerate(actividad.borrador, start=1):
            pregunta = Pregunta.objects.create(
                codigo=f'TUT-{actividad.id:04d}-P{numero:03d}',
                nivel=actividad.nivel,
                actividad=actividad,
                enunciado=datos['enunciado'],
                tipo=datos['tipo'],
                respuesta_esperada=datos.get('respuesta_esperada', ''),
                pista=datos.get('pista', ''),
                explicacion=datos.get('explicacion', ''),
            )

            for opcion in datos.get('opciones', []):
                OpcionRespuesta.objects.create(
                    pregunta=pregunta,
                    texto=opcion['texto'],
                    es_correcta=opcion['es_correcta'],
                )

        if actividad.fecha_publicacion <= timezone.localdate():
            actividad.estado = Actividad.Estado.APROBADA
            actividad.publicada = timezone.now()
        else:
            actividad.estado = Actividad.Estado.PROGRAMADA
            actividad.publicada = None

        actividad.completada = False
        actividad.mejor_puntos = 0

        actividad.save()

    if PREGENERAR_VOZ and actividad.estado == Actividad.Estado.APROBADA:
        _en_segundo_plano(_pregenerar_voz, actividad.id)

def _pregenerar_voz(actividad_id):
    try:
        actividad = Actividad.objects.select_related('materia').get(id=actividad_id)
        textos = [pollito.mensaje_actividad(actividad)]
        for pregunta in actividad.preguntas.prefetch_related('opciones'):
            textos.extend(pollito.frases_de_pregunta(pregunta))
        voz.pregenerar_edge(textos, concurrencia=4)
    except Exception:  # noqa: BLE001 - la voz se genera al vuelo si falla
        logger.exception('No se pudo pregenerar la voz de la actividad %s', actividad_id)


def archivar(actividad):
    _exigir_estado(actividad, Actividad.Estado.APROBADA)
    actividad.estado = Actividad.Estado.ARCHIVADA
    actividad.save(update_fields=['estado', 'actualizada'])


def volver_a_publicar(actividad):
    _exigir_estado(actividad, Actividad.Estado.ARCHIVADA)
    
    actividad.estado = Actividad.Estado.APROBADA
    actividad.fecha_publicacion = timezone.localdate()
    actividad.publicada = timezone.now()
    actividad.save(update_fields=['estado', 'fecha_publicacion','publicada','actualizada'])


def eliminar(actividad):
    _exigir_estado(
        actividad,
        Actividad.Estado.REVISION,
        Actividad.Estado.ERROR,
        Actividad.Estado.ARCHIVADA,
        Actividad.Estado.PROGRAMADA
    )
    actividad.delete()


# ---------------------------------------------------------------------------
# Lado de la niña
# ---------------------------------------------------------------------------

def publicadas():
    activar_programadas()
    
    return (
        Actividad.objects
        .filter(estado=Actividad.Estado.APROBADA)
        .select_related('materia')
        .order_by('completada', '-publicada')
    )


def registrar_resultado(actividad, puntos):
    actividad.completada = True
    actividad.mejor_puntos = max(actividad.mejor_puntos, puntos)
    actividad.save(update_fields=['completada', 'mejor_puntos', 'actualizada'])
