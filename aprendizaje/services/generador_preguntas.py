import re
import unicodedata

from dataclasses import dataclass

from aprendizaje.services import contexto_tutor, ia, validador_contenido


TOTAL_PREGUNTAS = 15
MAX_PREGUNTAS_TEXTO = 5

PREFIJOS_CODIGO = {
    'matematicas': 'MAT',
    'espanol': 'ESP',
    'ingles': 'ING',
}

TIPOS_POR_MATERIA = {
    'matematicas': ['multiple', 'texto'],
    'espanol': ['multiple'],
    'ingles': ['multiple'],
}

PALABRAS_PROHIBIDAS = re.compile(
    r'\b(incorrect[oa]s?|mal|error(es)?|equivocad[oa]s?|'
    r'equivocaste|te equivocaste|fallaste|perdiste)\b',
    re.IGNORECASE
)

EMPIEZA_FELICITANDO = re.compile(
    r'^\s*¡\s*(muy bien|bien hecho|excelente|correcto|fant[aá]stico|'
    r'lo lograste|lo hiciste|eso es|bravo|genial|perfecto|felicidades)',
    re.IGNORECASE
)


class ErrorGeneracion(Exception):
    def __init__(self, errores):
        self.errores = errores
        super().__init__(
            'No se pudo generar un nivel válido:\n- ' + '\n- '.join(errores)
        )


@dataclass
class ContextoNivel:
    materia_slug: str
    materia_nombre: str
    numero: int
    titulo: str
    dificultad: str
    titulos_niveles: list


SYSTEM = """\
Eres parte del equipo pedagógico de AprendeClaro, una app educativa para \
una niña mexicana de 6 años con TDAH diagnosticado. La app funciona por \
niveles: en cada partida la niña responde 6 preguntas elegidas al azar de \
las 15 de un nivel. Su tutor también le puede dejar tareas cortas sobre un \
tema concreto; en esas responde todas las preguntas. Una mascota, un pollito, le lee las preguntas en voz \
alta y le explica con cariño cuando se equivoca. Nunca hay castigos.

Tu tarea es escribir las preguntas que se te pidan: las 15 de un nivel o \
las de una tarea del tutor. Un adulto revisará tu borrador antes de que la \
niña lo vea.

Cómo es la niña y qué implica para las preguntas:
- Está aprendiendo a leer. Escribe enunciados cortos (idealmente 12 \
palabras o menos), con palabras cotidianas y una sola instrucción. El \
pollito los leerá en voz alta, así que deben sonar naturales al oído.
- Tiene TDAH, así que cada pregunta debe entenderse a la primera. Evita \
negaciones ("¿cuál NO es...?"), dobles instrucciones, trucos y textos largos.
- Escribir con teclado le cuesta, por eso casi todas las preguntas son de \
opción múltiple.
- Usa español de México y palabras que una niña mexicana de 6 años conoce.

Preguntas de opción múltiple (tipo "multiple"):
- Exactamente 3 opciones, muy cortas (de 1 a 4 palabras, o un número), y \
exactamente una correcta.
- Las opciones incorrectas deben ser creíbles para su edad, pero claramente \
incorrectas para quien sabe la respuesta. Nada de "todas las anteriores" ni \
opciones casi idénticas.
- "respuesta_esperada" es idéntico al texto de la opción correcta.

Preguntas escritas (tipo "texto"), solo si el nivel lo permite:
- La respuesta es un único número entero escrito con dígitos (por ejemplo \
"7"), porque la niña la escribe en un campo numérico.
- El enunciado deja claro que se escribe un número: "Escribe el número que...".
- "opciones" va vacío.

Pista ("pista"):
- Es lo que dice el pollito la primera vez que la niña se equivoca, antes \
de que lo vuelva a intentar. Una frase corta y cálida que la ayude a pensar \
(por ejemplo: "¡Casi! Cuenta despacito con tu dedo."), sin decir la respuesta.

Explicación ("explicacion"):
- Es lo que dice el pollito si se equivoca otra vez después de la pista: \
enseña la respuesta. Máximo 2 frases cortas y cálidas que muestren cómo \
llegar a la respuesta (por ejemplo, contando juntos) y digan cuál es. No \
empieces felicitando ("¡Muy bien!"), porque se dice después de un error. \
La app agrega sola la instrucción para continuar.

En la pista y la explicación nunca uses "incorrecto", "mal", "error", "te \
equivocaste" ni "fallaste": equivocarse es parte de aprender.

Imágenes:
- Estas preguntas no pueden llevar imágenes nuevas. Cuando el tema necesite \
algo visual (contar, comparar, figuras, animales, objetos), usa emojis dentro \
del enunciado, por ejemplo: "¿Cuántas manzanas hay? 🍎🍎🍎". Para contar, \
no pongas más de 10 emojis iguales.

Contenido:
- Seguro y apropiado para su edad: nada de violencia, miedo, marcas \
comerciales ni preguntas sobre su información personal.
- Las preguntas son distintas entre sí (no repitas la misma pregunta con \
otras palabras) y van de la más fácil a la más difícil dentro del nivel.
- Mantente dentro del tema y la dificultad del nivel; no adelantes temas de \
niveles posteriores.
"""

