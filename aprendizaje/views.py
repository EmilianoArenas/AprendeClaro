from dataclasses import dataclass, field
from urllib.parse import quote

from django.contrib import messages
from django.db.models import Count, Q,Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from aprendizaje.models import Actividad, Materia, Nivel, Puntos,RegistroPuntos
from aprendizaje.services import actividades, contexto_tutor, pollito, voz
from aprendizaje.services.recompensas import (
    ESTRELLAS_POR_RECOMPENSA,
    actualizar_recompensas,
    consumir_partida,
)
from django.http import JsonResponse

from aprendizaje.services.partidas import (
    TOTAL_PREGUNTAS,
    avanzar_pregunta,
    estrellas_por_puntos,
    iniciar_partida,
    obtener_partida,
    obtener_pregunta_actual,
    responder_pregunta,
)

ESTILO_MATERIAS = {
    'Inglés': ('🌎', 'ingles'),
    'Español': ('📚', 'espanol'),
    'Matemáticas': ('🔢', 'matematicas'),
}

# Solo cuentan las preguntas propias del nivel (no las de tareas del tutor).
PREGUNTAS_DEL_NIVEL = Q(preguntas__activa=True, preguntas__actividad__isnull=True)


def _estilo(materia):
    return ESTILO_MATERIAS.get(materia.nombre, ('⭐', 'general'))


def _es_nivel_oculto(nivel, activas):
    """Oculta temporalmente Español 10 (Cuentos cortos) si no tiene preguntas."""
    return (
        nivel.materia.nombre == 'Español'
        and nivel.numero == 10
        and activas < TOTAL_PREGUNTAS
    )


def _niveles_visibles(materia):
    niveles = (
        materia.niveles
        .select_related('materia')
        .annotate(activas=Count('preguntas', filter=PREGUNTAS_DEL_NIVEL))
        .order_by('numero')
    )
    return [n for n in niveles if not _es_nivel_oculto(n, n.activas)]


# ---------------------------------------------------------------------------
# Inicio y camino de niveles
# ---------------------------------------------------------------------------

def listar_materias(request):
    materias = []

    for materia in Materia.objects.all().order_by('id'):
        total_niveles = len(_niveles_visibles(materia))
        puntos_materia = list(
            Puntos.objects.filter(materia=materia, completado=True)
        )
        completados = len(puntos_materia)
        estrellas = sum(estrellas_por_puntos(p.puntos) for p in puntos_materia)

        materias.append({
            'materia': materia,
            'icono': _estilo(materia)[0],
            'clase': _estilo(materia)[1],
            'completados': completados,
            'total_niveles': total_niveles,
            'estrellas': estrellas,
        })

    tareas = []
    for actividad in actividades.publicadas().filter(quitada=False).annotate(total=Count('preguntas')):
        tareas.append({
            'actividad': actividad,
            'icono': _estilo(actividad.materia)[0],
            'clase': _estilo(actividad.materia)[1],
            'estrellas': (
                estrellas_por_puntos(actividad.mejor_puntos, actividad.total)
                if actividad.completada else 0
            ),
        })

    pendiente = next((t['actividad'] for t in tareas if not t['actividad'].completada), None)

    total_puntos = RegistroPuntos.objects.aggregate(
        total=Sum('puntos')
    )['total'] or 0

    tarea_deshacer_id = request.session.pop('ultima_tarea_quitada', None)

    return render(request, 'aprendizaje/materias.html', {
        'materias': materias,
        'tareas': tareas,
        'total_puntos': total_puntos,
        'tarea_deshacer_id': tarea_deshacer_id,
        'saludo': (
            pollito.mensaje_actividad(pendiente) if pendiente else pollito.SALUDO
        ),
    })


