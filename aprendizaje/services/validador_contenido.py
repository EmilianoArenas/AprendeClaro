"""
Validadores determinísticos de coherencia pedagógica, lingüística, matemática
y visual (emojis) para las tareas generadas por IA (especialmente modelos
locales ligeros de 7B parámetros).
"""

import re
import unicodedata

EMOJI_POR_PALABRA = {
    # Cuerpo humano
    'cabeza': '🙂',
    'ojo': '👀', 'ojos': '👀',
    'nariz': '👃',
    'boca': '👄',
    'oreja': '👂', 'orejas': '👂',
    'mano': '✋', 'manos': '✋',
    'brazo': '💪', 'brazos': '💪',
    'pierna': '🦵', 'piernas': '🦵',
    'pie': '🦶', 'pies': '🦶',
    'cabello': '💇', 'pelo': '💇',
    # Animales
    'perro': '🐶', 'perrito': '🐶',
    'gato': '🐱', 'gatito': '🐱',
    'vaca': '🐮',
    'cerdo': '🐷', 'puerco': '🐷',
    'pato': '🦆',
    'pollo': '🐥', 'pollito': '🐥',
    'conejo': '🐰',
    'pez': '🐟', 'peces': '🐟',
    'oso': '🐻',
    'leon': '🦁',
    'mono': '🐒',
    'elefante': '🐘',
    'tortuga': '🐢',
    'pajaro': '🐦', 'ave': '🐦',
    'caballo': '🐴',
    'abeja': '🐝',
    'mariposa': '🦋',
    'sapo': '🐸', 'rana': '🐸',
    'raton': '🐭',
    'dinosaurio': '🦕', 'dinosaurios': '🦕',
    # Casa, escuela y objetos
    'casa': '🏠',
    'cama': '🛏️',
    'silla': '🪑',
    'puerta': '🚪',
    'ventana': '🪟',
    'vaso': '🥛',
    'libro': '📚', 'libros': '📚',
    'cuaderno': '📓',
    'lapiz': '✏️', 'lapices': '✏️',
    'mochila': '🎒',
    'tijeras': '✂️',
    'regla': '📏',
    'pelota': '⚽', 'pelotas': '⚽',
    'carro': '🚗', 'coche': '🚗', 'carrito': '🚗',
    'tren': '🚂',
    'avion': '✈️',
    'globo': '🎈', 'globos': '🎈',
    'muneca': '🪆',
    'zapato': '👟', 'zapatos': '👟',
    'camisa': '👕',
    'vestido': '👗',
    'sombrero': '👒',
    # Naturaleza y alimentos
    'sol': '☀️',
    'luna': '🌙',
    'estrella': '⭐', 'estrellas': '⭐',
    'nube': '☁️',
    'flor': '🌸', 'flores': '🌸',
    'arbol': '🌳',
    'manzana': '🍎', 'manzanas': '🍎',
    'platano': '🍌', 'platanos': '🍌', 'banana': '🍌',
    'fresa': '🍓', 'fresas': '🍓',
    'naranja': '🍊', 'naranjas': '🍊',
    'uva': '🍇', 'uvas': '🍇',
    'sandia': '🍉',
    'pera': '🍐',
    'limon': '🍋',
    'zanahoria': '🥕',
    'elote': '🌽',
    'tomate': '🍅',
    'agua': '💧',
    'leche': '🥛',
    'pan': '🍞',
    'queso': '🧀',
    'huevo': '🥚',
    'galleta': '🍪', 'galletas': '🍪',
    'pastel': '🎂',
    'helado': '🍦',
}

_RANGO_EMOJI = re.compile(
    r'[\U0001F300-\U0001FAFF\u2600-\u27BF]+(?:\uFE0F|\u200D[\U0001F300-\U0001FAFF\u2600-\u27BF]+)*'
)

NIVELES_ESCENA_VISUAL = {
    'Descripción de situaciones',
    'Secuencias de imágenes',
    'Patrones de figuras',
    'Conteo de objetos',
}


def _sin_acentos(texto):
    texto = unicodedata.normalize('NFKD', (texto or '').strip().lower())
    return ''.join(c for c in texto if not unicodedata.combining(c))


def sanear_emojis_pregunta(pregunta, materia_slug, titulo_nivel):
    """
    Evita emojis alucinados que contradigan la palabra preguntada (por ejemplo
    ``👄 «nariz»`` o ``🐟 vaca``) en preguntas verbales de Inglés y Español.
    """
    if materia_slug == 'matematicas' or titulo_nivel in NIVELES_ESCENA_VISUAL:
        return

    enunciado = str(pregunta.get('enunciado') or '')
    if not _RANGO_EMOJI.search(enunciado):
        return

    # Busca primero palabras entre comillas («nariz», "boca") y luego sustantivos conocidos.
    candidatos = re.findall(r'[«"“]([a-záéíóúüñA-ZÁÉÍÓÚÜÑ]+)[»"”]', enunciado)
    if not candidatos:
        candidatos = re.findall(r'[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]{3,}', enunciado)

    emoji_correcto = None
    for palabra in candidatos:
        clave = _sin_acentos(palabra)
        if clave in EMOJI_POR_PALABRA:
            emoji_correcto = EMOJI_POR_PALABRA[clave]
            break

    if emoji_correcto:
        # Sustituye el primer emoji por el canónico y elimina emojis extra sueltos.
        reemplazado = [False]

        def _reemplazar(match):
            if not reemplazado[0]:
                reemplazado[0] = True
                return emoji_correcto
            return ''

        nuevo = _RANGO_EMOJI.sub(_reemplazar, enunciado)
    else:
        # Si no corresponde a ninguna palabra conocida, quita el emoji alucinado.
        nuevo = _RANGO_EMOJI.sub('', enunciado)

    pregunta['enunciado'] = re.sub(r'\s{2,}', ' ', nuevo).strip()