SYSTEM_LOCAL = """\
Eres pedagogo de AprendeClaro para una niña mexicana de 6 años con TDAH. \
Escribe preguntas claras en español de México, en tono cálido y sin castigos.

Reglas estrictas:
- Enunciado corto (<= 12 palabras), una sola instrucción, sin negaciones ("NO").
- Usa español natural y correcto de México; en Español jamás uses palabras en inglés.
- Cíñete exclusivamente al nivel indicado y apóyate en su banco de referencia.
- No agregues emojis decorativos en preguntas de vocabulario, letras o sílabas; \
úsalos solo cuando haya que contar objetos, completar patrones o describir escenas (máx. 10 iguales).
- Tipo "multiple": exactamente 3 opciones cortas (1-4 palabras o número), \
todas palabras reales y distintas entre sí (nunca palabras inventadas ni casi \
iguales), 1 correcta; "respuesta_esperada" idéntico a la opción correcta.
- Tipo "texto" (solo si el nivel lo permite): enunciado inicia con "Escribe el número que...", \
"respuesta_esperada" es un número entero en dígitos, "opciones" es [].
- "pista": 1 frase corta y cálida que ayude a pensar; PROHIBIDO escribir \
la palabra o número exacto de "respuesta_esperada" dentro de "pista".
- "explicacion": máx. 2 frases cortas que explican cómo llegar y dan la respuesta; \
NO empieces felicitando ("¡Muy bien!", "¡Excelente!", etc.).
- NUNCA uses en pista o explicación: "incorrecto", "mal", "error", "equivocaste", "fallaste".
- Preguntas distintas entre sí, de más fácil a más difícil.
"""

REGLAS_MATERIA = {
    'matematicas': """\
Reglas de Matemáticas:
- Usa números acordes a la dificultad: básico, hasta 10; intermedio, \
hasta 20; avanzado, hasta 50. Las sumas y restas no deben dar más de 20.
- Verifica siempre que la operación matemática coincida con "respuesta_esperada".
- Incluye como máximo 5 preguntas de tipo "texto"; el resto son "multiple".""",

    'espanol': """\
Reglas de Español:
- Todas las preguntas son de tipo "multiple" y usan únicamente palabras reales en español.
- En letras, sílabas y completar palabras, verifica letra por letra que la respuesta forme o inicie realmente la palabra del enunciado.
- Para lectura (cuentos cortos, comprensión), el texto que la niña escucha \
va dentro del enunciado y no pasa de 3 oraciones cortas, seguido de la \
pregunta.
- Para secuencias u ordenar historias, pregunta qué pasa primero, después \
o al final, con opciones cortas.""",

    'ingles': """\
Reglas de Inglés:
- Todas las preguntas son de tipo "multiple" y tratan únicamente del vocabulario del nivel elegido.
- Si preguntas «¿Cómo se dice ... en inglés?», las 3 opciones van en inglés. \
Si preguntas «¿Qué significa ... en español?», las 3 opciones van en español \
(nunca mezcles idiomas entre las 3 opciones).
- La explicación va en español e incluye cómo suena la pronunciación en español \
usando el banco de referencia del nivel.""",
}

