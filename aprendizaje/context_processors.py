from django.db.models import Sum

from aprendizaje.models import RecompensaJuegos, RegistroPuntos

VISTAS_JUEGO = {
    'mostrar_pregunta',
    'mostrar_pregunta_actividad',
}

VISTAS_TUTOR = {
    'tutor',
    'nueva_actividad',
    'ver_actividad',
}


def estado_global(request):
    match = getattr(request, 'resolver_match', None)
    url_name = match.url_name if match else ''

    es_vista_juego = url_name in VISTAS_JUEGO
    es_vista_tutor = url_name in VISTAS_TUTOR

    total_puntos = (
        RegistroPuntos.objects.aggregate(total=Sum('puntos'))['total'] or 0
    )

    recompensa = RecompensaJuegos.objects.filter(pk=1).first()
    partidas_disponibles_total = (
        (recompensa.partidas_viborita + recompensa.partidas_ping_pong)
        if recompensa else 0
    )

    return {
        'total_puntos_global': total_puntos,
        'partidas_disponibles_total': partidas_disponibles_total,
        'es_vista_juego': es_vista_juego,
        'es_vista_tutor': es_vista_tutor,
    }
