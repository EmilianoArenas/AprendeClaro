import json

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from aprendizaje.management.commands.cargar_preguntas import (
    MATERIAS,
    Command as CargarPreguntas,
)
from aprendizaje.management.commands.generar_preguntas import (
    Command as GenerarPreguntas,
)
from aprendizaje.models import Materia, Nivel
from aprendizaje.services.generador_preguntas import ErrorGeneracion
from aprendizaje.services.ia import ErrorIA, descripcion
from aprendizaje.services.textos_pollito import generar_textos


nombre_archivo = GenerarPreguntas.nombre_archivo
tiene_preguntas = GenerarPreguntas.tiene_preguntas


class Command(BaseCommand):
    help = 'Escribe con IA las pistas y explicaciones del pollito para preguntas existentes'

    def add_arguments(self, parser):
        parser.add_argument(
            '--materia',
            required=True,
            choices=MATERIAS.keys(),
            help='Materia de las preguntas'
        )

        parser.add_argument(
            '--nivel',
            type=int,
            help=(
                'Número del nivel (1 a 12). Si se omite, se procesan '
                'todos los niveles que tienen preguntas.'
            )
        )

        parser.add_argument(
            '--forzar',
            action='store_true',
            help='Reemplaza el borrador si ya existe'
        )

        parser.add_argument(
            '--intentos',
            type=int,
            default=3,
            help='Veces que se le pide a la IA corregir el borrador (por defecto 3)'
        )

    def handle(self, *args, **options):
        slug = options['materia']
        numero_nivel = options.get('nivel')
        forzar = options['forzar']
        intentos = options['intentos']

        if numero_nivel is not None and not 1 <= numero_nivel <= 12:
            raise CommandError('El nivel debe estar entre 1 y 12.')

        if intentos < 1:
            raise CommandError('--intentos debe ser al menos 1.')

        data_dir = Path(settings.BASE_DIR) / 'aprendizaje' / 'data'
        carpeta_oficial = data_dir / slug
        carpeta_borradores = data_dir / 'borradores' / slug

        try:
            materia = Materia.objects.get(nombre=MATERIAS[slug])
        except Materia.DoesNotExist:
            raise CommandError(
                'No existe la materia en la base de datos. '
                'Ejecuta primero: python manage.py crear_niveles'
            )

        if numero_nivel is not None:
            numeros = [numero_nivel]

            if not tiene_preguntas(carpeta_oficial / nombre_archivo(numero_nivel)):
                raise CommandError(
                    f'{slug}/{nombre_archivo(numero_nivel)} no tiene preguntas. '
                    'Para crearlas usa: python manage.py generar_preguntas'
                )
        else:
            numeros = [
                numero for numero in range(1, 13)
                if tiene_preguntas(carpeta_oficial / nombre_archivo(numero))
            ]

            if not numeros:
                raise CommandError(f'Ningún nivel de {slug} tiene preguntas.')

        try:
            ia_usada = descripcion()
        except ErrorIA as error:
            raise CommandError(str(error))

        self.stdout.write(
            f'IA: {ia_usada}\n'
            f'Niveles a procesar ({MATERIAS[slug]}): '
            + ', '.join(str(n) for n in numeros)
            + '\n'
        )

        generados = []
        fallidos = []

        for numero in numeros:
            nombre = nombre_archivo(numero)
            destino = carpeta_borradores / nombre

            if destino.exists() and not forzar:
                self.stdout.write(self.style.WARNING(
                    f'Se omite el nivel {numero}: ya existe el borrador '
                    f'{destino} (usa --forzar para reemplazarlo).'
                ))
                continue

            try:
                nivel = Nivel.objects.get(materia=materia, numero=numero)
            except Nivel.DoesNotExist:
                raise CommandError(
                    f'No existe el nivel {numero} de {materia.nombre}. '
                    'Ejecuta primero: python manage.py crear_niveles'
                )

            preguntas = self.leer_preguntas(carpeta_oficial / nombre)

            self.stdout.write(
                f'Escribiendo textos del pollito para el nivel {numero}: '
                f'{nivel.titulo}... (puede tardar uno o dos minutos)'
            )

            try:
                actualizadas = generar_textos(
                    preguntas,
                    materia.nombre,
                    nivel.titulo,
                    media_root=settings.MEDIA_ROOT,
                    max_intentos=intentos,
                    al_reintentar=self.mostrar_reintento,
                )

                CargarPreguntas().validar_preguntas(actualizadas, nombre)

            except ErrorIA as error:
                raise CommandError(str(error))

            except (ErrorGeneracion, CommandError) as error:
                self.stdout.write(self.style.ERROR(str(error)))
                fallidos.append(numero)
                continue

            destino.parent.mkdir(parents=True, exist_ok=True)

            with destino.open('w', encoding='utf-8') as archivo:
                json.dump(
                    {'preguntas': actualizadas},
                    archivo,
                    ensure_ascii=False,
                    indent=2
                )
                archivo.write('\n')

            generados.append(numero)
            self.stdout.write(self.style.SUCCESS(f'Borrador guardado: {destino}'))

        self.stdout.write('')

        if generados:
            self.stdout.write(self.style.SUCCESS(
                f'Borradores generados: {len(generados)}'
            ))
            self.stdout.write(
                '\nSiguientes pasos:\n'
                f'  1. Revisa en {carpeta_borradores} las pistas y '
                'explicaciones\n'
                '     (solo cambiaron esos dos campos).\n'
                f'  2. Copia los aprobados a {carpeta_oficial}\n'
                f'  3. python manage.py cargar_preguntas --materia {slug} '
                '--nivel <número>'
            )

        if fallidos:
            raise CommandError(
                'No se pudieron procesar los niveles: '
                + ', '.join(str(n) for n in fallidos)
                + '. Vuelve a intentarlo con --nivel <número>.'
            )

    def leer_preguntas(self, ruta):
        try:
            contenido = json.loads(ruta.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as error:
            raise CommandError(f'Error leyendo {ruta.name}: {error}')

        preguntas = (
            contenido.get('preguntas')
            if isinstance(contenido, dict)
            else contenido
        )

        if not isinstance(preguntas, list):
            raise CommandError(f'{ruta.name} debe contener una lista de preguntas.')

        return preguntas

    def mostrar_reintento(self, intento, errores):
        self.stdout.write(self.style.WARNING(
            f'  El borrador {intento} tiene {len(errores)} problema(s); '
            'pidiendo a la IA que los corrija...'
        ))