def sanear_terminologia_espanol(pregunta, materia_slug):
    """
    Si el modelo pregunta «¿Qué sílaba falta...?» pero la respuesta es una sola
    letra (p. ej. "a"), ajusta la palabra «sílaba» a «letra» (y viceversa).
    """
    if materia_slug != 'espanol':
        return
    respuesta = str(pregunta.get('respuesta_esperada') or '').strip()
    enunciado = str(pregunta.get('enunciado') or '')
    explicacion = str(pregunta.get('explicacion') or '')
    if len(respuesta) == 1 and respuesta.isalpha() and 'sílaba falta' in enunciado.lower():
        pregunta['enunciado'] = re.sub(r's[ií]laba(\s+falta)', r'letra\1', enunciado, flags=re.IGNORECASE)
        pregunta['explicacion'] = re.sub(r'\bs[ií]laba\b', 'letra', explicacion, flags=re.IGNORECASE)
    elif len(respuesta) >= 2 and respuesta.isalpha() and 'letra falta' in enunciado.lower():
        pregunta['enunciado'] = re.sub(r'letra(\s+falta)', r'sílaba\1', enunciado, flags=re.IGNORECASE)
        pregunta['explicacion'] = re.sub(r'\bletra\b', 'sílaba', explicacion, flags=re.IGNORECASE)


def validar_coherencia_actividad(preguntas, materia_slug, titulo_nivel='', tema=''):
    """
    Verifica que el contenido lingüístico, matemático y temático de cada
    pregunta sea verdadero y coherente con el nivel elegido.
    """
    errores = []
    nivel_norm = _sin_acentos(titulo_nivel)
    tema_norm = _sin_acentos(tema)

    for idx, pregunta in enumerate(preguntas, start=1):
        p = f'Pregunta {idx}'
        enunciado = str(pregunta.get('enunciado') or '').strip()
        respuesta = str(pregunta.get('respuesta_esperada') or '').strip()
        explicacion = str(pregunta.get('explicacion') or '').strip()

        errores.extend(_validar_palabra_incompleta(p, enunciado, respuesta, nivel_norm))
        errores.extend(_validar_union_silabas(p, enunciado, respuesta))
        errores.extend(_validar_letra_o_silaba_inicial(p, enunciado, respuesta))

        if materia_slug == 'matematicas':
            errores.extend(_validar_matematicas(p, enunciado, respuesta))

        if materia_slug == 'ingles':
            errores.extend(_validar_tema_ingles(p, enunciado, respuesta, explicacion, nivel_norm, tema_norm))

    return errores


def _validar_palabra_incompleta(etiqueta, enunciado, respuesta, nivel_norm):
    errores = []
    # Si estamos en "Completar palabras", el enunciado debe mostrar un hueco con "_".
    if 'completar palabras' in nivel_norm and '_' not in enunciado:
        errores.append(
            f'{etiqueta}: en "Completar palabras" el enunciado debe incluir la '
            'palabra con un guion bajo "_" donde falta la letra o sílaba '
            '(por ejemplo «ga_o» para «gato»).'
        )
        return errores

    if '_' not in enunciado:
        return errores

    # Evita oraciones de "Completar oraciones" donde el hueco es una palabra entera (" ___ ").
    tokens_con_hueco = re.findall(r'[a-záéíóúüñA-ZÁÉÍÓÚÜÑ_]+', enunciado)
    palabras_parciales = [
        t for t in tokens_con_hueco
        if '_' in t and re.search(r'[a-záéíóúüñA-ZÁÉÍÓÚÜÑ]', t)
    ]
    if not palabras_parciales:
        return errores

    patron = palabras_parciales[0]
    # Prohibir múltiples huecos separados tipo "c_a_t" o "p_u_p".
    if len(re.findall(r'_+', patron)) > 1:
        errores.append(
            f'{etiqueta}: "{patron}" tiene varios guiones bajos separados; '
            'usa un solo hueco continuo (por ejemplo «ga_o»).'
        )
        return errores

    reconstruida = re.sub(r'_+', respuesta.strip(), patron)
    reconstruida_norm = _sin_acentos(reconstruida)

    # Si el enunciado nombra la palabra objetivo ("para decir «casa»"), debe coincidir.
    m_objetivo = re.search(
        r'(?:para decir|formar|palabra)\s+(?:[^\w«"“]*)[«"“]?([a-záéíóúüñA-ZÁÉÍÓÚÜÑ]{3,})[»"”]?',
        enunciado,
        re.IGNORECASE,
    )
    if m_objetivo:
        objetivo = m_objetivo.group(1)
        if _sin_acentos(objetivo) != reconstruida_norm and _sin_acentos(objetivo) != _sin_acentos(patron):
            errores.append(
                f'{etiqueta}: al poner "{respuesta}" en "{patron}" se forma '
                f'"{reconstruida}", que no coincide con "{objetivo}".'
            )

    return errores