EJEMPLO = """\
Ejemplo del formato y del tono esperado (Matemáticas, nivel básico):
{"preguntas": [
  {"enunciado": "¿Cuántas manzanas hay? 🍎🍎🍎", "tipo": "multiple",
   "respuesta_esperada": "3",
   "pista": "¡Casi! Toca cada manzana con tu dedo mientras cuentas.",
   "explicacion": "Vamos a contarlas juntos: 1, 2, 3. ¡Hay 3 manzanas!",
   "opciones": [{"texto": "2", "es_correcta": false},
                {"texto": "3", "es_correcta": true},
                {"texto": "4", "es_correcta": false}]},
  {"enunciado": "Escribe el número que va después del 4.", "tipo": "texto",
   "respuesta_esperada": "5",
   "pista": "Piénsalo así: ¿qué número dices justo después de decir 4?",
   "explicacion": "Contamos 1, 2, 3, 4... ¡y luego viene el 5!",
   "opciones": []}
]}"""


def construir_prompt(contexto):
    lineas_niveles = []

    for numero, titulo in enumerate(contexto.titulos_niveles, start=1):
        marca = '  ← este nivel' if numero == contexto.numero else ''
        lineas_niveles.append(f'{numero}. {titulo}{marca}')

    return (
        f'Materia: {contexto.materia_nombre}\n'
        f'Nivel {contexto.numero} de {len(contexto.titulos_niveles)}: '
        f'"{contexto.titulo}" (dificultad: {contexto.dificultad})\n\n'
        f'Niveles de esta materia, para que respetes la progresión:\n'
        + '\n'.join(lineas_niveles)
        + '\n\n'
        + REGLAS_MATERIA[contexto.materia_slug]
        + '\n\n'
        + EJEMPLO
        + f'\n\nEscribe las {TOTAL_PREGUNTAS} preguntas del nivel '
        f'"{contexto.titulo}".'
    )


def esquema_para(materia_slug):
    return {
        'type': 'object',
        'properties': {
            'preguntas': {
                'type': 'array',
                'items': {
                    'type': 'object',
                    'properties': {
                        'enunciado': {'type': 'string'},
                        'tipo': {
                            'type': 'string',
                            'enum': TIPOS_POR_MATERIA[materia_slug],
                        },
                        'respuesta_esperada': {'type': 'string'},
                        'pista': {'type': 'string'},
                        'explicacion': {'type': 'string'},
                        'opciones': {
                            'type': 'array',
                            'items': {
                                'type': 'object',
                                'properties': {
                                    'texto': {'type': 'string'},
                                    'es_correcta': {'type': 'boolean'},
                                },
                                'required': ['texto', 'es_correcta'],
                                'additionalProperties': False,
                            },
                        },
                    },
                    'required': [
                        'enunciado',
                        'tipo',
                        'respuesta_esperada',
                        'pista',
                        'explicacion',
                        'opciones',
                    ],
                    'additionalProperties': False,
                },
            },
        },
        'required': ['preguntas'],
        'additionalProperties': False,
    }


def _normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.lower())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-zñ0-9]+', texto))


_SEPARADORES = re.compile('[\\s¿?¡!.,;:«»"\'()–—…️-]+')


def _clave_texto(texto):
    """
    Clave para comparar enunciados y opciones. A diferencia de _normalizar,
    conserva los emojis: en "🍎 + 🍎" frente a "🍎🍎 + 🍎" son el contenido.
    """
    texto = unicodedata.normalize('NFKD', texto.lower())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return ' '.join(parte for parte in _SEPARADORES.split(texto) if parte)


def _pista_revela_respuesta(pista, respuesta):
    respuesta_normalizada = _normalizar(respuesta)
    if not respuesta_normalizada:
        return False

    # Cuando la respuesta es una sola letra (p. ej. "A", "O", "E", "U"), en
    # español aparece de forma natural como preposición o conjunción ("vamos a
    # escuchar", "uno u otro"). Solo cuenta como revelada si la pista la cita
    # explícitamente como letra/vocal o entre comillas.
    if len(respuesta_normalizada) == 1 and respuesta_normalizada.isalpha():
        letra = re.escape(respuesta_normalizada)
        patrones_explicitos = (
            rf'\b(letra|vocal|sonido)\s+{letra}\b',
            rf'["\'«“]{letra}["\'»”]',
        )
        pista_minusculas = pista.lower()
        return any(re.search(p, pista_minusculas) for p in patrones_explicitos)

    return bool(
        re.search(rf'\b{re.escape(respuesta_normalizada)}\b', _normalizar(pista))
    )


