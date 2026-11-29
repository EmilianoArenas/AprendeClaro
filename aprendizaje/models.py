from django.db import models
from django.utils import timezone

class Materia(models.Model):
    nombre=models.CharField(max_length=50,unique=True)
    descripcion=models.TextField(blank=True)
    
    def __str__(self):
        return super().__str__()
    
class Nivel(models.Model):
    class Dificultad(models.TextChoices):
        BASICO='basico','Básico'
        INTERMEDIO='intermedio','Intermedio'
        AVANZADO='avanzado','Avanzado'
        
    materia=models.ForeignKey(
        Materia,
        on_delete=models.CASCADE,
        related_name="niveles"
    )
    
    numero=models.PositiveBigIntegerField()
    dificultad=models.CharField(
        max_length=20,
        choices=Dificultad.choices
    )
    
    titulo=models.CharField(max_length=100)
    descripcion=models.TextField(blank=True)
    
    class Meta:
        ordering=["numero"]
        constraints=[
            models.UniqueConstraint(
                fields=['materia','numero'],
                name='unique_nivel_por_materia'
            )
        ]
        
    def __str__(self):
        return super().__str__()


class Actividad(models.Model):
    """
    Tarea que pide el tutor. La IA escribe un borrador, el tutor lo revisa
    y, al aprobarlo, las preguntas se guardan y la niña la ve como
    "Tarea del tutor".
    """

    class Estado(models.TextChoices):
        GENERANDO = 'generando', 'Generando'
        REVISION = 'revision', 'Lista para revisar'
        PROGRAMADA = 'programada', 'Programada'
        APROBADA = 'aprobada', 'Publicada'
        ARCHIVADA = 'archivada', 'Archivada'
        ERROR = 'error', 'Con error'
       

    materia = models.ForeignKey(
        Materia,
        on_delete=models.CASCADE,
        related_name='actividades'
    )
    nivel = models.ForeignKey(
        Nivel,
        on_delete=models.CASCADE,
        related_name='actividades'
    )

    tema = models.CharField(max_length=120)
    descripcion = models.TextField()
    dificultad = models.CharField(
        max_length=20,
        choices=Nivel.Dificultad.choices
    )
    cantidad = models.PositiveSmallIntegerField()

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.GENERANDO
    )
    error = models.TextField(blank=True)
    borrador = models.JSONField(default=list, blank=True)
    proveedor_ia = models.CharField(max_length=100, blank=True)

    creada = models.DateTimeField(auto_now_add=True)
    actualizada = models.DateTimeField(auto_now=True)
    fecha_publicacion=models.DateField(default=timezone.localdate)
    publicada = models.DateTimeField(null=True, blank=True)

    completada = models.BooleanField(default=False)
    quitada = models.BooleanField(default=False)
    mejor_puntos = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-creada']
        verbose_name_plural = 'actividades'

    def __str__(self):
        return f'{self.tema} ({self.materia.nombre})'


class Pregunta(models.Model):
    
    class Tipo(models.TextChoices):
        OPCION_MULTIPLE = 'multiple', 'Opción múltiple'
        TEXTO_CORTO = 'texto', 'Respuesta escrita'
        ORDENAR = 'ordenar', 'Ordenar secuencia'
        DESCRIPCION = 'descripcion', 'Describir imagen'
        PRONUNCIACION = 'pronunciacion', 'Pronunciación'
        
    codigo = models.CharField(
        max_length=100,
        unique=True
    )

    nivel = models.ForeignKey(
        Nivel,
        on_delete=models.CASCADE,
        related_name='preguntas'
    )

    # Solo las preguntas de una tarea del tutor. Esas preguntas no se
    # mezclan con las del nivel.
    actividad = models.ForeignKey(
        Actividad,
        on_delete=models.CASCADE,
        related_name='preguntas',
        null=True,
        blank=True
    )

    enunciado = models.TextField()
    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices
    )

    imagen = models.ImageField(
        upload_to='preguntas/',
        blank=True,
        null=True
    )

    respuesta_esperada = models.CharField(
        max_length=255,
        blank=True
    )

    palabras_clave = models.JSONField(
        default=list,
        blank=True
    )

    pista = models.TextField(blank=True)

    explicacion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.nivel} - Pregunta {self.id}'


class OpcionRespuesta(models.Model):
    
    pregunta = models.ForeignKey(
        Pregunta,
        on_delete=models.CASCADE,
        related_name='opciones'
    )

    texto = models.CharField(max_length=255,blank=True)
    
    imagen=models.ImageField(upload_to='preguntas/opciones',blank=True,null=True)

    es_correcta = models.BooleanField(default=False)

    orden_correcto = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ['orden_correcto', 'id']

    def __str__(self):
        return self.texto
    


class Puntos(models.Model):

    materia = models.ForeignKey(
        Materia,
        on_delete=models.CASCADE
    )

    nivel = models.ForeignKey(
        Nivel,
        on_delete=models.CASCADE
    )

    puntos = models.PositiveIntegerField(default=0)
    completado = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['materia', 'nivel'],
                name='unique_puntos_por_nivel'
            )
        ]

    def __str__(self):
        return f'{self.materia} - Nivel {self.nivel.numero}: {self.puntos} puntos'


class Historial(models.Model):

    fecha = models.DateTimeField(auto_now_add=True)
    total_puntos = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f'{self.fecha} - {self.total_puntos} puntos'

#REGISTRAR PUNTOS    
class RegistroPuntos(models.Model):
    nivel=models.ForeignKey(
        Nivel,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='registros_puntos'
    )
    
    actividad=models.ForeignKey(
        Actividad,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='registros_puntos'
    )
    
    puntos=models.PositiveSmallIntegerField()
    fecha=models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(
                fields=['nivel'],
                condition=models.Q(nivel__isnull=False),
                name='unique_registro_puntos_nivel'
            ),
            models.UniqueConstraint(
                fields=['actividad'],
                condition=models.Q(actividad__isnull=False),
                name='unique_registro_puntos_actividad'
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(nivel__isnull=False, actividad__isnull=True) |
                    models.Q(nivel__isnull=True, actividad__isnull=False)
                ),
                name='registro_puntos_un_solo_origen'
            )
        ]

    def __str__(self):
        origen = self.nivel if self.nivel else self.actividad
        return f'{origen}: +{self.puntos} puntos'

class RecompensaJuegos(models.Model):
    estrellas_procesadas=models.PositiveIntegerField(default=0)
    paquetes_pendientes=models.PositiveIntegerField(default=0)
    partidas_viborita=models.PositiveSmallIntegerField(default=0)
    partidas_ping_pong=models.PositiveSmallIntegerField(default=0)
    actualizada=models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name='Recompensa de juegos'
        verbose_name_plural="Recompensas de juegos"
    
    def __str__(self):
        return (
            f'Viborita: {self.partidas_viborita} | '
            f'Ping Pong: {self.partidas_ping_pong}'
        )
    
