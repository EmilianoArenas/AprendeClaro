from django.urls import path
from aprendizaje import views

urlpatterns = [
    path('', views.listar_materias, name='listar_materias'),

    path(
        'materia/<int:materia_id>/',
        views.listar_niveles,
        name='listar_niveles'
    ),
    
    path(
        'historial/',
        views.historial_tareas,
        name='historial_tareas'
    ),
    
    path(
        'juegos/',
        views.juegos,
        name='juegos'
    ),

    # -- Niveles ------------------------------------------------------------
    path(
        'nivel/<int:nivel_id>/iniciar/',
        views.iniciar_nivel,
        name='iniciar_nivel'
    ),

    path(
        'nivel/<int:nivel_id>/pregunta/',
        views.mostrar_pregunta,
        name='mostrar_pregunta'
    ),

    path(
        'nivel/<int:nivel_id>/contestar/',
        views.contestar_pregunta,
        name='contestar_pregunta'
    ),

    path(
        'nivel/<int:nivel_id>/continuar/',
        views.continuar_pregunta,
        name='continuar_pregunta'
    ),

    path(
        'nivel/<int:nivel_id>/resultado/',
        views.resultado_partida,
        name='resultado_partida'
    ),

    # -- Tareas del tutor (lado de la niña) ---------------------------------
    path(
        'tarea/<int:actividad_id>/iniciar/',
        views.iniciar_actividad,
        name='iniciar_actividad'
    ),

    path(
        'tarea/<int:actividad_id>/pregunta/',
        views.mostrar_pregunta_actividad,
        name='mostrar_pregunta_actividad'
    ),

    path(
        'tarea/<int:actividad_id>/contestar/',
        views.contestar_pregunta_actividad,
        name='contestar_pregunta_actividad'
    ),

    path(
        'tarea/<int:actividad_id>/continuar/',
        views.continuar_pregunta_actividad,
        name='continuar_pregunta_actividad'
    ),

    path(
        'tarea/<int:actividad_id>/resultado/',
        views.resultado_actividad,
        name='resultado_actividad'
    ),

    # -- Voz ----------------------------------------------------------------
    path(
        'voz/',
        views.voz_pollito,
        name='voz_pollito'
    ),

    # -- Zona del tutor -----------------------------------------------------
    path('tutor/', views.tutor, name='tutor'),

    path('tutor/nueva/', views.nueva_actividad, name='nueva_actividad'),

    path(
        'tutor/tarea/<int:actividad_id>/',
        views.ver_actividad,
        name='ver_actividad'
    ),

    path(
        'tutor/tarea/<int:actividad_id>/accion/',
        views.accion_actividad,
        name='accion_actividad'
    ),
    
    path(
    'tarea/<int:actividad_id>/quitar/',
    views.quitar_tarea,
    name='quitar_tarea'
    ),
]