def historial_tareas(request):
    actividades.activar_programadas()
    materias_qs = list(Materia.objects.all().order_by('id'))
    materias_filtro = [
        {
            'materia': m,
            'icono': _estilo(m)[0],
            'clase': _estilo(m)[1],
        }
        for m in materias_qs
    ]

    materia_id = (request.GET.get('materia') or '').strip()
    materia_seleccionada = None
    niveles = []

    filtro_historial = {
        'estado__in': [
            Actividad.Estado.APROBADA,
            Actividad.Estado.ARCHIVADA,
        ]
    }

    if materia_id.isdigit():
        materia_seleccionada = get_object_or_404(Materia, id=int(materia_id))
        filtro_historial['materia'] = materia_seleccionada
        niveles = list(
            Nivel.objects.filter(materia=materia_seleccionada).order_by('numero')
        )

    actividades_historial = (
        Actividad.objects
        .select_related('materia', 'nivel')
        .filter(**filtro_historial)
        .annotate(total=Count('preguntas'))
        .order_by('-creada')
    )

    tareas = []
    for actividad in actividades_historial:
        tareas.append({
            'actividad': actividad,
            'icono': _estilo(actividad.materia)[0],
            'clase': _estilo(actividad.materia)[1],
            'jugable': actividad.estado == Actividad.Estado.APROBADA,
            'estrellas': (
                estrellas_por_puntos(
                    actividad.mejor_puntos,
                    actividad.total or 1,
                )
                if actividad.completada else 0
            ),
        })

    return render(request, 'aprendizaje/historial.html', {
        'materias': materias_qs,
        'materias_filtro': materias_filtro,
        'materia_seleccionada': materia_seleccionada,
        'tareas': tareas,
        'niveles': niveles,
        'total_puntos': RegistroPuntos.objects.aggregate(
            total=Sum('puntos')
        )['total'] or 0,
        'saludo_historial': (
            f'¡Mira tus tareas de {materia_seleccionada.nombre}!'
            if materia_seleccionada
            else '¡Mira todas tus estrellas y tareas!'
        ),
    })


@require_POST
def quitar_tarea(request, actividad_id):
    actividad = get_object_or_404(
        Actividad,
        id=actividad_id,
        completada=True,
    )

    actividad.quitada = True
    actividad.save(update_fields=['quitada'])
    request.session['ultima_tarea_quitada'] = actividad.id
    messages.info(
        request,
        '📥 ¡Tarea guardada!',
    )
    return redirect('listar_materias')


@require_POST
def restaurar_tarea(request, actividad_id):
    actividad = get_object_or_404(
        Actividad,
        id=actividad_id,
        completada=True,
    )

    actividad.quitada = False
    actividad.save(update_fields=['quitada'])
    request.session.pop('ultima_tarea_quitada', None)
    messages.success(request, '⭐ ¡Aquí está otra vez!')
    return redirect('listar_materias')


def _niveles_desbloqueados_ids(materia):
    niveles = _niveles_visibles(materia)
    completados = set(
        Puntos.objects.filter(materia=materia, completado=True)
        .values_list('nivel_id', flat=True)
    )
    desbloqueados = set()
    anterior_completado = True
    for nivel in niveles:
        if anterior_completado or nivel.id in completados:
            desbloqueados.add(nivel.id)
        anterior_completado = nivel.id in completados
    return desbloqueados


