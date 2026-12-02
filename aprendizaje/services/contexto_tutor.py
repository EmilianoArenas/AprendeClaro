"""
Carga el contexto curricular (`aprendizaje/data/contexto_tutor.json`) para
enriquecer automáticamente las peticiones breves del tutor y ofrecer temas
rápidos por nivel en el formulario.
"""

import json
import unicodedata
from functools import lru_cache
from pathlib import Path

RUTA_CONTEXTO = Path(__file__).resolve().parent.parent / 'data' / 'contexto_tutor.json'

SLUG_POR_NOMBRE = {
    'Inglés': 'ingles',
    'Español': 'espanol',
    'Matemáticas': 'matematicas',
}

CLAVE_DIFICULTAD = {
    'basico': 'basico',
    'básico': 'basico',
    'intermedio': 'intermedio',
    'avanzado': 'avanzado',
}


def _normalizar(texto):
    texto = unicodedata.normalize('NFKD', (texto or '').strip().lower())
    return ''.join(c for c in texto if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def cargar_contexto():
    with RUTA_CONTEXTO.open('r', encoding='utf-8') as archivo:
        return json.load(archivo)


def ficha_nivel(materia_slug, titulo_nivel, numero=None):
    niveles = (
        cargar_contexto()
        .get('materias', {})
        .get(materia_slug, {})
        .get('niveles', {})
    )
    if not niveles:
        return None

    if titulo_nivel in niveles:
        return niveles[titulo_nivel]

    objetivo_norm = _normalizar(titulo_nivel)
    for titulo, ficha in niveles.items():
        if _normalizar(titulo) == objetivo_norm:
            return ficha

    # Coincidencia parcial (por ejemplo "Sumas sencillas" -> "Sumas").
    for titulo, ficha in niveles.items():
        titulo_norm = _normalizar(titulo)
        if titulo_norm and (titulo_norm in objetivo_norm or objetivo_norm in titulo_norm):
            return ficha

    if numero is not None:
        for ficha in niveles.values():
            if ficha.get('numero') == numero:
                return ficha

    return None


def _clave_dificultad(dificultad):
    return CLAVE_DIFICULTAD.get(_normalizar(dificultad), 'basico')


def construir_bloque_curricular(materia_slug, titulo_nivel, dificultad, tema='', descripcion=''):
    """
    Devuelve un bloque pedagógico compacto con el perfil de la alumna y la
    guía específica del nivel para que el tutor no necesite detallar reglas.
    """
    datos = cargar_contexto()
    perfil = datos.get('perfil_alumna', {})
    ficha = ficha_nivel(materia_slug, titulo_nivel)

    lineas = [
        'Contexto curricular automático (úsalo para completar todo lo que el tutor no detalle):',
    ]

    for guia in perfil.get('lineamientos_pedagogicos', [])[:2]:
        lineas.append(f'- {guia}')

    if ficha:
        clave_dif = _clave_dificultad(dificultad)
        alcances = ficha.get('alcance_por_dificultad', {})
        alcance = alcances.get(clave_dif) or next(iter(alcances.values()), '')
        vocab = ', '.join(ficha.get('vocabulario_clave', [])[:10])

        lineas.append(f'- Objetivo del nivel "{titulo_nivel}": {ficha.get("objetivo", "")}')
        if alcance:
            lineas.append(f'- Alcance para dificultad {dificultad.lower()}: {alcance}')
        if ficha.get('guia_formato'):
            lineas.append(f'- Formato didáctico sugerido: {ficha["guia_formato"]}')
        if vocab:
            lineas.append(f'- Elementos/vocabulario de referencia: {vocab}.')

    # Si el tutor menciona en su frase otro subtema de la misma materia
    # (ej. "repasar vocales" o "sumas"), suma su objetivo como referencia.
    texto_tutor = _normalizar(f'{tema} {descripcion}')
    niveles_materia = datos.get('materias', {}).get(materia_slug, {}).get('niveles', {})
    for otro_titulo, otra_ficha in niveles_materia.items():
        if otro_ficha_es_misma(ficha, otra_ficha):
            continue
        palabras_titulo = [p for p in _normalizar(otro_titulo).split() if len(p) >= 4]
        if palabras_titulo and any(p in texto_tutor for p in palabras_titulo):
            lineas.append(
                f'- Nota adicional por lo que escribió el tutor ({otro_titulo}): '
                f'{otra_ficha.get("objetivo", "")}'
            )
            break

    return '\n'.join(lineas)


def otro_ficha_es_misma(ficha_a, ficha_b):
    if not ficha_a or not ficha_b:
        return False
    return ficha_a.get('numero') == ficha_b.get('numero')


def ejemplo_para_nivel(materia_slug, titulo_nivel, ejemplo_por_defecto):
    """
    Formatea los ejemplos propios del nivel en JSON para orientar mejor al
    modelo (especialmente al modelo local).
    """
    ficha = ficha_nivel(materia_slug, titulo_nivel)
    ejemplos = (ficha or {}).get('ejemplos') or []
    if not ejemplos:
        return ejemplo_por_defecto

    cuerpo = json.dumps({'preguntas': ejemplos}, ensure_ascii=False, indent=2)
    return (
        f'Ejemplo del formato y del tono esperado para "{titulo_nivel}":\n'
        f'{cuerpo}'
    )


def temas_rapidos_por_nivel(niveles):
    """
    Construye un diccionario ``{str(nivel.id): [tema1, tema2, ...]}`` para
    mostrar los chips de temas rápidos en ``tutor.html``.
    """
    resultado = {}
    for nivel in niveles:
        slug = SLUG_POR_NOMBRE.get(nivel.materia.nombre)
        if not slug:
            continue
        ficha = ficha_nivel(slug, nivel.titulo, numero=nivel.numero)
        if ficha and ficha.get('temas_rapidos'):
            resultado[str(nivel.id)] = list(ficha['temas_rapidos'])
    return resultado