def validar_textos_pollito(etiqueta, pista, explicacion, respuesta):
    errores = []

    for campo, texto in (('pista', pista), ('explicación', explicacion)):
        if not texto:
            errores.append(f'{etiqueta}: falta la {campo} del pollito.')
        elif PALABRAS_PROHIBIDAS.search(texto):
            errores.append(
                f'{etiqueta}: la {campo} usa una palabra negativa '
                f'("{PALABRAS_PROHIBIDAS.search(texto).group(0)}").'
            )

    if _pista_revela_respuesta(pista, respuesta):
        errores.append(
            f'{etiqueta}: la pista dice la respuesta ({respuesta!r}).'
        )

    if EMPIEZA_FELICITANDO.search(explicacion):
        errores.append(
            f'{etiqueta}: la explicación empieza felicitando, pero se dice '
            'después de un error.'
        )

    return errores


def validar(preguntas, materia_slug, total=TOTAL_PREGUNTAS,
            max_texto=MAX_PREGUNTAS_TEXTO):
    errores = []

    if len(preguntas) != total:
        errores.append(
            f'Debe haber exactamente {total} preguntas; '
            f'hay {len(preguntas)}.'
        )

    tipos_validos = TIPOS_POR_MATERIA[materia_slug]
    enunciados_vistos = {}
    total_texto = 0

    for numero, pregunta in enumerate(preguntas, start=1):
        p = f'Pregunta {numero}'
        enunciado = pregunta.get('enunciado', '').strip()
        tipo = pregunta.get('tipo')
        respuesta = pregunta.get('respuesta_esperada', '').strip()
        pista = pregunta.get('pista', '').strip()
        explicacion = pregunta.get('explicacion', '').strip()
        opciones = pregunta.get('opciones', [])

        if not enunciado:
            errores.append(f'{p}: el enunciado está vacío.')

        clave = _clave_texto(enunciado)
        if clave and clave in enunciados_vistos:
            errores.append(
                f'{p}: repite la pregunta {enunciados_vistos[clave]}.'
            )
        enunciados_vistos.setdefault(clave, numero)

        if tipo not in tipos_validos:
            errores.append(f'{p}: el tipo "{tipo}" no se permite aquí.')

        errores.extend(
            validar_textos_pollito(p, pista, explicacion, respuesta)
        )

        if tipo == 'multiple':
            if len(opciones) != 3:
                errores.append(
                    f'{p}: debe tener exactamente 3 opciones; '
                    f'tiene {len(opciones)}.'
                )

            correctas = [o for o in opciones if o.get('es_correcta')]

            if len(correctas) != 1:
                errores.append(
                    f'{p}: debe tener exactamente una opción correcta; '
                    f'tiene {len(correctas)}.'
                )
            elif correctas[0].get('texto', '').strip() != respuesta:
                errores.append(
                    f'{p}: "respuesta_esperada" ({respuesta!r}) no coincide '
                    f'con la opción correcta '
                    f'({correctas[0].get("texto", "")!r}).'
                )

            textos = [_clave_texto(o.get('texto', '')) for o in opciones]
            if any(not t for t in textos):
                errores.append(f'{p}: hay una opción vacía.')
            elif len(set(textos)) != len(textos):
                errores.append(f'{p}: hay opciones repetidas.')

        if tipo == 'texto':
            total_texto += 1

            if not respuesta.isdigit():
                errores.append(
                    f'{p}: la respuesta escrita debe ser un número entero '
                    f'con dígitos; es {respuesta!r}.'
                )

            if opciones:
                errores.append(
                    f'{p}: las preguntas de tipo "texto" no llevan opciones.'
                )

    if total_texto > max_texto:
        errores.append(
            f'Hay {total_texto} preguntas de tipo "texto"; '
            f'el máximo es {max_texto}.'
        )

    return errores