def listar_niveles(request, materia_id):
    materia = get_object_or_404(Materia, id=materia_id)
    niveles = _niveles_visibles(materia)

    progreso = {
        p.nivel_id: p
        for p in Puntos.objects.filter(materia=materia, completado=True)
    }

    niveles_desbloqueados = set()
    anterior_completado = True
    for nivel in niveles:
        if anterior_completado or nivel.id in progreso:
            niveles_desbloqueados.add(nivel.id)
        anterior_completado = nivel.id in progreso

    camino = []
    siguiente_marcado = False
    siguiente_nivel = None
    nivel_en_pausa = None

    for nivel in niveles:
        completado = progreso.get(nivel.id)

        if nivel.activas < TOTAL_PREGUNTAS:
            estado = 'proximamente'
        elif nivel.id not in niveles_desbloqueados:
            estado = 'bloqueado'
        elif completado:
            estado = 'completado'
        else:
            estado = 'disponible'

        es_siguiente = estado == 'disponible' and not siguiente_marcado
        if es_siguiente:
            siguiente_nivel = nivel
        siguiente_marcado = siguiente_marcado or es_siguiente

        partida_guardada = obtener_partida(request, nivel)
        en_curso = bool(
            partida_guardada
            and not partida_guardada.get('finalizada')
            and (partida_guardada.get('indice', 0) > 0 or partida_guardada.get('retro'))
            and estado in ('disponible', 'completado')
        )
        if en_curso and nivel_en_pausa is None:
            nivel_en_pausa = nivel

        camino.append({
            'nivel': nivel,
            'estado': estado,
            'siguiente': es_siguiente,
            'en_curso': en_curso,
            'estrellas': (
                estrellas_por_puntos(completado.puntos) if completado else 0
            ),
        })

    estrellas_materia = sum(
        estrellas_por_puntos(p.puntos) for p in progreso.values()
    )

    return render(request, 'aprendizaje/niveles.html', {
        'materia': materia,
        'icono_materia': _estilo(materia)[0],
        'clase': _estilo(materia)[1],
        'camino': camino,
        'completados_materia': len(progreso),
        'total_niveles_materia': len(niveles),
        'estrellas_materia': estrellas_materia,
        'siguiente_nivel': siguiente_nivel,
        'nivel_en_pausa': nivel_en_pausa,
        'mensaje_pollito': pollito.mensaje_niveles(
            materia.nombre, siguiente_nivel
        ),
    })


# ---------------------------------------------------------------------------
# Juego (sirve igual para un nivel o para una tarea del tutor)
# ---------------------------------------------------------------------------

@dataclass
class Juego:
    objeto: object
    titulo: str
    url_iniciar: str
    url_pregunta: str
    url_contestar: str
    url_continuar: str
    url_resultado: str
    url_salir: str
    es_actividad: bool = False
    extra: dict = field(default_factory=dict)


def _juego_nivel(nivel):
    args = [nivel.id]
    return Juego(
        objeto=nivel,
        titulo=nivel.titulo,
        url_iniciar=reverse('iniciar_nivel', args=args),
        url_pregunta=reverse('mostrar_pregunta', args=args),
        url_contestar=reverse('contestar_pregunta', args=args),
        url_continuar=reverse('continuar_pregunta', args=args),
        url_resultado=reverse('resultado_partida', args=args),
        url_salir=reverse('listar_niveles', args=[nivel.materia_id]),
        extra={'nivel': nivel},
    )


def _juego_actividad(actividad):
    args = [actividad.id]
    return Juego(
        objeto=actividad,
        titulo=actividad.tema,
        url_iniciar=reverse('iniciar_actividad', args=args),
        url_pregunta=reverse('mostrar_pregunta_actividad', args=args),
        url_contestar=reverse('contestar_pregunta_actividad', args=args),
        url_continuar=reverse('continuar_pregunta_actividad', args=args),
        url_resultado=reverse('resultado_actividad', args=args),
        url_salir=reverse('listar_materias'),
        es_actividad=True,
        extra={'actividad': actividad},
    )


def _indice_valido(request, partida):
    try:
        return int(request.POST.get('indice', -1)) == partida['indice']
    except (TypeError, ValueError):
        return False


def _iniciar(request, juego):
    try:
        iniciar_partida(request, juego.objeto)
    except ValueError as error:
        return render(request, 'aprendizaje/error.html', {
            'mensaje': str(error),
            'url_retorno': juego.url_salir,
        })
    return redirect(juego.url_pregunta)


