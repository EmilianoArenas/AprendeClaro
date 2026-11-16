"""
Proveedor de IA para generar contenido (preguntas, pistas y explicaciones).

Configuración en el archivo .env:
    IA_PROVEEDOR=gemini   (por defecto) usa la API de Gemini.
    IA_PROVEEDOR=local    usa un modelo propio con Ollama (ver ia_local.py y
                          docs/modelo_local.md). Si el modelo local no responde,
                          se usa Gemini como respaldo automáticamente.
    IA_RESPALDO=ninguno   desactiva ese respaldo (o IA_RESPALDO=gemini para
                          forzarlo).
"""

import logging
import os

logger = logging.getLogger(__name__)

PROVEEDORES = ('gemini', 'local')
PROVEEDOR_POR_DEFECTO = 'gemini'


class ErrorIA(Exception):
    pass


def proveedor():
    elegido = os.environ.get('IA_PROVEEDOR', '').strip().lower()

    if not elegido:
        return PROVEEDOR_POR_DEFECTO

    if elegido not in PROVEEDORES:
        raise ErrorIA(
            f'IA_PROVEEDOR="{elegido}" no es válido. '
            f'Usa uno de: {", ".join(PROVEEDORES)}.'
        )
    return elegido


def respaldo():
    """Proveedor que se usa si el principal falla (o None)."""
    elegido = os.environ.get('IA_RESPALDO', '').strip().lower()
    principal = proveedor()

    if elegido == 'ninguno':
        return None

    if elegido:
        if elegido not in PROVEEDORES:
            raise ErrorIA(
                f'IA_RESPALDO="{elegido}" no es válido. '
                f'Usa uno de: {", ".join(PROVEEDORES)} o "ninguno".'
            )
        return None if elegido == principal else elegido

    # Por defecto: si se usa el modelo local, Gemini lo respalda.
    if principal == 'local':
        from aprendizaje.services import ia_gemini
        return 'gemini' if ia_gemini.hay_clave() else None

    return None


def _modulo(nombre):
    if nombre == 'local':
        from aprendizaje.services import ia_local
        return ia_local

    from aprendizaje.services import ia_gemini
    return ia_gemini


def descripcion():
    principal = proveedor()
    texto = f'{principal} ({_modulo(principal).modelo()})'

    otro = respaldo()
    if otro:
        texto += f', respaldo: {otro} ({_modulo(otro).modelo()})'
    return texto


def solicitar_json(system, mensajes, esquema, esfuerzo='high'):
    principal = proveedor()

    try:
        return _modulo(principal).solicitar_json(system, mensajes, esquema, esfuerzo)
    except ErrorIA as error:
        otro = respaldo()
        if not otro:
            raise

        logger.warning('Falló la IA %s (%s); se usa %s.', principal, error, otro)
        try:
            return _modulo(otro).solicitar_json(system, mensajes, esquema, esfuerzo)
        except ErrorIA as error_respaldo:
            raise ErrorIA(
                f'{error} Además, el respaldo ({otro}) también falló: {error_respaldo}'
            ) from error_respaldo