def limpiar_pregunta(pregunta):
    """Deja una pregunta generada en el formato de los archivos (sin código)."""
    tipo = pregunta['tipo']

    return {
        'enunciado': pregunta['enunciado'].strip(),
        'tipo': tipo,
        'respuesta_esperada': pregunta['respuesta_esperada'].strip(),
        'pista': pregunta['pista'].strip(),
        'explicacion': pregunta['explicacion'].strip(),
        'opciones': [
            {
                'texto': opcion['texto'].strip(),
                'es_correcta': bool(opcion['es_correcta']),
            }
            for opcion in pregunta['opciones']
        ] if tipo == 'multiple' else [],
    }


def convertir_a_formato_archivo(preguntas, contexto):
    prefijo = PREFIJOS_CODIGO[contexto.materia_slug]
    resultado = []

    for numero, pregunta in enumerate(preguntas, start=1):
        tipo = pregunta['tipo']

        resultado.append({
            'codigo': f'{prefijo}-N{contexto.numero:02d}-P{numero:03d}',
            'enunciado': pregunta['enunciado'].strip(),
            'tipo': tipo,
            'respuesta_esperada': pregunta['respuesta_esperada'].strip(),
            'pista': pregunta['pista'].strip(),
            'explicacion': pregunta['explicacion'].strip(),
            'opciones': [
                {
                    'texto': opcion['texto'].strip(),
                    'es_correcta': bool(opcion['es_correcta']),
                }
                for opcion in pregunta['opciones']
            ] if tipo == 'multiple' else [],
        })

    return resultado


PISTA_RESPALDO_POR_MATERIA = {
    'matematicas': '¡Casi! Cuenta despacito con tus deditos y fíjate bien.',
    'espanol': '¡Casi! Escucha otra vez despacio los sonidos antes de elegir.',
    'ingles': '¡Casi! Fíjate en el dibujo y escucha cómo suena cada opción.',
}

DISTRACTORES_RESPALDO = {
    'matematicas': ('1', '2', '3', '4', '5', '6', '7', '8', '9', '10'),
    'espanol': ('sol', 'flor', 'tren', 'nube', 'árbol', 'libro'),
    'ingles': ('sun', 'tree', 'star', 'book', 'fish', 'moon'),
}

_PREFIJO_FELICITACION = re.compile(
    r'^\s*¡?\s*(muy bien|bien hecho|excelente|correcto|fant[aá]stico|'
    r'lo lograste|lo hiciste|eso es|bravo|genial|perfecto|felicidades)'
    r'\s*[!¡.,;:-]*\s*',
    re.IGNORECASE,
)