def _mostrar(request, juego):
    partida = obtener_partida(request, juego.objeto)

    if not partida:
        return redirect(juego.url_iniciar)

    if partida['finalizada']:
        return redirect(juego.url_resultado)

    pregunta = obtener_pregunta_actual(request, juego.objeto)

    if pregunta is None:
        return render(request, 'aprendizaje/error.html', {
            'mensaje': 'No pudimos cargar esta pregunta. Puedes reiniciar el nivel o volver al camino.',
            'url_retorno': juego.url_salir,
            'url_reintentar': juego.url_iniciar,
        })

    mensaje = request.session.pop('mensaje_respuesta', None)

    return render(request, 'aprendizaje/pregunta.html', {
        **juego.extra,
        'juego': juego,
        'pregunta': pregunta,
        'numero_pregunta': partida['indice'] + 1,
        'total_preguntas': len(partida['preguntas']),
        'pasos_progreso': range(1, len(partida['preguntas']) + 1),
        'puntos': partida['puntos'],
        'mensaje': mensaje,
        'retro': partida.get('retro'),
        'en_repaso': partida.get('en_repaso', False),
        'intentos_previos': partida.get('intentos_texto', []),
        'saludo_pregunta': pollito.SALUDO_PREGUNTA,
    })


def _contestar(request, juego):
    if request.method != 'POST':
        return redirect(juego.url_pregunta)

    partida = obtener_partida(request, juego.objeto)

    if not partida or partida['finalizada']:
        return redirect(juego.url_salir)

    if not _indice_valido(request, partida):
        return redirect(juego.url_pregunta)

    resultado = responder_pregunta(
        request,
        juego.objeto,
        opcion_id=request.POST.get('opcion_id'),
        respuesta=request.POST.get('respuesta'),
    )

    if 'error' in resultado:
        request.session['mensaje_respuesta'] = resultado['error']

    return redirect(juego.url_pregunta)


def _continuar(request, juego, al_terminar):
    if request.method != 'POST':
        return redirect(juego.url_pregunta)

    partida = obtener_partida(request, juego.objeto)

    if not partida or partida['finalizada']:
        return redirect(juego.url_salir)

    if not _indice_valido(request, partida):
        return redirect(juego.url_pregunta)

    resultado = avanzar_pregunta(request, juego.objeto)

    if 'error' in resultado:
        request.session['mensaje_respuesta'] = resultado['error']
        return redirect(juego.url_pregunta)

    if resultado['finalizada']:
        al_terminar(resultado['puntos'])
        return redirect(juego.url_resultado)

    if resultado['nueva_ronda']:
        request.session['mensaje_respuesta'] = (
            '¡Ahora vamos a repasar las preguntas que practicamos juntos!'
        )

    return redirect(juego.url_pregunta)


def _resultado(request, juego, contexto_extra=None):
    partida = obtener_partida(request, juego.objeto)

    if not partida or not partida['finalizada']:
        return redirect(juego.url_pregunta)

    estrellas = estrellas_por_puntos(
        partida['puntos'], partida.get('total_inicial', TOTAL_PREGUNTAS)
    )

    return render(request, 'aprendizaje/resultado.html', {
        **juego.extra,
        **(contexto_extra or {}),
        'juego': juego,
        'puntos': partida['puntos'],
        'estrellas': [n <= estrellas for n in range(1, 4)],
        'total_estrellas': estrellas,
        'mensaje_pollito': pollito.mensaje_resultado(estrellas),
    })


# -- Niveles ----------------------------------------------------------------

def iniciar_nivel(request, nivel_id):
    nivel = get_object_or_404(Nivel.objects.select_related('materia'), id=nivel_id)
    if nivel.id not in _niveles_desbloqueados_ids(nivel.materia):
        messages.info(
            request,
            '🔒 ¡Primero termina el nivel anterior!',
        )
        return redirect('listar_niveles', materia_id=nivel.materia_id)
    return _iniciar(request, _juego_nivel(nivel))


def mostrar_pregunta(request, nivel_id):
    return _mostrar(request, _juego_nivel(get_object_or_404(Nivel, id=nivel_id)))


def contestar_pregunta(request, nivel_id):
    return _contestar(request, _juego_nivel(get_object_or_404(Nivel, id=nivel_id)))


