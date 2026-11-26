import sys

from django.core.management.base import BaseCommand, CommandError

from aprendizaje.models import Actividad, Materia, Pregunta
from aprendizaje.services import pollito, voz

MATERIAS = {
    'ingles': 'Inglés',
    'espanol': 'Español',
    'matematicas': 'Matemáticas',
}

MENSAJE_ERROR = (
    '¡Ups! Algo no salió como esperábamos. '
    'No te preocupes, vamos a intentarlo de nuevo.'
)


class Command(BaseCommand):

    help = (
        'Genera por adelantado el audio de todo lo que dice el pollito '
        '(preguntas, opciones, pistas, explicaciones y mensajes), '
        'para que la voz responda al instante.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--materia',
            choices=MATERIAS.keys(),
            help='Generar solo las frases de esta materia.'
        )
        parser.add_argument(
            '--concurrencia',
            type=int,
            default=6,
            help='Frases que se generan al mismo tiempo (por defecto 6).'
        )
        parser.add_argument(
            '--numeros-hasta',
            type=int,
            default=100,
            help='Pregenera los números del 0 a este valor (teclado numérico).'
        )

    def handle(self, *args, **options):
        if voz.proveedor_activo() != 'edge':
            self.stdout.write(self.style.WARNING(
                'VOZ_PROVEEDOR no es "edge": se pregenerará la voz de Edge, '
                'que se usa como respaldo.'
            ))

        textos = self.recolectar_textos(
            options.get('materia'), options['numeros_hasta']
        )
        self.stdout.write(f'Frases distintas encontradas: {len(textos)}')

        contador = {'ok': 0, 'error': 0}

        def al_avanzar(texto, ok):
            contador['ok' if ok else 'error'] += 1
            total = contador['ok'] + contador['error']
            if not ok:
                self.stderr.write(f'  No se pudo generar: {texto[:70]}')
            if total % 25 == 0:
                self.stdout.write(f'  ... {total} frases nuevas procesadas')
                sys.stdout.flush()

        try:
            generados, fallidos = voz.pregenerar_edge(
                textos,
                concurrencia=max(1, options['concurrencia']),
                al_avanzar=al_avanzar,
            )
        except RuntimeError as error:
            raise CommandError(str(error))

        self.stdout.write(self.style.SUCCESS(
            f'\nListo. Audios nuevos: {generados}. '
            f'Fallidos: {fallidos}. '
            f'El resto ya estaba en caché.'
        ))
        if fallidos:
            self.stdout.write(
                'Vuelve a correr el comando para reintentar los que fallaron.'
            )

    def recolectar_textos(self, materia_slug, numeros_hasta):
        textos = []

        materias = Materia.objects.all()
        preguntas = Pregunta.objects.filter(activa=True)

        if materia_slug:
            materias = materias.filter(nombre=MATERIAS[materia_slug])
            preguntas = preguntas.filter(nivel__materia__nombre=MATERIAS[materia_slug])

        # Mensajes generales del pollito.
        textos.append(pollito.SALUDO)
        textos.append(pollito.SALUDO_PREGUNTA)
        textos.append(MENSAJE_ERROR)
        textos.extend(pollito.MENSAJES_RESULTADO.values())
        textos.extend(pollito.PISTA_GENERAL.values())
        for frases in pollito.FELICITACIONES.values():
            textos.extend(frases)

        # Mensaje del camino de niveles (uno por cada "siguiente nivel").
        for materia in materias:
            textos.append(pollito.mensaje_niveles(materia.nombre))
            for nivel in materia.niveles.all():
                textos.append(pollito.mensaje_niveles(materia.nombre, nivel))

        # Preguntas, opciones, pistas y explicaciones.
        for pregunta in preguntas.prefetch_related('opciones'):
            textos.extend(pollito.frases_de_pregunta(pregunta))

        # Tareas del tutor publicadas.
        actividades = Actividad.objects.filter(estado=Actividad.Estado.APROBADA)
        if materia_slug:
            actividades = actividades.filter(materia__nombre=MATERIAS[materia_slug])
        for actividad in actividades:
            textos.append(pollito.mensaje_actividad(actividad))

        # Números que se leen al usar el teclado numérico.
        textos.extend(str(n) for n in range(0, max(0, numeros_hasta) + 1))

        vistos = set()
        unicos = []
        for texto in textos:
            texto = (texto or '').strip()
            if texto and texto not in vistos:
                vistos.add(texto)
                unicos.append(texto)
        return unicos
