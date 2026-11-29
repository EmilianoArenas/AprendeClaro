import json
import re

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from aprendizaje.models import (
    Materia,
    Nivel,
    Pregunta,
    OpcionRespuesta
)

MATERIAS = {
    'ingles': 'Inglés',
    'espanol': 'Español',
    'matematicas': 'Matemáticas'
}

TIPOS_VALIDOS = {
    'multiple',
    'texto',
    'ordenar',
    'descripcion',
    'pronunciacion',
}

class Command(BaseCommand):
    
    help = 'Importa preguntas desde archivos JSON'

    def add_arguments(self, parser):
        parser.add_argument(
            '--materia',
            choices=MATERIAS.keys(),
            help='Materia que se desea importar'
        )

        parser.add_argument(
            '--nivel',
            type=int,
            help='Número del nivel que se desea importar'
        )

    def handle(self, *args, **options):

        materia_slug = options.get('materia')
        numero_nivel = options.get('nivel')
       

        if numero_nivel is not None and not materia_slug:
            raise CommandError(
            'Debes especificar también --materia.'
        )

        if numero_nivel and numero_nivel < 1:
            raise CommandError(
                'El nivel debe ser mayor o igual a 1.'
            )

        data_dir = (
            Path(settings.BASE_DIR)
            / 'aprendizaje'
            / 'data'
        )

        archivos = []

        if materia_slug:
            carpeta = data_dir / materia_slug

            if numero_nivel:
                archivos = [
                    carpeta / f'nivel_{numero_nivel:02d}.json'
                ]
            else:
                archivos = sorted(carpeta.glob('nivel_*.json'))
        else:
            for slug in MATERIAS:
                carpeta = data_dir / slug
                archivos.extend(
                    sorted(carpeta.glob('nivel_*.json'))
                )

        if not archivos:
            raise CommandError(
                'No se encontraron archivos JSON para importar.'
            )

        total_importadas = 0

        for archivo in archivos:

            if not archivo.exists():
                raise CommandError(
                    f'No existe el archivo: {archivo}'
                )

            match = re.fullmatch(
                r'nivel_(\d{2})\.json',
                archivo.name
            )

            if not match:
                raise CommandError(
                    f'Nombre de archivo incorrecto: {archivo.name}'
                )

            numero = int(match.group(1))
            slug = archivo.parent.name

            if slug not in MATERIAS:
                raise CommandError(
                    f'Materia desconocida: {slug}'
                )

            try:
                with archivo.open('r', encoding='utf-8') as file:
                    contenido = json.load(file)
            except (OSError, json.JSONDecodeError) as error:
                raise CommandError(
                    f'Error leyendo {archivo.name}: {error}'
                )

            preguntas = (
                contenido.get('preguntas')
                if isinstance(contenido, dict)
                else contenido
            )

            if not isinstance(preguntas, list):
                raise CommandError(
                    f'{archivo.name} debe contener una lista de preguntas.'
                )

            if len(preguntas) != 15:
                raise CommandError(
                    f'{archivo.name} debe contener exactamente '
                    f'15 preguntas. Encontradas: {len(preguntas)}.'
                )

            self.validar_preguntas(preguntas, archivo.name)

            with transaction.atomic():

                with transaction.atomic():

                    # Crear materia si no existe
                    materia, _ = Materia.objects.get_or_create(
                        nombre=MATERIAS[slug]
                    )

                    # Determinar dificultad
                    if numero <= 4:
                        dificultad = Nivel.Dificultad.BASICO
                    elif numero <= 8:
                        dificultad = Nivel.Dificultad.INTERMEDIO
                    else:
                        dificultad = Nivel.Dificultad.AVANZADO

                    # Crear nivel si no existe
                    nivel, _ = Nivel.objects.get_or_create(
                        materia=materia,
                        numero=numero,
                        defaults={
                            'dificultad': dificultad,
                            'titulo': f'Nivel {numero}'
                        }
                    )

    # Aquí continúa tu for datos in preguntas:

                for datos in preguntas:

                    imagen = datos.get('imagen', '')

                    if imagen:
                        ruta = (
                            Path(settings.MEDIA_ROOT)
                            / imagen
                        )

                        if not ruta.is_file():
                            raise CommandError(
                                f'No se encontró la imagen: {ruta}'
                            )

                    pregunta, creada = Pregunta.objects.update_or_create(
                        codigo=datos['codigo'],
                        defaults={
                            'nivel': nivel,
                            'enunciado': datos['enunciado'],
                            'tipo': datos['tipo'],
                            'imagen': imagen or None,
                            'respuesta_esperada': datos.get(
                                'respuesta_esperada', ''
                            ),
                            'palabras_clave': datos.get(
                                'palabras_clave', []
                            ),
                            'pista': datos.get('pista', ''),
                            'explicacion': datos.get(
                                'explicacion', ''
                            ),
                            'activa': datos.get('activa', True)
                        }
                    )

                    # Reemplaza las opciones anteriores
                    pregunta.opciones.all().delete()

                    for opcion in datos.get('opciones', []):
                        OpcionRespuesta.objects.create(
                            pregunta=pregunta,
                            texto=opcion.get('texto', ''),
                            imagen=opcion.get('imagen') or None,
                            es_correcta=opcion.get(
                                'es_correcta', False
                            ),
                            orden_correcto=opcion.get(
                                'orden_correcto'
                            )
                        )

                    total_importadas += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f'Importado: {slug} - Nivel {numero}'
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'\nProceso terminado. '
                f'Preguntas procesadas: {total_importadas}'
            )
        )

    def validar_preguntas(self, preguntas, archivo):

        codigos = set()

        for numero, pregunta in enumerate(preguntas, start=1):

            if not isinstance(pregunta, dict):
                raise CommandError(
                    f'{archivo}: pregunta {numero} no es un objeto válido.'
                )

            for campo in ('codigo', 'enunciado', 'tipo'):
                if not pregunta.get(campo):
                    raise CommandError(
                        f'{archivo}: pregunta {numero} '
                        f'no tiene el campo {campo}.'
                    )

            codigo = pregunta['codigo']

            if codigo in codigos:
                raise CommandError(
                    f'{archivo}: código duplicado: {codigo}'
                )

            codigos.add(codigo)

            if pregunta['tipo'] not in TIPOS_VALIDOS:
                raise CommandError(
                    f'{archivo}: tipo inválido en {codigo}.'
                )

            opciones = pregunta.get('opciones', [])

            if not isinstance(opciones, list):
                raise CommandError(
                    f'{archivo}: opciones debe ser una lista en {codigo}.'
                )

            if pregunta['tipo'] == 'multiple':

                if len(opciones) != 3:
                    raise CommandError(
                        f'{codigo}: debe tener exactamente 3 opciones.'
                    )

                correctas = sum(
                    opcion.get('es_correcta', False)
                    for opcion in opciones
                )

                if correctas != 1:
                    raise CommandError(
                        f'{codigo}: debe tener exactamente '
                        'una respuesta correcta.'
                    )

            if pregunta['tipo'] == 'texto':
                if not pregunta.get('respuesta_esperada'):
                    raise CommandError(
                        f'{codigo}: falta respuesta_esperada.'
                    )

            if pregunta['tipo'] == 'ordenar':

                if len(opciones) not in (3, 4):
                    raise CommandError(
                        f'{codigo}: debe tener 3 o 4 elementos.'
                    )

                ordenes = [
                    opcion.get('orden_correcto')
                    for opcion in opciones
                ]

                if (
                    any(orden is None for orden in ordenes)
                    or sorted(ordenes) != list(range(1, len(opciones) + 1))
                ):
                    raise CommandError(
                        f'{codigo}: el orden debe ser consecutivo, '
                        'comenzando en 1.'
                    )

            if pregunta['tipo'] == 'descripcion':
                if not pregunta.get('palabras_clave'):
                    raise CommandError(
                        f'{codigo}: agrega palabras_clave para evaluarla.'
                    )