def continuar_pregunta(request, nivel_id):
    nivel = get_object_or_404(Nivel, id=nivel_id)
    return _continuar(
        request,
        _juego_nivel(nivel),
        al_terminar=lambda puntos: _guardar_mejor_puntuacion(nivel, puntos),
    )


def _guardar_mejor_puntuacion(nivel, puntos):
    progreso, creado = Puntos.objects.get_or_create(
        materia=nivel.materia,
        nivel=nivel
    )
    #Conservar la mejor puntuacion del nivel 
    progreso.puntos = max(progreso.puntos, puntos)
    progreso.completado = True
    progreso.save()
    
    #Convertir las estrellas en puntos acumulados
    estrellas=estrellas_por_puntos(puntos,TOTAL_PREGUNTAS)
    
    #Crear el registro o actualizarlo si consiguió más estrellas
    registro,creado=RegistroPuntos.objects.get_or_create(
        nivel=nivel,
        defaults={'puntos':estrellas}
    )
    
    if not creado and estrellas> registro.puntos:
        registro.puntos=estrellas
        registro.save(update_fields=['puntos'])
    actualizar_recompensas()
    
def _guardar_resultado_actividad(actividad,puntos):
    #Conservar el comportamiento actual de las actividades
    actividades.registrar_resultado(actividad,puntos)
    #calcular las estrellas segun la cantidad de preguntas
    total_preguntas = actividad.preguntas.filter(activa=True).count()
    
    estrellas=estrellas_por_puntos(
        puntos, 
        total_preguntas or 1
    )
    
    #Crear el registro o actualizarlo si consiguió más estrellas
    registro,creado=RegistroPuntos.objects.get_or_create(
        actividad=actividad,
        defaults={'puntos':estrellas}
    )
    
    if not creado and estrellas > registro.puntos:
        registro.puntos = estrellas
        registro.save(update_fields=['puntos'])
    actualizar_recompensas()


def resultado_partida(request, nivel_id):
    nivel = get_object_or_404(Nivel.objects.select_related('materia'), id=nivel_id)

    posteriores = [
        n for n in _niveles_visibles(nivel.materia)
        if n.numero > nivel.numero
    ]
    siguiente_candidato = posteriores[0] if posteriores else None
    siguiente_nivel = (
        siguiente_candidato
        if siguiente_candidato and siguiente_candidato.activas >= TOTAL_PREGUNTAS
        else None
    )

    return _resultado(request, _juego_nivel(nivel), {
        'siguiente_nivel': siguiente_nivel,
        'hay_mas_niveles': bool(posteriores),
    })


# -- Tareas del tutor (lado de la niña) -------------------------------------

def _actividad_publicada(actividad_id):
    
    actividades.activar_programadas()
    
    return get_object_or_404(
        Actividad.objects.select_related('materia'),
        id=actividad_id,
        estado=Actividad.Estado.APROBADA,
    )


def iniciar_actividad(request, actividad_id):
    return _iniciar(request, _juego_actividad(_actividad_publicada(actividad_id)))


def mostrar_pregunta_actividad(request, actividad_id):
    return _mostrar(request, _juego_actividad(_actividad_publicada(actividad_id)))


def contestar_pregunta_actividad(request, actividad_id):
    return _contestar(request, _juego_actividad(_actividad_publicada(actividad_id)))


def continuar_pregunta_actividad(request, actividad_id):
    actividad = _actividad_publicada(actividad_id)
    
    return _continuar(
        request,
        _juego_actividad(actividad),
        al_terminar=lambda puntos: _guardar_resultado_actividad(
            actividad,
            puntos
        ),
    )
        


def resultado_actividad(request, actividad_id):
    return _resultado(request, _juego_actividad(_actividad_publicada(actividad_id)))


# ---------------------------------------------------------------------------
# Voz del pollito
# ---------------------------------------------------------------------------