def _validar_union_silabas(etiqueta, enunciado, respuesta):
    # Detecta patrones como «ca» + «sa» o "pe" + "lo" + "ta"
    if '+' not in enunciado or not re.search(r'(?:s[ií]labas|letras|juntas|unes)', enunciado, re.IGNORECASE):
        return []

    piezas = re.findall(r'[«"“]([a-záéíóúüñA-ZÁÉÍÓÚÜÑ]{1,5})[»"”]', enunciado)
    if len(piezas) >= 2:
        unida = ''.join(piezas)
        if _sin_acentos(unida) != _sin_acentos(respuesta):
            return [
                f'{etiqueta}: al unir {" + ".join(piezas)} se forma '
                f'"{unida}", pero respuesta_esperada dice "{respuesta}".'
            ]
    return []


def _validar_letra_o_silaba_inicial(etiqueta, enunciado, respuesta):
    m = re.search(
        r'¿?\s*con qu[eé]\s+(vocal|letra|s[ií]laba)\s+(empieza|termina)\s+'
        r'(?:la palabra\s+)?(?:[^\w«"“]*)[«"“]?([a-záéíóúüñA-ZÁÉÍÓÚÜÑ]{2,})[»"”]?',
        enunciado,
        re.IGNORECASE,
    )
    if not m:
        return []

    _, posicion, palabra = m.groups()
    palabra_norm = _sin_acentos(palabra)
    resp_norm = _sin_acentos(respuesta)
    if not resp_norm or len(resp_norm) > len(palabra_norm):
        return []

    if posicion.lower() == 'empieza' and not palabra_norm.startswith(resp_norm):
        return [
            f'{etiqueta}: la palabra "{palabra}" no empieza con "{respuesta}".'
        ]
    if posicion.lower() == 'termina' and not palabra_norm.endswith(resp_norm):
        return [
            f'{etiqueta}: la palabra "{palabra}" no termina con "{respuesta}".'
        ]
    return []


def _validar_matematicas(etiqueta, enunciado, respuesta):
    if not respuesta.strip().isdigit():
        return []
    esperado = int(respuesta.strip())
    numeros = [int(n) for n in re.findall(r'\b\d+\b', enunciado)]

    # Suma directa de 2 números: "¿Cuánto es 2 🦕 + 3 🦕?" o "¿Cuánto es 4 + 1?"
    if '+' in enunciado and '-' not in enunciado and len(numeros) == 2:
        real = numeros[0] + numeros[1]
        if real != esperado:
            return [
                f'{etiqueta}: {numeros[0]} + {numeros[1]} es {real}, '
                f'no {esperado}.'
            ]

    # Resta directa de 2 números con símbolo "-" o palabra "menos"
    if ('-' in enunciado or ' menos ' in enunciado.lower()) and '+' not in enunciado and len(numeros) == 2:
        real = numeros[0] - numeros[1]
        if real != esperado:
            return [
                f'{etiqueta}: {numeros[0]} - {numeros[1]} es {real}, '
                f'no {esperado}.'
            ]

    # Comparación directa de mayor o menor entre 2 números
    m_comp = re.search(
        r'qu[eé]\s+n[uú]mero\s+es\s+(mayor|menor)\s*:?\s*(\d+)\s+[oO]\s+(\d+)',
        enunciado,
        re.IGNORECASE,
    )
    if m_comp:
        modo, a, b = m_comp.group(1).lower(), int(m_comp.group(2)), int(m_comp.group(3))
        real = max(a, b) if modo == 'mayor' else min(a, b)
        if real != esperado:
            return [
                f'{etiqueta}: el número {modo} entre {a} y {b} es {real}, no {esperado}.'
            ]

    return []


def _validar_tema_ingles(etiqueta, enunciado, respuesta, explicacion, nivel_norm, tema_norm):
    errores = []
    # Evitar fuga de animales (dog/cat/bird) cuando el nivel no es Animales ni Repaso
    if nivel_norm and nivel_norm not in ('animales', 'repaso de vocabulario', 'frases sencillas'):
        if not any(pal in tema_norm for pal in ('animal', 'mascota', 'perro', 'gato', 'granja')):
            if respuesta.strip().lower() in {'dog', 'cat', 'bird', 'cow', 'pig', 'perro', 'gato'}:
                errores.append(
                    f'{etiqueta}: "{respuesta}" es un animal y no pertenece al '
                    f'nivel actual; usa solo vocabulario del nivel seleccionado.'
                )
    return errores
