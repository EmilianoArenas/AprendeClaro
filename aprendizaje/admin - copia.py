from django.contrib import admin
from .models import (Actividad, Materia, Nivel, Pregunta, OpcionRespuesta, Puntos, Historial)


@admin.register(Materia)
class MateriaAdmin(admin.ModelAdmin):
    list_display=('id','nombre')
    search_fields=('nombre',)
    
@admin.register(Nivel)
class NivelAdmin(admin.ModelAdmin):
    list_display=(
        'id',
        'materia',
        'numero',
        'titulo',
        'dificultad'
    )
    
    
    list_filter = ('materia', 'dificultad')
    search_fields = ('titulo',)
    ordering = ('materia', 'numero')


class OpcionRespuestaInline(admin.TabularInline):
    model = OpcionRespuesta
    extra = 3
    fields=(
        'texto',
        'imagen',
        'es_correcta',
        'orden_correcto'
    )
    
@admin.register(Pregunta)   
class PreguntaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'nivel',
        'tipo',
        'activa'
    )

    list_filter = (
        'nivel__materia',
        'nivel',
        'tipo',
        'activa'
    )

    search_fields = ('enunciado',)
    inlines = [OpcionRespuestaInline]


@admin.register(OpcionRespuesta)
class OpcionRespuestaAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'pregunta',
        'texto',
        'es_correcta'
    )

    list_filter = ('es_correcta',)
    search_fields = ('texto',)


@admin.register(Puntos)
class PuntosAdmin(admin.ModelAdmin):
    list_display = (
        'materia',
        'nivel',
        'puntos',
        'completado'
    )

    list_filter = ('materia', 'completado')


@admin.register(Historial)
class HistorialAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'fecha',
        'total_puntos'
    )

    ordering = ('-fecha',)


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'tema',
        'materia',
        'nivel',
        'cantidad',
        'estado',
        'completada',
        'creada',
    )

    list_filter = ('materia', 'estado', 'completada')
    search_fields = ('tema', 'descripcion')
    readonly_fields = ('creada', 'actualizada', 'publicada', 'proveedor_ia')