def voz_pollito(request):
    texto = request.GET.get('texto', '').strip()
    idioma = request.GET.get('idioma', '').strip() or 'es-MX'
    audio, texto_leido = voz.sintetizar_audio(texto, idioma=idioma)

    if not audio:
        # Sin audio: el navegador usará su propia voz con el texto ya
        # adaptado (por ejemplo, la pronunciación de palabras en inglés).
        respuesta = HttpResponse(status=204)
        respuesta['X-Texto-Leido'] = quote(texto_leido)
        respuesta['Cache-Control'] = 'no-store'
        return respuesta

    tipo = 'audio/wav' if audio[:4] == b'RIFF' else 'audio/mpeg'
    respuesta = HttpResponse(audio, content_type=tipo)
    respuesta['X-Texto-Leido'] = quote(texto_leido)
    # La URL incluye el texto y la versión de la voz, así que el navegador
    # puede reutilizar el audio sin volver a pedirlo.
    respuesta['Cache-Control'] = 'public, max-age=604800'
    return respuesta


# ---------------------------------------------------------------------------
# Zona del tutor (se entra manteniendo presionado el logo)
# ---------------------------------------------------------------------------

def tutor(request):
    actividades.activar_programadas()

    todas = list(
        Actividad.objects
        .select_related('materia', 'nivel')
        .annotate(total=Count('preguntas'))
        .order_by('-fecha_publicacion', '-creada')
    )
    for actividad in todas:
        actividades.revisar_si_se_interrumpio(actividad)

    estado_filtro = (request.GET.get('estado') or '').strip()
    estados_validos = {valor for valor, _ in Actividad.Estado.choices}
    if estado_filtro in estados_validos:
        lista = [a for a in todas if a.estado == estado_filtro]
    else:
        estado_filtro = ''
        lista = todas

    conteos = {
        'todas': len(todas),
        'revision': sum(1 for a in todas if a.estado == Actividad.Estado.REVISION),
        'aprobada': sum(1 for a in todas if a.estado == Actividad.Estado.APROBADA),
        'programada': sum(1 for a in todas if a.estado == Actividad.Estado.PROGRAMADA),
        'archivada': sum(1 for a in todas if a.estado == Actividad.Estado.ARCHIVADA),
        'error': sum(1 for a in todas if a.estado == Actividad.Estado.ERROR),
    }

    return render(request, 'aprendizaje/tutor_panel.html', {
        'actividades': lista,
        'estado_filtro': estado_filtro,
        'conteos': conteos,
    })


def nueva_actividad(request):
    datos = {}

    if request.method == 'POST':
        datos = request.POST
        try:
            materia = Materia.objects.get(id=datos.get('materia'))
            nivel = Nivel.objects.get(id=datos.get('nivel'), materia=materia)
            actividad = actividades.crear_actividad(
                materia=materia,
                nivel=nivel,
                tema=datos.get('tema'),
                descripcion=datos.get('descripcion'),
                dificultad=datos.get('dificultad', '').strip(),
                cantidad=datos.get('cantidad_ejercicios'),
                fecha_publicacion=datos.get('fecha_publicacion'),
            )
        except (Materia.DoesNotExist, ValueError):
            messages.error(request, 'Selecciona una materia para continuar.')
        except Nivel.DoesNotExist:
            messages.error(request, 'Selecciona un nivel válido de esa materia.')
        except actividades.ErrorActividad as error:
            messages.error(request, str(error))
        else:
            return redirect('ver_actividad', actividad_id=actividad.id)

    niveles = list(
        Nivel.objects.select_related('materia').order_by('materia__id', 'numero')
    )
    niveles_completados_ids = set(
        Puntos.objects.filter(completado=True).values_list('nivel_id', flat=True)
    )

    return render(request, 'aprendizaje/tutor.html', {
        'materias': Materia.objects.all().order_by('id'),
        'niveles': niveles,
        'niveles_completados_ids': niveles_completados_ids,
        'temas_por_nivel': contexto_tutor.temas_rapidos_por_nivel(niveles),
        'dificultades': Nivel.Dificultad.choices,
        'cantidades': range(1, 11),
        'datos': datos,
        'fecha_minima': timezone.localdate().isoformat(),
    })


