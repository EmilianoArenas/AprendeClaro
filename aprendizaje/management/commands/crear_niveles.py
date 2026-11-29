
from django.core.management.base import BaseCommand
from aprendizaje.models import Materia, Nivel


class Command(BaseCommand):

    help = 'Crea y actualiza las materias y sus niveles correspondientes'

    def handle(self, *args, **kwargs):

        materias = {
            'Inglés': {
                'descripcion': 'Aprendizaje de vocabulario y frases básicas en inglés.',

                'niveles': [
                    'Saludos y presentaciones',
                    'Números',
                    'Colores',
                    'Animales',
                    'Familia',
                    'Objetos escolares',
                    'Partes del cuerpo',
                    'Alimentos',
                    'Frutas y verduras',
                    'Juguetes y ropa',
                    'Frases sencillas',
                    'Repaso de vocabulario'
                ],

                'dificultades': [
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,

                    Nivel.Dificultad.INTERMEDIO,
                    Nivel.Dificultad.INTERMEDIO,
                    Nivel.Dificultad.INTERMEDIO,

                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                ]
            },

            'Español': {
                'descripcion': 'Lectura, escritura y comprensión del español.',

                'niveles': [
                    'Vocales y letras',
                    'Sílabas',
                    'Formación de palabras',
                    'Vocabulario',
                    'Completar palabras',
                    'Completar oraciones',
                    'Descripción de situaciones',
                    'Secuencias de imágenes',
                    'Ordenar historias',
                    'Cuentos cortos',
                    'Comprensión lectora',
                    'Comprensión lectora (repaso)',
                    'Pronunciación'
                ],

                'dificultades': [
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,

                    Nivel.Dificultad.INTERMEDIO,
                    Nivel.Dificultad.INTERMEDIO,

                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                ]
            },

            'Matemáticas': {
                'descripcion': 'Aprendizaje de números y operaciones matemáticas.',

                'niveles': [
                    'Conteo de objetos',
                    'Reconocimiento de números',
                    'Orden de números',
                    'Unidades y decenas',
                    'Sumas',
                    'Restas',
                    'Figuras geométricas',
                    'Comparación de números',
                    'Patrones de figuras',
                    'Problemas matemáticos'
                ],

                'dificultades': [
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,
                    Nivel.Dificultad.BASICO,

                    Nivel.Dificultad.INTERMEDIO,
                    Nivel.Dificultad.INTERMEDIO,
                    Nivel.Dificultad.INTERMEDIO,

                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                    Nivel.Dificultad.AVANZADO,
                ]
            }
        }

        total_materias = 0
        total_niveles_creados = 0
        total_niveles_actualizados = 0

        for nombre, datos in materias.items():

            # Validar que cada materia tenga la misma cantidad
            # de niveles y dificultades.
            if len(datos['niveles']) != len(datos['dificultades']):
                raise ValueError(
                    f'La materia {nombre} tiene diferente cantidad '
                    f'de niveles y dificultades.'
                )

            # Crear o recuperar materia.
            materia, creada = Materia.objects.get_or_create(
                nombre=nombre,
                defaults={
                    'descripcion': datos['descripcion']
                }
            )

            if creada:
                total_materias += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f'Materia creada: {nombre}'
                    )
                )

            else:
                # Actualizar descripción de la materia.
                materia.descripcion = datos['descripcion']
                materia.save(update_fields=['descripcion'])

            # Crear o actualizar niveles.
            for numero, titulo in enumerate(datos['niveles'], start=1):

                nivel, creado = Nivel.objects.update_or_create(
                    materia=materia,
                    numero=numero,
                    defaults={
                        'titulo': titulo,
                        'dificultad': datos['dificultades'][numero - 1],
                        'descripcion': titulo
                    }
                )

                if creado:
                    total_niveles_creados += 1

                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Nivel creado: {nombre} - {numero}. {titulo}'
                        )
                    )

                else:
                    total_niveles_actualizados += 1

                    self.stdout.write(
                        f'Nivel actualizado: {nombre} - {numero}. {titulo}'
                    )

        self.stdout.write('\n' + '=' * 45)

        self.stdout.write(self.style.SUCCESS('PROCESO TERMINADO'))

        self.stdout.write(f'Materias nuevas: {total_materias}')

        self.stdout.write(f'Niveles nuevos: {total_niveles_creados}')

        self.stdout.write(f'Niveles actualizados: {total_niveles_actualizados}')

        self.stdout.write('=' * 45)