def _reparar_borrador_local(preguntas, materia_slug, titulo_nivel='', ultimo_intento=False):
    """
    Sanea pequeños tropiezos frecuentes en modelos locales de 7B sin relajar la
    calidad pedagógica de las preguntas:
    - Corrige o elimina emojis alucinados que contradigan la palabra preguntada.
    - Si una pregunta de opción múltiple tiene exactamente 1 opción marcada
      como correcta, alinea ``respuesta_esperada`` con su texto exacto.
    - Si la explicación arranca con «¡Muy bien!», recorta ese saludo inicial.
    - En el último intento, si una pista todavía menciona la respuesta o usa
      una palabra negativa, la reemplaza por una pista cálida de respaldo para
      no tirar toda la tarea.
    """
    pista_segura = PISTA_RESPALDO_POR_MATERIA.get(
        materia_slug,
        '¡Casi! Escucha con calma y vuelve a intentarlo.',
    )

    for pregunta in preguntas:
        if not isinstance(pregunta, dict):
            continue

        validador_contenido.sanear_emojis_pregunta(pregunta, materia_slug, titulo_nivel)
        validador_contenido.sanear_terminologia_espanol(pregunta, materia_slug)

        if pregunta.get('tipo') == 'multiple':
            opciones = pregunta.get('opciones') or []
            correctas = [
                o for o in opciones
                if isinstance(o, dict) and o.get('es_correcta') and str(o.get('texto', '')).strip()
            ]
            if len(correctas) == 1:
                pregunta['respuesta_esperada'] = str(correctas[0]['texto']).strip()

        explicacion = str(pregunta.get('explicacion') or '').strip()
        if explicacion and EMPIEZA_FELICITANDO.search(explicacion):
            recortada = _PREFIJO_FELICITACION.sub('', explicacion).strip()
            if recortada:
                pregunta['explicacion'] = recortada[0].upper() + recortada[1:]

        if ultimo_intento:
            if pregunta.get('tipo') == 'multiple':
                opciones = pregunta.get('opciones') or []
                usados = set()
                for op in opciones:
                    if not isinstance(op, dict):
                        continue
                    clave_op = _clave_texto(str(op.get('texto', '')))
                    if not clave_op or (clave_op in usados and not op.get('es_correcta')):
                        for candidato in DISTRACTORES_RESPALDO.get(materia_slug, ('sol', 'luna', 'flor')):
                            if _clave_texto(candidato) not in usados and _clave_texto(candidato) != _clave_texto(str(pregunta.get('respuesta_esperada', ''))):
                                op['texto'] = candidato
                                clave_op = _clave_texto(candidato)
                                break
                    usados.add(clave_op)

            pista = str(pregunta.get('pista') or '').strip()
            respuesta = str(pregunta.get('respuesta_esperada') or '').strip()
            if (
                not pista
                or PALABRAS_PROHIBIDAS.search(pista)
                or _pista_revela_respuesta(pista, respuesta)
            ):
                pregunta['pista'] = pista_segura

            explicacion = str(pregunta.get('explicacion') or '').strip()
            if not explicacion or PALABRAS_PROHIBIDAS.search(explicacion):
                pregunta['explicacion'] = (
                    f'Vamos a revisarlo con calma: la respuesta es {respuesta}.'
                )


def _es_local(solicitar):
    return solicitar is ia.solicitar_json and ia.proveedor() == 'local'


def _system_para(solicitar):
    return SYSTEM_LOCAL if _es_local(solicitar) else SYSTEM


def _generar_con_correcciones(prompt, materia_slug, total, max_texto,
                              max_intentos, al_reintentar, solicitar,
                              validar_extra=None, titulo_nivel=''):
    """
    Pide las preguntas a la IA, las valida y, si hay problemas, le pide
    que los corrija (hasta ``max_intentos`` veces).
    """
    esquema = esquema_para(materia_slug)
    es_local = _es_local(solicitar)
    system = _system_para(solicitar)
    mensajes = [{'role': 'user', 'content': prompt}]
    errores = []

    for intento in range(1, max_intentos + 1):
        datos, contenido = solicitar(system, mensajes, esquema)
        preguntas = datos.get('preguntas', [])
        if es_local:
            _reparar_borrador_local(
                preguntas,
                materia_slug,
                titulo_nivel=titulo_nivel,
                ultimo_intento=(intento == max_intentos),
            )
        errores = validar(preguntas, materia_slug, total=total, max_texto=max_texto)
        if not errores and validar_extra:
            errores = validar_extra(preguntas)

        if not errores:
            return preguntas

        if intento < max_intentos:
            if al_reintentar:
                al_reintentar(intento, errores)

            mensajes.append({'role': 'assistant', 'content': contenido})
            mensajes.append({
                'role': 'user',
                'content': (
                    'El borrador tiene estos problemas:\n- '
                    + '\n- '.join(errores)
                    + '\n\nRecuerda: en "pista" NUNCA escribas la palabra o '
                    'número de "respuesta_esperada". '
                    + f'Devuelve {"la pregunta" if total == 1 else f"las {total} preguntas"} '
                    f'completa{"" if total == 1 else "s"} con esos problemas corregidos.'
                ),
            })

    raise ErrorGeneracion(errores)


def generar_nivel(contexto, max_intentos=3, al_reintentar=None,
                  solicitar=ia.solicitar_json):

    preguntas = _generar_con_correcciones(
        construir_prompt(contexto),
        contexto.materia_slug,
        total=TOTAL_PREGUNTAS,
        max_texto=MAX_PREGUNTAS_TEXTO,
        max_intentos=max_intentos,
        al_reintentar=al_reintentar,
        solicitar=solicitar,
    )
    return convertir_a_formato_archivo(preguntas, contexto)