def ver_actividad(request, actividad_id):
    actividad = get_object_or_404(
        Actividad.objects.select_related('materia', 'nivel'), id=actividad_id
    )
    actividades.revisar_si_se_interrumpio(actividad)

    if actividad.estado in (Actividad.Estado.APROBADA, Actividad.Estado.ARCHIVADA):
        # Mismo formato que el borrador para mostrarlas con la misma tarjeta.
        preguntas = [
            {
                'enunciado': p.enunciado,
                'tipo': p.tipo,
                'respuesta_esperada': p.respuesta_esperada,
                'pista': p.pista,
                'explicacion': p.explicacion,
                'opciones': [
                    {'texto': o.texto, 'es_correcta': o.es_correcta}
                    for o in p.opciones.all()
                ],
            }
            for p in actividad.preguntas.prefetch_related('opciones').order_by('codigo')
        ]
    else:
        preguntas = actividad.borrador

    return render(request, 'aprendizaje/tutor_actividad.html', {
        'actividad': actividad,
        'preguntas': preguntas,
        'editable': actividad.estado == Actividad.Estado.REVISION,
        'estrellas': (
            estrellas_por_puntos(actividad.mejor_puntos, len(preguntas) or 1)
            if actividad.completada else 0
        ),
    })


ACCIONES = {
    'quitar': (actividades.quitar_pregunta, True, 'Pregunta quitada.'),
    'cambiar': (actividades.cambiar_pregunta, True, 'Listo: la IA escribió otra versión.'),
    'regenerar': (actividades.lanzar_generacion, False, None),
    'aprobar': (actividades.aprobar, False, '¡Tarea publicada! La niña ya la puede ver.'),
    'archivar': (actividades.archivar, False, 'Tarea archivada: la niña ya no la ve.'),
    'publicar': (actividades.volver_a_publicar, False, 'La tarea se volvió a publicar.'),
}


@require_POST
def accion_actividad(request, actividad_id):
    actividad = get_object_or_404(
        Actividad.objects.select_related('materia', 'nivel'), id=actividad_id
    )
    accion = request.POST.get('accion')

    if accion == 'eliminar':
        try:
            actividades.eliminar(actividad)
        except actividades.ErrorActividad as error:
            messages.error(request, str(error))
            return redirect('ver_actividad', actividad_id=actividad_id)
        messages.success(request, 'Tarea eliminada.')
        return redirect('tutor')

    if accion not in ACCIONES:
        messages.error(request, 'Acción no válida.')
        return redirect('ver_actividad', actividad_id=actividad_id)

    funcion, usa_indice, exito = ACCIONES[accion]
    try:
        if usa_indice:
            funcion(actividad, request.POST.get('indice'))
        else:
            funcion(actividad)
    except actividades.ErrorActividad as error:
        messages.error(request, str(error))
    else:
        if accion == 'aprobar':
            if actividad.estado == Actividad.Estado.PROGRAMADA:
                messages.success(
                    request,
                    f'Tarea programada para el '
                    f'{actividad.fecha_publicacion:%d/%m/%Y}.'
                )
            else:
                messages.success(
                    request,
                    '¡Tarea publicada! Samari ya puede verla.'
                )
        elif exito:
            messages.success(request, exito)
            
    return redirect('ver_actividad', actividad_id=actividad_id)

