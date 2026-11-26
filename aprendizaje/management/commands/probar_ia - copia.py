import time

from django.core.management.base import BaseCommand

from aprendizaje.services import generador_preguntas as generador
from aprendizaje.services import ia, ia_gemini, ia_local


class Command(BaseCommand):
    help = (
        'Muestra qué IA se usa para generar contenido y revisa que esté lista '
        '(clave de Gemini, conexión con el modelo local). Con --generar hace '
        'una prueba real de una pregunta y mide el tiempo.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--generar',
            action='store_true',
            help='Genera 1 pregunta de prueba con la IA configurada (usa la API o el modelo local).'
        )

    def handle(self, *args, **options):
        try:
            self.stdout.write(f'IA configurada: {ia.descripcion()}\n')
            principal = ia.proveedor()
            otro = ia.respaldo()
        except ia.ErrorIA as error:
            self.stdout.write(self.style.ERROR(str(error)))
            return

        usados = [principal] + ([otro] if otro else [])

        if 'gemini' in usados:
            if ia_gemini.hay_clave():
                self.stdout.write(self.style.SUCCESS(
                    f'Gemini: hay clave configurada (modelo {ia_gemini.modelo()}, '
                    f'respaldo {", ".join(ia_gemini.modelos()[1:]) or "ninguno"}).'
                ))
            else:
                self.stdout.write(self.style.ERROR(
                    'Gemini: falta GEMINI_API_KEY en el .env.'
                ))

        if 'local' in usados:
            ok, mensaje = ia_local.diagnostico()
            estilo = self.style.SUCCESS if ok else self.style.ERROR
            self.stdout.write(estilo(f'Modelo local: {mensaje}'))
        else:
            self.stdout.write(
                'Modelo local: desactivado (para usarlo: IA_PROVEEDOR=local; '
                'ver docs/modelo_local.md).'
            )

        if options['generar']:
            self.prueba_real()

    def prueba_real(self):
        contexto = generador.ContextoActividad(
            materia_slug='matematicas',
            materia_nombre='Matemáticas',
            titulo_nivel='Sumas',
            dificultad='Básico',
            tema='Sumas con frutas',
            descripcion='Sumas sencillas con resultado hasta 10, usando frutas para contar.',
            cantidad=1,
        )

        self.stdout.write('\nGenerando 1 pregunta de prueba...')
        inicio = time.time()
        try:
            preguntas = generador.generar_actividad(contexto)
        except (ia.ErrorIA, generador.ErrorGeneracion) as error:
            self.stdout.write(self.style.ERROR(
                f'Falló después de {time.time() - inicio:.1f} s:\n{error}'
            ))
            return

        pregunta = preguntas[0]
        self.stdout.write(self.style.SUCCESS(f'Listo en {time.time() - inicio:.1f} s:'))
        self.stdout.write(f'  {pregunta["enunciado"]}')
        for opcion in pregunta['opciones']:
            marca = '✓' if opcion['es_correcta'] else ' '
            self.stdout.write(f'   {marca} {opcion["texto"]}')
        self.stdout.write(f'  Pista: {pregunta["pista"]}')
        self.stdout.write(f'  Explicación: {pregunta["explicacion"]}')
