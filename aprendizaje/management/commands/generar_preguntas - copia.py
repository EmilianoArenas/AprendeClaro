import json

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from aprendizaje.management.commands.cargar_preguntas import (
    MATERIAS,
    Command as CargarPreguntas,
)
from aprendizaje.models import Materia, Nivel
from aprendizaje.services.generador_preguntas import (
    ContextoNivel,
    ErrorGeneracion,
    generar_nivel,
)
from aprendizaje.services.ia import ErrorIA, descripcion


TOTAL_NIVELES = 12


class Command(BaseCommand):
    help = 'Genera con IA borradores de preguntas para revisar antes de cargarlos'

    def add_arguments(self, parser):
        parser.add_argument(
            '--materia',
            required=True,
            choices=MATERIAS.keys(),
            help='Materia para la que se generan las preguntas'
        )

        parser.add_argument(
            '--nivel',
            type=int,
            help=(
                'Número del nivel (1 a 12). Si se omite, se generan '
                'todos los niveles que todavía no tienen preguntas.'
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

        if numero_nivel is not None and not 1 <= numero_nivel <= TOTAL_NIVELES:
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

        niveles = list(materia.niveles.order_by('numero'))
        titulos = [nivel.titulo for nivel in niveles]

        if numero_nivel is not None:
            numeros = [numero_nivel]
        else:
            numeros = [
                nivel.numero for nivel in niveles
                if not self.tiene_preguntas(
                    carpeta_oficial / self.nombre_archivo(nivel.numero)
                )
                and (
                    forzar
                    or not (
                        carpeta_borradores / self.nombre_archivo(nivel.numero)
                    ).exists()
                )
            ]

            if not numeros:
                self.stdout.write(
                    'No hay niveles pendientes: todos tienen preguntas '
                    'o ya tienen borrador (usa --forzar para regenerarlos).'
                )
                return

        try:
            ia_usada = descripcion()
        except ErrorIA as error:
            raise CommandError(str(error))

        self.stdout.write(
            f'IA: {ia_usada}\n'
            f'Niveles a generar ({MATERIAS[slug]}): '
            + ', '.join(str(n) for n in numeros)
            + '\n'
        )

        generados = []
        fallidos = []

        for numero in numeros:
            nombre = self.nombre_archivo(numero)
            destino = carpeta_borradores / nombre

            if destino.exists() and not forzar:
                raise CommandError(
                    f'Ya existe el borrador {destino}. '
                    'Usa --forzar para reemplazarlo.'
                )

            try:
                nivel = Nivel.objects.get(materia=materia, numero=numero)
            except Nivel.DoesNotExist:
                raise CommandError(
                    f'No existe el nivel {numero} de {materia.nombre}. '
                    'Ejecuta primero: python manage.py crear_niveles'
                )

            if self.tiene_preguntas(carpeta_oficial / nombre):
                self.stdout.write(self.style.WARNING(
                    f'Aviso: {slug}/{nombre} ya tiene preguntas. Si usas '
                    'este borrador, reemplazará a las actuales '
                    '(usan los mismos códigos).'
                ))

            self.stdout.write(
                f'Generando nivel {numero}: {nivel.titulo}... '
                '(puede tardar uno o dos minutos)'
            )

            contexto = ContextoNivel(
                materia_slug=slug,
                materia_nombre=materia.nombre,
                numero=numero,
                titulo=nivel.titulo,
                dificultad=nivel.get_dificultad_display(),
                titulos_niveles=titulos,
            )

            try:
                preguntas = generar_nivel(
                    contexto,
                    max_intentos=intentos,
                    al_reintentar=self.mostrar_reintento,
                )

                CargarPreguntas().validar_preguntas(preguntas, nombre)

            except ErrorIA as error:
                raise CommandError(str(error))

            except (ErrorGeneracion, CommandError) as error:
                self.stdout.write(self.style.ERROR(str(error)))
                fallidos.append(numero)
                continue

            destino.parent.mkdir(parents=True, exist_ok=True)

            with destino.open('w', encoding='utf-8') as archivo:
                json.dump(
                    {'preguntas': preguntas},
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
                f'  1. Revisa cada archivo en {carpeta_borradores}\n'
                '     (lee las preguntas como si fueras la niña).\n'
                f'  2. Copia los aprobados a {carpeta_oficial}\n'
                f'  3. python manage.py cargar_preguntas --materia {slug} '
                '--nivel <número>'
            )

        if fallidos:
            raise CommandError(
                'No se pudieron generar los niveles: '
                + ', '.join(str(n) for n in fallidos)
                + '. Vuelve a intentarlo con --nivel <número>.'
            )

    def mostrar_reintento(self, intento, errores):
        self.stdout.write(self.style.WARNING(
            f'  El borrador {intento} tiene {len(errores)} problema(s); '
            'pidiendo a la IA que los corrija...'
        ))

    @staticmethod
    def nombre_archivo(numero):
        return f'nivel_{numero:02d}.json'

    @staticmethod
    def tiene_preguntas(ruta):
        return ruta.is_file() and bool(ruta.read_text(encoding='utf-8').strip())