def juegos(request):
    recompensa = actualizar_recompensas()

    quiere_ping_pong = request.GET.get('abrir_ping_pong') == '1'
    quiere_viborita = request.GET.get('abrir_viborita') == '1'

    abrir_ping_pong = (
        quiere_ping_pong
        and bool(request.session.get('ping_pong_activo'))
        and recompensa.partidas_ping_pong > 0
    )
    abrir_viborita = (
        quiere_viborita
        and not abrir_ping_pong
        and bool(request.session.get('viborita_activo'))
        and recompensa.partidas_viborita > 0
    )

    if (quiere_ping_pong and not abrir_ping_pong) or (quiere_viborita and not abrir_viborita):
        return redirect('juegos')

    if not abrir_ping_pong and request.session.get('ping_pong_activo'):
        request.session['ping_pong_activo'] = False
    if not abrir_viborita and request.session.get('viborita_activo'):
        request.session['viborita_activo'] = False

    juego_abierto = abrir_ping_pong or abrir_viborita

    total_estrellas = (
        RegistroPuntos.objects.aggregate(total=Sum('puntos'))['total'] or 0
    )
    estrellas_en_ciclo = total_estrellas % ESTRELLAS_POR_RECOMPENSA
    estrellas_faltantes = ESTRELLAS_POR_RECOMPENSA - estrellas_en_ciclo
    total_partidas = recompensa.partidas_viborita + recompensa.partidas_ping_pong

    if total_partidas > 0:
        saludo_juegos = '¡Tienes juegos listos! Toca uno para divertirte.'
    else:
        saludo_juegos = (
            f'¡Junta {estrellas_faltantes} estrella{"s" if estrellas_faltantes != 1 else ""} '
            f'más para abrir tus juegos!'
        )

    return render(request, 'aprendizaje/juegos.html', {
        'recompensa': recompensa,
        'estrellas_en_ciclo': estrellas_en_ciclo,
        'estrellas_meta': ESTRELLAS_POR_RECOMPENSA,
        'estrellas_faltantes': estrellas_faltantes,
        'estrellas_lista': [n <= estrellas_en_ciclo for n in range(1, ESTRELLAS_POR_RECOMPENSA + 1)],
        'saludo_juegos': saludo_juegos,
        'abrir_ping_pong': abrir_ping_pong,
        'abrir_viborita': abrir_viborita,
        'juego_abierto': juego_abierto,
    })


def jugar_ping_pong(request):
    recompensa = actualizar_recompensas()

    if recompensa.partidas_ping_pong <= 0:
        messages.info(
            request,
            'Todavía no tienes partidas disponibles de Ping Pong. '
            'Completa actividades para conseguir más.',
        )
        return redirect('juegos')

    request.session['ping_pong_activo'] = True

    return redirect(
        f"{reverse('juegos')}?abrir_ping_pong=1"
    )
    
@require_POST
def finalizar_ping_pong(request):

    if not request.session.get('ping_pong_activo'):
        return JsonResponse({
            'error': 'No existe una partida activa.'
        }, status=400)

    try:
        recompensa = consumir_partida('ping_pong')

    except ValueError as error:
        return JsonResponse({
            'error': str(error)
        }, status=400)

    request.session['ping_pong_activo'] = False

    return JsonResponse({
        'correcto': True,
        'partidas_restantes': recompensa.partidas_ping_pong,
        'mensaje': 'Terminaste tu partida'
    })
    
#JUEGO VIBORITA
def jugar_viborita(request):
    recompensa = actualizar_recompensas()

    if recompensa.partidas_viborita <= 0:
        messages.info(
            request,
            'Todavía no tienes partidas de Viborita. '
            'Completa actividades para conseguir más.',
        )
        return redirect('juegos')
    request.session['viborita_activo'] = True
    return redirect(
        f"{reverse('juegos')}?abrir_viborita=1"
    )
    
@require_POST
def finalizar_viborita(request):
    if not request.session.get('viborita_activo'):
        return JsonResponse({
            'error': 'No existe una partida activa de Viborita.'
        }, status=400)
    try:
        recompensa=consumir_partida('viborita')
    except ValueError as error:
        return JsonResponse({
            'error':str(error)
        },status=400)
    
    request.session['viborita_activo']=False
    
    return JsonResponse({
        'correcto':True,
        'partidas_restantes':recompensa.partidas_viborita,
        'mensaje':'Terminaste tu partida de Viborita'
    })
    
@require_POST
def cancelar_viborita(request):

    request.session['viborita_activo'] = False

    return JsonResponse({
        'correcto': True,
        'mensaje': 'Partida cancelada.'
    })  