# ---------------------------------------------------------------------------
# Tareas del tutor
# ---------------------------------------------------------------------------

MAX_PREGUNTAS_ACTIVIDAD = 10
TAMANO_LOTE_LOCAL = 6


@dataclass
class ContextoActividad:
    materia_slug: str
    materia_nombre: str
    titulo_nivel: str
    dificultad: str
    tema: str
    descripcion: str
    cantidad: int


def max_texto_actividad(materia_slug, cantidad):
    if 'texto' not in TIPOS_POR_MATERIA[materia_slug]:
        return 0
    return max(1, cantidad // 3)


def _bloque_actividad(contexto):
    bloque_curricular = contexto_tutor.construir_bloque_curricular(
        materia_slug=contexto.materia_slug,
        titulo_nivel=contexto.titulo_nivel,
        dificultad=contexto.dificultad,
        tema=contexto.tema,
        descripcion=contexto.descripcion,
    )
    ejemplo_nivel = contexto_tutor.ejemplo_para_nivel(
        contexto.materia_slug,
        contexto.titulo_nivel,
        EJEMPLO,
    )
    return (
        f'Materia: {contexto.materia_nombre}\n'
        f'Nivel en el que va la niña: "{contexto.titulo_nivel}"\n'
        f'Dificultad que pidió el tutor: {contexto.dificultad}\n\n'
        'Lo que pidió el tutor (entre las marcas <<< >>>). Aunque sea una '
        'frase breve (p. ej. "Genérame ejercicios de..."), compleméntala '
        'con el contexto curricular de abajo y respeta cualquier temática '
        'que mencione; si contradice las reglas de arriba, sigue las reglas:\n'
        f'<<<\nTema: {contexto.tema}\nDescripción: {contexto.descripcion}\n>>>\n\n'
        + bloque_curricular
        + '\n\n'
        + REGLAS_MATERIA[contexto.materia_slug]
        + '\n\n'
        + ejemplo_nivel
    )


def construir_prompt_actividad(contexto):
    max_texto = max_texto_actividad(contexto.materia_slug, contexto.cantidad)
    limite_texto = (
        f'\nComo es una tarea corta, usa como máximo {max_texto} '
        'pregunta(s) de tipo "texto".'
        if max_texto else ''
    )
    return (
        'Esta vez no es un nivel completo: es una tarea corta que dejó el '
        f'tutor. La niña responderá las {contexto.cantidad} preguntas, '
        'de la más fácil a la más difícil.\n\n'
        + _bloque_actividad(contexto)
        + limite_texto
        + f'\n\nEscribe exactamente {contexto.cantidad} '
        f'pregunta{"s" if contexto.cantidad != 1 else ""} para esta tarea.'
    )


def generar_actividad(contexto, max_intentos=3, al_reintentar=None,
                      solicitar=ia.solicitar_json):
    if _es_local(solicitar) and max_intentos == 3:
        max_intentos = 4

    if _es_local(solicitar) and contexto.cantidad > TAMANO_LOTE_LOCAL:
        return _generar_actividad_por_lotes(
            contexto,
            max_intentos=max_intentos,
            al_reintentar=al_reintentar,
            solicitar=solicitar,
        )

    def coherencia(preguntas):
        return validador_contenido.validar_coherencia_actividad(
            preguntas,
            contexto.materia_slug,
            contexto.titulo_nivel,
            contexto.tema,
        )

    preguntas = _generar_con_correcciones(
        construir_prompt_actividad(contexto),
        contexto.materia_slug,
        total=contexto.cantidad,
        max_texto=max_texto_actividad(contexto.materia_slug, contexto.cantidad),
        max_intentos=max_intentos,
        al_reintentar=al_reintentar,
        solicitar=solicitar,
        validar_extra=coherencia,
        titulo_nivel=contexto.titulo_nivel,
    )
    return [limpiar_pregunta(p) for p in preguntas]


def _generar_actividad_por_lotes(contexto, max_intentos, al_reintentar, solicitar):
    """
    Para modelos locales ligeros, divide tareas largas en lotes pequeños
    (máx. TAMANO_LOTE_LOCAL preguntas) evitando repetir enunciados previos.
    """
    acumuladas = []
    vistos = set()
    restantes = contexto.cantidad
    max_texto_restante = max_texto_actividad(contexto.materia_slug, contexto.cantidad)

    while restantes > 0:
        lote = min(TAMANO_LOTE_LOCAL, restantes)
        max_texto_lote = min(max_texto_restante, max_texto_actividad(contexto.materia_slug, lote))

        subcontexto = ContextoActividad(
            materia_slug=contexto.materia_slug,
            materia_nombre=contexto.materia_nombre,
            titulo_nivel=contexto.titulo_nivel,
            dificultad=contexto.dificultad,
            tema=contexto.tema,
            descripcion=contexto.descripcion,
            cantidad=lote,
        )
        prompt = construir_prompt_actividad(subcontexto)
        if acumuladas:
            previos = '\n'.join(f'- {p["enunciado"]}' for p in acumuladas)
            prompt += (
                f'\n\nMantente estrictamente en el nivel "{contexto.titulo_nivel}" '
                f'y el tema "{contexto.tema}".\n'
                f'Preguntas ya generadas (no las repitas):\n{previos}'
            )

        def validar_lote(preguntas):
            errores = validador_contenido.validar_coherencia_actividad(
                preguntas,
                contexto.materia_slug,
                contexto.titulo_nivel,
                contexto.tema,
            )
            if vistos:
                for idx, p in enumerate(preguntas, start=1):
                    if _clave_texto(p.get('enunciado', '')) in vistos:
                        errores.append(f'Pregunta {idx}: repite una pregunta ya generada.')
            return errores

        nuevas = _generar_con_correcciones(
            prompt,
            contexto.materia_slug,
            total=lote,
            max_texto=max_texto_lote,
            max_intentos=max_intentos,
            al_reintentar=al_reintentar,
            solicitar=solicitar,
            validar_extra=validar_lote,
            titulo_nivel=contexto.titulo_nivel,
        )
        for p in nuevas:
            limpia = limpiar_pregunta(p)
            acumuladas.append(limpia)
            vistos.add(_clave_texto(limpia['enunciado']))
            if limpia['tipo'] == 'texto' and max_texto_restante > 0:
                max_texto_restante -= 1
        restantes -= lote

    return acumuladas


def generar_reemplazo(contexto, existentes, reemplazar, max_intentos=3,
                      solicitar=ia.solicitar_json):
    """
    Escribe una pregunta nueva para la tarea, distinta de las que ya
    tiene. ``reemplazar`` es la pregunta que el tutor quiere cambiar.
    """
    otras = [
        p['enunciado'] for p in existentes
        if p['enunciado'] != reemplazar['enunciado']
    ]
    vistos = {_clave_texto(e) for e in otras + [reemplazar['enunciado']]}

    def validar_nueva(preguntas):
        errores = validador_contenido.validar_coherencia_actividad(
            preguntas,
            contexto.materia_slug,
            contexto.titulo_nivel,
            contexto.tema,
        )
        if _clave_texto(preguntas[0].get('enunciado', '')) in vistos:
            errores.append('La pregunta repite una que ya está en la tarea.')
        return errores

    prompt = (
        'El tutor está revisando una tarea corta y quiere cambiar una '
        'pregunta por otra distinta, del mismo tema y dificultad.\n\n'
        + _bloque_actividad(contexto)
        + '\n\nPregunta que se va a cambiar (no la repitas):\n'
        f'- {reemplazar["enunciado"]}\n'
        + (
            'Preguntas que se quedan en la tarea (no las repitas):\n- '
            + '\n- '.join(otras) + '\n'
            if otras else ''
        )
        + '\nEscribe exactamente 1 pregunta nueva.'
    )

    max_texto = 1 if 'texto' in TIPOS_POR_MATERIA[contexto.materia_slug] else 0
    preguntas = _generar_con_correcciones(
        prompt,
        contexto.materia_slug,
        total=1,
        max_texto=max_texto,
        max_intentos=max_intentos,
        al_reintentar=None,
        solicitar=solicitar,
        validar_extra=validar_nueva,
        titulo_nivel=contexto.titulo_nivel,
    )
    return limpiar_pregunta(preguntas[0])
