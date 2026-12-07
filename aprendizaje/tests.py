import base64
import json
import os
import tempfile

from pathlib import Path
from unittest import mock

import httpx2

from datetime import timedelta

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from google.genai import errors as gemini_errors
from google.genai import types as gemini_types

from aprendizaje.models import (
    Actividad, Materia, Nivel, OpcionRespuesta, Pregunta, Puntos, RegistroPuntos
)
from aprendizaje.services import actividades
from aprendizaje.services import generador_preguntas as generador
from aprendizaje.services import ia, ia_gemini, ia_local
from aprendizaje.services import pollito
from aprendizaje.services import textos_pollito
from aprendizaje.services import voz
from aprendizaje.services.ejercicios import respuesta_escrita_correcta
from aprendizaje.services.partidas import estrellas_por_puntos


class PartidaConPollitoTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Matemáticas')
        self.nivel = Nivel.objects.create(
            materia=self.materia,
            numero=1,
            dificultad=Nivel.Dificultad.BASICO,
            titulo='Conteo de objetos'
        )

        for i in range(1, 7):
            pregunta = Pregunta.objects.create(
                codigo=f'MAT-N01-P{i:03d}',
                nivel=self.nivel,
                enunciado=f'¿Cuántas manzanas hay? {"🍎" * i}',
                tipo='multiple',
                respuesta_esperada=str(i),
                pista='¡Casi! Cuenta con tu dedo.',
                explicacion=f'¡Muy bien! Hay {i} manzanas.',
            )
            for valor in (i, i + 1, i + 2):
                OpcionRespuesta.objects.create(
                    pregunta=pregunta,
                    texto=str(valor),
                    es_correcta=(valor == i)
                )

        self.client.get(reverse('iniciar_nivel', args=[self.nivel.id]))


    def partida(self):
        return self.client.session[f'partida_{self.nivel.id}']

    def pregunta_actual(self):
        partida = self.partida()
        return Pregunta.objects.get(id=partida['preguntas'][partida['indice']])

    def opcion(self, correcta):
        return self.pregunta_actual().opciones.filter(es_correcta=correcta).first()

    def responder(self, correcta=True):
        return self.client.post(
            reverse('contestar_pregunta', args=[self.nivel.id]),
            {'indice': self.partida()['indice'], 'opcion_id': self.opcion(correcta).id}
        )

    def continuar(self):
        return self.client.post(
            reverse('continuar_pregunta', args=[self.nivel.id]),
            {'indice': self.partida()['indice']}
        )

    def pantalla(self):
        return self.client.get(reverse('mostrar_pregunta', args=[self.nivel.id]))


    def test_acierto_a_la_primera_da_10_puntos_y_pide_continuar(self):
        self.responder(correcta=True)

        partida = self.partida()
        self.assertEqual(partida['puntos'], 10)
        self.assertEqual(partida['retro']['estado'], pollito.CORRECTA)
        self.assertEqual(partida['indice'], 0)

        respuesta = self.pantalla()
        self.assertContains(respuesta, 'pollito--feliz')
        self.assertContains(respuesta, 'Continuar')

        self.continuar()
        self.assertEqual(self.partida()['indice'], 1)
        self.assertIsNone(self.partida()['retro'])

    def test_primer_error_muestra_pista_y_apaga_la_opcion_elegida(self):
        elegida = self.opcion(correcta=False)
        self.responder(correcta=False)

        retro = self.partida()['retro']
        self.assertEqual(retro['estado'], pollito.PISTA)
        self.assertEqual(retro['descartada'], elegida.id)

        respuesta = self.pantalla()
        self.assertContains(respuesta, '¡Casi! Cuenta con tu dedo.')
        self.assertContains(respuesta, 'pollito--pensativo')
        self.assertContains(respuesta, 'opcion--descartada', count=1)

    def test_acierto_despues_de_la_pista_da_5_puntos(self):
        self.responder(correcta=False)
        self.responder(correcta=True)

        self.assertEqual(self.partida()['puntos'], 5)
        self.assertEqual(self.partida()['retro']['estado'], pollito.CORRECTA)

    def test_segundo_error_explica_sin_felicitar_y_resalta_la_correcta(self):
        self.responder(correcta=False)
        self.responder(correcta=False)

        retro = self.partida()['retro']
        self.assertEqual(retro['estado'], pollito.EXPLICACION)
        self.assertNotIn('Muy bien', retro['mensaje'])
        self.assertIn('manzanas', retro['mensaje'])

        respuesta = self.pantalla()
        self.assertContains(respuesta, 'pollito--ensena')
        self.assertContains(respuesta, 'opcion--resaltada', count=1)
        self.assertContains(respuesta, 'opcion--apagada', count=2)

    def test_pregunta_escrita_muestra_teclado_y_resalta_tecla_al_explicar(self):
        actual = self.pregunta_actual()
        actual.tipo = 'texto'
        actual.respuesta_esperada = '5'
        actual.save()

        respuesta_inicial = self.pantalla()
        self.assertContains(respuesta_inicial, 'teclado-numerico')
        self.assertNotContains(respuesta_inicial, 'data-guia=')

        for _ in range(2):
            self.client.post(
                reverse('contestar_pregunta', args=[self.nivel.id]),
                {'indice': self.partida()['indice'], 'respuesta': '9'}
            )

        respuesta_explicacion = self.pantalla()
        self.assertContains(respuesta_explicacion, 'data-guia="5"')
        self.assertContains(respuesta_explicacion, 'tecla--resaltada', count=1)

    def test_no_se_puede_continuar_sin_acertar(self):
        self.responder(correcta=False)
        self.continuar()

        self.assertEqual(self.partida()['indice'], 0)

    def test_pregunta_explicada_se_repasa_al_final_sin_puntos(self):
        explicada = self.pregunta_actual().id
        self.responder(correcta=False)
        self.responder(correcta=False)
        self.responder(correcta=True)
        self.assertEqual(self.partida()['puntos'], 0)
        self.continuar()

        for _ in range(5):
            self.responder(correcta=True)
            self.continuar()

        partida = self.partida()
        self.assertFalse(partida['finalizada'])
        self.assertEqual(partida['preguntas'], [explicada])
        self.assertEqual(partida['puntos'], 50)

        self.responder(correcta=True)
        respuesta = self.continuar()

        self.assertRedirects(
            respuesta,
            reverse('resultado_partida', args=[self.nivel.id])
        )
        self.assertEqual(Puntos.objects.get(nivel=self.nivel).puntos, 60)

    def test_el_orden_de_las_opciones_no_cambia_entre_intentos(self):
        antes = self.pantalla().context['pregunta']['opciones']
        self.responder(correcta=False)
        despues = self.pantalla().context['pregunta']['opciones']

        self.assertEqual(
            [o['id'] for o in antes],
            [o['id'] for o in despues]
        )

    def test_pista_general_si_la_pregunta_no_tiene_pista(self):
        Pregunta.objects.update(pista='')
        self.responder(correcta=False)

        self.assertEqual(
            self.partida()['retro']['mensaje'],
            pollito.PISTA_GENERAL['multiple']
        )


class RespuestaEscritaTests(SimpleTestCase):
    def test_compara_sin_ser_demasiado_estricta(self):
        self.assertTrue(respuesta_escrita_correcta(' 05 ', '5'))
        self.assertTrue(respuesta_escrita_correcta('Dog', 'dog'))
        self.assertFalse(respuesta_escrita_correcta('6', '5'))


def _pregunta_generada(i, **cambios):
    pregunta = {
        'enunciado': f'¿Cuánto es {i} + 1? 🍎',
        'tipo': 'multiple',
        'respuesta_esperada': str(i + 1),
        'pista': '¡Casi! Cuenta con tus dedos.',
        'explicacion': f'{i} y uno más son {i + 1}.',
        'opciones': [
            {'texto': str(i), 'es_correcta': False},
            {'texto': str(i + 1), 'es_correcta': True},
            {'texto': str(i + 2), 'es_correcta': False},
        ],
    }
    pregunta.update(cambios)
    return pregunta


CONTEXTO = generador.ContextoNivel(
    materia_slug='matematicas',
    materia_nombre='Matemáticas',
    numero=5,
    titulo='Sumas sencillas',
    dificultad='Intermedio',
    titulos_niveles=[f'Nivel {n}' for n in range(1, 13)],
)


class GeneradorPreguntasTests(SimpleTestCase):
    def test_borrador_valido_no_tiene_errores(self):
        preguntas = [_pregunta_generada(i) for i in range(1, 16)]
        self.assertEqual(generador.validar(preguntas, 'matematicas'), [])

    def test_detecta_pista_que_revela_la_respuesta(self):
        preguntas = [_pregunta_generada(i) for i in range(1, 16)]
        preguntas[0]['pista'] = 'La respuesta es 2.'

        errores = generador.validar(preguntas, 'matematicas')
        self.assertTrue(any('pista dice la respuesta' in e for e in errores))

    def test_detecta_palabras_negativas_sin_confundir_animal(self):
        preguntas = [_pregunta_generada(i) for i in range(1, 16)]
        preguntas[0]['explicacion'] = 'Está mal, son 2.'
        preguntas[1]['explicacion'] = 'El perro es un animal. Son 3.'

        errores = generador.validar(preguntas, 'matematicas')
        self.assertEqual(len([e for e in errores if 'negativa' in e]), 1)

    def test_emojis_distinguen_preguntas_y_opciones(self):
        base = _pregunta_generada(1)
        preguntas = [
            dict(base, enunciado='¿Cuántas manzanas hay en total? 🍎 + 🍎'),
            dict(base, enunciado='¿Cuántas manzanas hay en total? 🍎🍎 + 🍎'),
            dict(base, enunciado='¿Cuántas manzanas hay en total? 🍎🍎 + 🍎', opciones=[
                {'texto': '🍎🍎', 'es_correcta': True},
                {'texto': '🍎🍎🍎', 'es_correcta': False},
                {'texto': '🍎', 'es_correcta': False},
            ], respuesta_esperada='🍎🍎'),
        ]

        errores = generador.validar(preguntas, 'matematicas', total=3, max_texto=1)

        self.assertEqual(errores, ['Pregunta 3: repite la pregunta 2.'])

    def test_pide_correcciones_y_agrega_codigos(self):
        malo = [_pregunta_generada(i) for i in range(1, 15)]
        bueno = [_pregunta_generada(i) for i in range(1, 16)]
        respuestas = iter([malo, bueno])
        conversaciones = []

        def solicitar_falso(system, mensajes, esquema):
            conversaciones.append([m['role'] for m in mensajes])
            return {'preguntas': next(respuestas)}, []

        resultado = generador.generar_nivel(CONTEXTO, solicitar=solicitar_falso)

        self.assertEqual(conversaciones, [['user'], ['user', 'assistant', 'user']])
        self.assertEqual(len(resultado), 15)
        self.assertEqual(resultado[0]['codigo'], 'MAT-N05-P001')
        self.assertEqual(resultado[0]['pista'], '¡Casi! Cuenta con tus dedos.')


class ComandoGenerarPreguntasTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Matemáticas')
        for numero in range(1, 13):
            Nivel.objects.create(
                materia=self.materia,
                numero=numero,
                dificultad=Nivel.Dificultad.BASICO,
                titulo=f'Nivel {numero}'
            )

    def test_guarda_borrador_y_se_puede_cargar(self):
        with tempfile.TemporaryDirectory() as carpeta:
            base = Path(carpeta)
            (base / 'aprendizaje' / 'data' / 'matematicas').mkdir(parents=True)
            preguntas = generador.convertir_a_formato_archivo(
                [_pregunta_generada(i) for i in range(1, 16)],
                CONTEXTO
            )

            with override_settings(BASE_DIR=base), mock.patch(
                'aprendizaje.management.commands.generar_preguntas.generar_nivel',
                return_value=preguntas
            ):
                call_command('generar_preguntas', materia='matematicas', nivel=5,
                             stdout=mock.MagicMock())

            borrador = base / 'aprendizaje' / 'data' / 'borradores' / 'matematicas' / 'nivel_05.json'
            datos = json.loads(borrador.read_text(encoding='utf-8'))
            self.assertEqual(len(datos['preguntas']), 15)

            oficial = base / 'aprendizaje' / 'data' / 'matematicas' / 'nivel_05.json'
            oficial.write_text(borrador.read_text(encoding='utf-8'), encoding='utf-8')

            with override_settings(BASE_DIR=base, MEDIA_ROOT=base / 'media'):
                call_command('cargar_preguntas', materia='matematicas', nivel=5,
                             stdout=mock.MagicMock())

        pregunta = Pregunta.objects.get(codigo='MAT-N05-P001')
        self.assertEqual(pregunta.pista, '¡Casi! Cuenta con tus dedos.')
        self.assertEqual(pregunta.opciones.count(), 3)


def _pregunta_existente(i, imagen=''):
    return {
        'codigo': f'MAT-N01-P{i:03d}',
        'enunciado': '¿Cuántas manzanas hay?',
        'tipo': 'multiple',
        'imagen': imagen,
        'respuesta_esperada': str(i),
        'explicacion': f'¡Muy bien! Hay {i} manzanas.',
        'opciones': [
            {'texto': str(i), 'es_correcta': True},
            {'texto': str(i + 1), 'es_correcta': False},
            {'texto': str(i + 2), 'es_correcta': False},
        ],
    }


class TextosPollitoTests(SimpleTestCase):
    def test_envia_la_imagen_de_la_pregunta_a_la_ia(self):
        with tempfile.TemporaryDirectory() as carpeta:
            (Path(carpeta) / 'manzanas.png').write_bytes(b'\x89PNG\r\n\x1a\nfalso')
            preguntas = [_pregunta_existente(1, imagen='manzanas.png')]

            bloques = textos_pollito.construir_contenido(
                preguntas, 'Matemáticas', 'Conteo de objetos', media_root=carpeta
            )

        tipos = [b['type'] for b in bloques]
        self.assertIn('image', tipos)
        self.assertEqual(bloques[tipos.index('image')]['source']['media_type'], 'image/png')

    def test_solo_cambia_pista_y_explicacion(self):
        preguntas = [_pregunta_existente(i) for i in range(1, 4)]
        malos = [
            {'codigo': 'MAT-N01-P001', 'pista': 'Cuenta despacio.',
             'explicacion': '¡Muy bien! Hay 1 manzana.'},
            {'codigo': 'MAT-N01-P002', 'pista': 'La respuesta es 2.',
             'explicacion': 'Contamos: 1, 2. Hay 2 manzanas.'},
        ]
        buenos = [
            {'codigo': f'MAT-N01-P{i:03d}', 'pista': 'Toca cada manzana con tu dedo.',
             'explicacion': f'Contamos juntos y hay {i} manzanas.'}
            for i in range(1, 4)
        ]
        respuestas = iter([malos, buenos])
        problemas = []

        resultado = textos_pollito.generar_textos(
            preguntas, 'Matemáticas', 'Conteo de objetos',
            al_reintentar=lambda intento, errores: problemas.extend(errores),
            solicitar=lambda *a: ({'textos': next(respuestas)}, []),
        )

        self.assertTrue(any('empieza felicitando' in e for e in problemas))
        self.assertTrue(any('dice la respuesta' in e for e in problemas))
        self.assertTrue(any('MAT-N01-P003: falta' in e for e in problemas))

        self.assertEqual(resultado[0]['pista'], 'Toca cada manzana con tu dedo.')
        self.assertEqual(resultado[0]['opciones'], preguntas[0]['opciones'])
        self.assertEqual(resultado[0]['enunciado'], preguntas[0]['enunciado'])
        self.assertNotIn('pista', preguntas[0])


class VozTests(SimpleTestCase):

    def test_normalizar_quita_emojis_y_guiones(self):
        self.assertEqual(
            voz.normalizar_texto('¿Qué sílaba falta en za__to? 👟'),
            '¿Qué sílaba falta en za … to?'
        )
        self.assertEqual(
            voz.normalizar_texto('¿Cuántas estrellas hay? ⭐⭐⭐'),
            '¿Cuántas estrellas hay?'
        )

    def test_normalizar_adapta_pronunciacion_en_ingles(self):
        self.assertEqual(
            voz.normalizar_texto('¿Qué número es «four»?'),
            '¿Qué número es for?'
        )
        self.assertEqual(
            voz.normalizar_texto("Thank you, my name is Ana"),
            'zénkiu, mái néim is ana'
        )

    def test_normalizar_no_cambia_texto_en_espanol(self):
        texto = 'Escucha y escribe el número: tres.'
        self.assertEqual(voz.normalizar_texto(texto), texto)

    def test_usa_cache_sin_llamar_al_proveedor(self):
        with tempfile.TemporaryDirectory() as carpeta,                 override_settings(MEDIA_ROOT=carpeta),                 mock.patch.object(voz, '_sintetizar_edge', return_value=b'ID3-uno') as edge,                 mock.patch.object(voz, 'proveedor_activo', return_value='edge'):
            primero, _ = voz.sintetizar_audio('Hola 🐣')
            segundo, leido = voz.sintetizar_audio('Hola')

        self.assertEqual(primero, b'ID3-uno')
        self.assertEqual(segundo, b'ID3-uno')
        self.assertEqual(leido, 'Hola')
        edge.assert_called_once_with('Hola')

    def test_respaldo_de_gemini_se_reutiliza_desde_cache(self):
        with tempfile.TemporaryDirectory() as carpeta,                 override_settings(MEDIA_ROOT=carpeta),                 mock.patch.object(voz, '_sintetizar_gemini', return_value=None) as gemini,                 mock.patch.object(voz, '_sintetizar_edge', return_value=b'ID3-edge') as edge,                 mock.patch.object(voz, 'proveedor_activo', return_value='gemini'):
            voz.sintetizar_audio('Hola')
            datos, _ = voz.sintetizar_audio('Hola')

        self.assertEqual(datos, b'ID3-edge')
        self.assertEqual(edge.call_count, 1)
        self.assertEqual(gemini.call_count, 2)

    def test_preparar_texto_edge_conserva_ingles_directo(self):
        self.assertEqual(
            voz.preparar_texto_edge('Thank you'),
            'Thank you',
        )
        self.assertEqual(
            voz.preparar_texto_edge('Gracias se dice thank you (se pronuncia «zénkiu»).'),
            'Gracias se dice thank you.',
        )
        self.assertEqual(
            voz.preparar_texto_edge('¿Qué número es «three»?'),
            '¿Qué número es three?',
        )


class EstrellasTests(SimpleTestCase):
    def test_siempre_hay_al_menos_una_estrella(self):
        self.assertEqual(estrellas_por_puntos(60), 3)
        self.assertEqual(estrellas_por_puntos(55), 3)
        self.assertEqual(estrellas_por_puntos(40), 2)
        self.assertEqual(estrellas_por_puntos(0), 1)


class PantallasTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Matemáticas')
        self.niveles = [
            Nivel.objects.create(
                materia=self.materia,
                numero=numero,
                dificultad=Nivel.Dificultad.BASICO,
                titulo=f'Nivel {numero}'
            )
            for numero in (1, 2, 3)
        ]

        for nivel in self.niveles[:2]:
            for i in range(6):
                pregunta = Pregunta.objects.create(
                    codigo=f'N{nivel.numero}-{i}', nivel=nivel,
                    enunciado='¿?', tipo='multiple', respuesta_esperada='1'
                )
                OpcionRespuesta.objects.create(pregunta=pregunta, texto='1', es_correcta=True)

        Puntos.objects.create(
            materia=self.materia, nivel=self.niveles[0], puntos=40, completado=True
        )

    def test_materias_muestra_saludo_del_pollito(self):
        respuesta = self.client.get(reverse('listar_materias'))

        self.assertContains(respuesta, pollito.SALUDO)
        self.assertContains(respuesta, 'materia--matematicas')
        self.assertContains(respuesta, 'id="boton-sonido"')
        self.assertContains(respuesta, '1 de 3 niveles')
        self.assertContains(respuesta, '⭐ 2')

    def test_camino_marca_completado_siguiente_y_proximamente(self):
        nivel_4 = Nivel.objects.create(
            materia=self.materia,
            numero=4,
            dificultad=Nivel.Dificultad.BASICO,
            titulo='Nivel 4'
        )
        for i in range(6):
            pregunta = Pregunta.objects.create(
                codigo=f'N4-{i}', nivel=nivel_4,
                enunciado='¿?', tipo='multiple', respuesta_esperada='1'
            )
            OpcionRespuesta.objects.create(pregunta=pregunta, texto='1', es_correcta=True)

        respuesta = self.client.get(reverse('listar_niveles', args=[self.materia.id]))
        camino = respuesta.context['camino']

        self.assertEqual(
            [paso['estado'] for paso in camino],
            ['completado', 'disponible', 'proximamente', 'bloqueado']
        )
        self.assertEqual(camino[0]['estrellas'], 2)
        self.assertTrue(camino[1]['siguiente'])
        self.assertContains(respuesta, '★★☆')
        self.assertContains(respuesta, 'pollito--saluda')
        self.assertNotContains(respuesta, reverse('iniciar_nivel', args=[self.niveles[2].id]))
        self.assertNotContains(respuesta, reverse('iniciar_nivel', args=[nivel_4.id]))

    def test_espanol_nivel_10_sin_preguntas_se_oculta_y_no_bloquea_el_11(self):
        espanol = Materia.objects.create(nombre='Español')
        niveles = {}
        for numero, titulo in (
            (9, 'Ordenar historias'),
            (10, 'Cuentos cortos'),
            (11, 'Pronunciación'),
        ):
            niveles[numero] = Nivel.objects.create(
                materia=espanol,
                numero=numero,
                dificultad=Nivel.Dificultad.AVANZADO,
                titulo=titulo,
            )

        for numero in (9, 11):
            for i in range(6):
                pregunta = Pregunta.objects.create(
                    codigo=f'ESP-N{numero:02d}-P{i:03d}',
                    nivel=niveles[numero],
                    enunciado='¿?',
                    tipo='multiple',
                    respuesta_esperada='1',
                )
                OpcionRespuesta.objects.create(
                    pregunta=pregunta, texto='1', es_correcta=True
                )

        Puntos.objects.create(
            materia=espanol, nivel=niveles[9], puntos=50, completado=True
        )

        respuesta_materias = self.client.get(reverse('listar_materias'))
        self.assertContains(respuesta_materias, '1 de 2 niveles')

        respuesta_niveles = self.client.get(reverse('listar_niveles', args=[espanol.id]))
        camino = respuesta_niveles.context['camino']
        self.assertEqual([paso['nivel'].numero for paso in camino], [9, 11])
        self.assertEqual([paso['estado'] for paso in camino], ['completado', 'disponible'])
        self.assertNotContains(respuesta_niveles, 'Cuentos cortos')

        iniciar_11 = self.client.get(reverse('iniciar_nivel', args=[niveles[11].id]))
        self.assertRedirects(iniciar_11, reverse('mostrar_pregunta', args=[niveles[11].id]))

        res_9 = self.client.get(reverse('resultado_partida', args=[niveles[9].id]))
        self.assertEqual(res_9.context['siguiente_nivel'], niveles[11])
        self.assertTrue(res_9.context['hay_mas_niveles'])

        # Si el nivel 10 llega a tener preguntas suficientes, vuelve a mostrarse.
        for i in range(6):
            pregunta = Pregunta.objects.create(
                codigo=f'ESP-N10-P{i:03d}',
                nivel=niveles[10],
                enunciado='¿?',
                tipo='multiple',
                respuesta_esperada='1',
            )
            OpcionRespuesta.objects.create(
                pregunta=pregunta, texto='1', es_correcta=True
            )

        camino_con_10 = self.client.get(
            reverse('listar_niveles', args=[espanol.id])
        ).context['camino']
        self.assertEqual([paso['nivel'].numero for paso in camino_con_10], [9, 10, 11])

    def test_pregunta_muestra_pollito_desde_el_inicio(self):
        nivel = self.niveles[0]
        self.client.get(reverse('iniciar_nivel', args=[nivel.id]))
        respuesta = self.client.get(reverse('mostrar_pregunta', args=[nivel.id]))

        self.assertContains(respuesta, 'pollito--saluda')
        self.assertContains(respuesta, pollito.SALUDO_PREGUNTA)
        self.assertContains(respuesta, 'boton-leer--opcion')
        self.assertContains(respuesta, 'data-idioma="es-MX"')

    def test_endpoint_voz_pollito_devuelve_audio_mp3(self):
        with mock.patch(
            'aprendizaje.views.voz.sintetizar_audio',
            return_value=(b'ID3-audio-mp3', 'Hola'),
        ):
            respuesta = self.client.get(reverse('voz_pollito'), {'texto': 'Hola'})

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'audio/mpeg')
        self.assertTrue(respuesta.content.startswith(b'ID3'))
        self.assertIn('max-age', respuesta['Cache-Control'])

    def test_endpoint_voz_sin_audio_devuelve_texto_para_el_navegador(self):
        with mock.patch(
            'aprendizaje.views.voz.sintetizar_audio',
            return_value=(None, 'zénkiu'),
        ):
            respuesta = self.client.get(reverse('voz_pollito'), {'texto': 'thank you'})

        self.assertEqual(respuesta.status_code, 204)
        self.assertEqual(respuesta['X-Texto-Leido'], 'z%C3%A9nkiu')

    def test_resultado_no_ofrece_un_nivel_sin_preguntas(self):
        nivel = self.niveles[1]
        self.client.get(reverse('iniciar_nivel', args=[nivel.id]))

        for _ in range(6):
            partida = self.client.session[f'partida_{nivel.id}']
            opcion = OpcionRespuesta.objects.get(
                pregunta_id=partida['preguntas'][partida['indice']]
            )
            self.client.post(reverse('contestar_pregunta', args=[nivel.id]),
                             {'indice': partida['indice'], 'opcion_id': opcion.id})
            self.client.post(reverse('continuar_pregunta', args=[nivel.id]),
                             {'indice': partida['indice']})

        respuesta = self.client.get(reverse('resultado_partida', args=[nivel.id]))

        self.assertEqual(respuesta.context['total_estrellas'], 3)
        self.assertContains(respuesta, pollito.mensaje_resultado(3))
        self.assertContains(respuesta, '¡Pronto habrá más niveles!')
        self.assertIsNone(respuesta.context['siguiente_nivel'])

    def test_pagina_de_error_usa_al_pollito(self):
        Pregunta.objects.filter(nivel=self.niveles[0]).update(activa=False)
        respuesta = self.client.get(reverse('iniciar_nivel', args=[self.niveles[0].id]))

        self.assertContains(respuesta, 'pollito--pensativo')
        self.assertContains(respuesta, 'no tiene suficientes preguntas', status_code=200)


class EleccionDeProveedorTests(SimpleTestCase):
    def proveedor_con(self, **variables):
        with mock.patch.dict(os.environ, variables, clear=True):
            return ia.proveedor()

    def test_gemini_es_el_proveedor_por_defecto(self):
        self.assertEqual(self.proveedor_con(), 'gemini')
        self.assertEqual(self.proveedor_con(GEMINI_API_KEY='g'), 'gemini')

    def test_ia_proveedor_elige_el_modelo_local(self):
        self.assertEqual(self.proveedor_con(IA_PROVEEDOR='Local'), 'local')

    def test_proveedor_invalido_da_mensaje_claro(self):
        for valor in ('chatgpt', 'claude'):
            with self.subTest(valor=valor), mock.patch.dict(os.environ, {'IA_PROVEEDOR': valor}, clear=True):
                with self.assertRaisesMessage(ia.ErrorIA, 'no es válido'):
                    ia.proveedor()

    def test_descripcion_muestra_el_modelo_y_el_respaldo(self):
        with mock.patch.dict(os.environ, {'GEMINI_MODELO': 'otro-modelo'}, clear=True):
            self.assertEqual(ia.descripcion(), 'gemini (otro-modelo)')

        variables = {
            'IA_PROVEEDOR': 'local', 'OLLAMA_MODELO': 'mi-modelo',
            'GEMINI_API_KEY': 'g', 'GEMINI_MODELO': 'otro-modelo',
        }
        with mock.patch.dict(os.environ, variables, clear=True):
            self.assertEqual(
                ia.descripcion(),
                'local (mi-modelo), respaldo: gemini (otro-modelo)'
            )

    def test_local_sin_clave_de_gemini_no_tiene_respaldo(self):
        with mock.patch.dict(os.environ, {'IA_PROVEEDOR': 'local'}, clear=True):
            self.assertIsNone(ia.respaldo())
        variables = {'IA_PROVEEDOR': 'local', 'GEMINI_API_KEY': 'g', 'IA_RESPALDO': 'ninguno'}
        with mock.patch.dict(os.environ, variables, clear=True):
            self.assertIsNone(ia.respaldo())

    def test_si_falla_el_modelo_local_se_usa_gemini(self):
        variables = {'IA_PROVEEDOR': 'local', 'OLLAMA_MODELO': 'm', 'GEMINI_API_KEY': 'g'}
        with mock.patch.dict(os.environ, variables, clear=True), \
                mock.patch.object(ia_local, 'solicitar_json', side_effect=ia.ErrorIA('apagada')), \
                mock.patch.object(ia_gemini, 'solicitar_json', return_value=({'ok': 1}, '{}')) as gemini:
            datos, _ = ia.solicitar_json('s', [], {})

        self.assertEqual(datos, {'ok': 1})
        gemini.assert_called_once()

    def test_si_fallan_ambos_se_explican_los_dos_errores(self):
        variables = {'IA_PROVEEDOR': 'local', 'OLLAMA_MODELO': 'm', 'GEMINI_API_KEY': 'g'}
        with mock.patch.dict(os.environ, variables, clear=True), \
                mock.patch.object(ia_local, 'solicitar_json', side_effect=ia.ErrorIA('Laptop apagada.')), \
                mock.patch.object(ia_gemini, 'solicitar_json', side_effect=ia.ErrorIA('Sin internet.')):
            with self.assertRaisesMessage(ia.ErrorIA, 'Laptop apagada. Además, el respaldo (gemini)'):
                ia.solicitar_json('s', [], {})


def _respuesta_gemini(texto, razon=gemini_types.FinishReason.STOP):
    return gemini_types.GenerateContentResponse(candidates=[
        gemini_types.Candidate(
            content=gemini_types.Content(
                role='model',
                parts=[gemini_types.Part.from_text(text=texto)]
            ),
            finish_reason=razon,
        )
    ])


class ClienteGeminiFalso:
    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.llamadas = []
        self.models = self

    def generate_content(self, **kwargs):
        self.llamadas.append(kwargs)
        respuesta = self.respuestas.pop(0)

        if isinstance(respuesta, Exception):
            raise respuesta

        return respuesta


class GeminiTests(SimpleTestCase):
    def setUp(self):
        ia_gemini.reiniciar_enfriamiento()
        self.addCleanup(ia_gemini.reiniciar_enfriamiento)

    def usar(self, cliente):
        return mock.patch.object(ia_gemini, 'obtener_cliente', return_value=cliente)

    def test_convierte_texto_imagen_y_turnos(self):
        imagen = base64.standard_b64encode(b'png-falso').decode()
        mensajes = [
            {'role': 'user', 'content': [
                {'type': 'text', 'text': 'Mira:'},
                {'type': 'image', 'source': {
                    'type': 'base64', 'media_type': 'image/png', 'data': imagen,
                }},
            ]},
            {'role': 'assistant', 'content': '{"a": 1}'},
            {'role': 'user', 'content': 'Corrige esto.'},
        ]

        contenidos = ia_gemini.convertir_mensajes(mensajes, gemini_types)

        self.assertEqual([c.role for c in contenidos], ['user', 'model', 'user'])
        self.assertEqual(contenidos[0].parts[1].inline_data.data, b'png-falso')
        self.assertEqual(contenidos[0].parts[1].inline_data.mime_type, 'image/png')

    def test_pide_json_con_el_esquema_y_devuelve_los_datos(self):
        cliente = ClienteGeminiFalso([_respuesta_gemini('{"preguntas": []}')])
        esquema = {'type': 'object'}

        with self.usar(cliente), mock.patch.dict(os.environ, {'GEMINI_MODELO': ''}):
            datos, contenido = ia_gemini.solicitar_json(
                'sistema', [{'role': 'user', 'content': 'hola'}], esquema
            )

        self.assertEqual(datos, {'preguntas': []})
        self.assertEqual(contenido, '{"preguntas": []}')

        llamada = cliente.llamadas[0]
        self.assertEqual(llamada['model'], ia_gemini.MODELO_POR_DEFECTO)
        self.assertEqual(llamada['config'].response_mime_type, 'application/json')
        self.assertEqual(llamada['config'].response_json_schema, esquema)
        self.assertEqual(llamada['config'].system_instruction, 'sistema')

    def test_errores_dan_mensajes_claros(self):
        casos = [
            (gemini_errors.ClientError(429, {'error': {'message': 'quota'}}), 'límite gratuito'),
            (gemini_errors.ClientError(400, {'error': {'message': 'API key not valid'}}), 'no es válida'),
            (gemini_errors.ServerError(503, {'error': {'message': 'busy'}}), 'servidor de Gemini'),
            (httpx2.ConnectError('sin red'), 'conexión a internet'),
            (_respuesta_gemini('{}', gemini_types.FinishReason.SAFETY), 'no terminó'),
            (_respuesta_gemini('{"a":', gemini_types.FinishReason.MAX_TOKENS), 'incompleta'),
            (_respuesta_gemini('no es json'), 'no es un JSON'),
        ]

        for respuesta, mensaje in casos:
            with self.subTest(mensaje=mensaje), self.usar(ClienteGeminiFalso([respuesta])),                     mock.patch.dict(os.environ, {'GEMINI_MODELO_RESPALDO': 'ninguno'}):
                with self.assertRaisesMessage(ia.ErrorIA, mensaje):
                    ia_gemini.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})

    def test_modelo_saturado_se_salta_en_las_siguientes_llamadas(self):
        principal, respaldo = ia_gemini.MODELO_POR_DEFECTO, ia_gemini.MODELO_RESPALDO_POR_DEFECTO
        cliente = ClienteGeminiFalso([
            gemini_errors.ServerError(503, {'error': {'message': 'busy'}}),
            _respuesta_gemini('{"a": 1}'),
            _respuesta_gemini('{"a": 2}'),
        ])
        variables = {'GEMINI_MODELO': '', 'GEMINI_MODELO_RESPALDO': '', 'GEMINI_ESPERA_PRINCIPAL': ''}

        with self.usar(cliente), mock.patch.dict(os.environ, variables):
            ia_gemini.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})
            datos, _ = ia_gemini.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})

        self.assertEqual(datos, {'a': 2})
        self.assertEqual(
            [llamada['model'] for llamada in cliente.llamadas],
            [principal, respaldo, respaldo],
        )
        # Al principal se le espera menos porque hay respaldo.
        limites = [llamada['config'].http_options.timeout for llamada in cliente.llamadas]
        self.assertEqual(limites, [ia_gemini.ESPERA_PRINCIPAL_S * 1000, ia_gemini.TIEMPO_MAXIMO_MS,
                                   ia_gemini.TIEMPO_MAXIMO_MS])
        # Solo el último modelo reintenta los picos de demanda.
        reintentos = [llamada['config'].http_options.retry_options for llamada in cliente.llamadas]
        self.assertIsNone(reintentos[0])
        self.assertEqual(reintentos[1].attempts, ia_gemini.REINTENTOS)
        self.assertEqual(reintentos[1].http_status_codes, [500, 502, 503])

    def test_limite_de_uso_pasa_al_respaldo(self):
        cliente = ClienteGeminiFalso([
            gemini_errors.ClientError(429, {'error': {'message': 'quota'}}),
            _respuesta_gemini('{"ok": true}'),
        ])
        with self.usar(cliente), mock.patch.dict(os.environ, {'GEMINI_MODELO_RESPALDO': ''}):
            datos, _ = ia_gemini.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})
        self.assertEqual(datos, {'ok': True})

    def test_usa_el_modelo_de_respaldo_si_el_principal_esta_saturado(self):
        cliente = ClienteGeminiFalso([
            gemini_errors.ServerError(503, {'error': {'message': 'busy'}}),
            _respuesta_gemini('{"preguntas": []}'),
        ])

        with self.usar(cliente), mock.patch.dict(
            os.environ, {'GEMINI_MODELO': '', 'GEMINI_MODELO_RESPALDO': ''}
        ):
            datos, _ = ia_gemini.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})

        self.assertEqual(datos, {'preguntas': []})
        self.assertEqual(
            [llamada['model'] for llamada in cliente.llamadas],
            [ia_gemini.MODELO_POR_DEFECTO, ia_gemini.MODELO_RESPALDO_POR_DEFECTO],
        )

    def test_sin_clave_explica_como_obtenerla(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesMessage(ia.ErrorIA, 'GEMINI_API_KEY'):
                ia_gemini.obtener_cliente()

    def test_generador_completo_con_gemini_y_correcciones(self):
        malo = {'preguntas': [_pregunta_generada(i) for i in range(1, 15)]}
        bueno = {'preguntas': [_pregunta_generada(i) for i in range(1, 16)]}
        cliente = ClienteGeminiFalso([
            _respuesta_gemini(json.dumps(malo)),
            _respuesta_gemini(json.dumps(bueno)),
        ])

        with mock.patch.dict(os.environ, {'IA_PROVEEDOR': 'gemini'}), self.usar(cliente):
            resultado = generador.generar_nivel(CONTEXTO)

        self.assertEqual(len(resultado), 15)

        segunda = cliente.llamadas[1]['contents']
        self.assertEqual([c.role for c in segunda], ['user', 'model', 'user'])
        self.assertIn('15 preguntas', segunda[2].parts[0].text)


class RespuestaOllamaFalsa:
    def __init__(self, cuerpo, estado=200):
        self.cuerpo = cuerpo
        self.status_code = estado
        self.text = json.dumps(cuerpo)

    def json(self):
        return self.cuerpo

    def raise_for_status(self):
        if self.status_code >= 400:
            raise ia_local.requests.HTTPError(str(self.status_code))


class ModeloLocalTests(SimpleTestCase):
    VARIABLES = {'OLLAMA_URL': 'http://laptop:11434/', 'OLLAMA_MODELO': 'modelo-prueba'}

    def solicitar(self, respuesta=None, error=None, mensajes=None):
        with mock.patch.dict(os.environ, self.VARIABLES, clear=True), \
                mock.patch.object(ia_local.requests, 'post', return_value=respuesta,
                                  side_effect=error) as post:
            resultado = ia_local.solicitar_json(
                'sistema', mensajes or [{'role': 'user', 'content': 'hola'}], {'type': 'object'}
            )
        return resultado, post

    def test_envia_esquema_y_mensajes_a_ollama(self):
        mensajes = [
            {'role': 'user', 'content': [
                {'type': 'text', 'text': 'mira'},
                {'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/png', 'data': 'QUJD'}},
            ]},
            {'role': 'assistant', 'content': '{}'},
            {'role': 'user', 'content': 'corrige'},
        ]
        respuesta = RespuestaOllamaFalsa({'message': {'content': '{"preguntas": []}'}, 'done_reason': 'stop'})

        (datos, texto), post = self.solicitar(respuesta, mensajes=mensajes)

        self.assertEqual(datos, {'preguntas': []})
        self.assertEqual(post.call_args.args[0], 'http://laptop:11434/api/chat')
        cuerpo = post.call_args.kwargs['json']
        self.assertEqual(cuerpo['model'], 'modelo-prueba')
        self.assertEqual(cuerpo['format'], {'type': 'object'})
        self.assertFalse(cuerpo['stream'])
        self.assertEqual([m['role'] for m in cuerpo['messages']], ['system', 'user', 'assistant', 'user'])
        self.assertEqual(cuerpo['messages'][1], {'role': 'user', 'content': 'mira', 'images': ['QUJD']})

    def test_ignora_el_pensamiento_de_modelos_de_razonamiento(self):
        respuesta = RespuestaOllamaFalsa({'message': {'content': '<think>a ver...</think>\n{"a": 1}'}})
        (datos, _), _ = self.solicitar(respuesta)
        self.assertEqual(datos, {'a': 1})

    def test_errores_dan_mensajes_claros(self):
        casos = [
            (dict(error=ia_local.requests.ConnectionError()), 'laptop esté encendida'),
            (dict(error=ia_local.requests.Timeout()), 'tardó más de'),
            (dict(respuesta=RespuestaOllamaFalsa({'error': "model 'x' not found"}, 404)), 'ollama pull modelo-prueba'),
            (dict(respuesta=RespuestaOllamaFalsa({'message': {'content': '{"a":'}, 'done_reason': 'length'})), 'incompleta'),
            (dict(respuesta=RespuestaOllamaFalsa({'message': {'content': 'no es json'}})), 'no es un JSON'),
        ]
        for argumentos, mensaje in casos:
            with self.subTest(mensaje=mensaje):
                with self.assertRaisesMessage(ia.ErrorIA, mensaje):
                    self.solicitar(**argumentos)

    def test_sin_modelo_explica_que_configurar(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesMessage(ia.ErrorIA, 'OLLAMA_MODELO'):
                ia_local.solicitar_json('s', [{'role': 'user', 'content': 'x'}], {})

    def test_diagnostico(self):
        tags = RespuestaOllamaFalsa({'models': [{'name': 'modelo-prueba:latest'}]})
        with mock.patch.dict(os.environ, self.VARIABLES, clear=True), \
                mock.patch.object(ia_local.requests, 'get', return_value=tags):
            ok, mensaje = ia_local.diagnostico()
        self.assertTrue(ok, mensaje)

        with mock.patch.dict(os.environ, dict(self.VARIABLES, OLLAMA_MODELO='otro'), clear=True), \
                mock.patch.object(ia_local.requests, 'get', return_value=tags):
            ok, mensaje = ia_local.diagnostico()
        self.assertFalse(ok)
        self.assertIn('ollama pull otro', mensaje)

        with mock.patch.dict(os.environ, self.VARIABLES, clear=True), \
                mock.patch.object(ia_local.requests, 'get', side_effect=ia_local.requests.ConnectionError()):
            ok, mensaje = ia_local.diagnostico()
        self.assertFalse(ok)
        self.assertIn('laptop:11434', mensaje)


# ---------------------------------------------------------------------------
# Tareas del tutor
# ---------------------------------------------------------------------------

CONTEXTO_TAREA = generador.ContextoActividad(
    materia_slug='matematicas',
    materia_nombre='Matemáticas',
    titulo_nivel='Sumas',
    dificultad='Básico',
    tema='Sumas con frutas',
    descripcion='Sumas sencillas usando frutas para contar.',
    cantidad=3,
)


class GeneradorTareasTests(SimpleTestCase):
    def test_genera_la_cantidad_pedida_sin_codigos(self):
        def solicitar_falso(system, mensajes, esquema):
            return {'preguntas': [_pregunta_generada(i) for i in range(1, 4)]}, []

        preguntas = generador.generar_actividad(CONTEXTO_TAREA, solicitar=solicitar_falso)

        self.assertEqual(len(preguntas), 3)
        self.assertNotIn('codigo', preguntas[0])

    def test_pide_corregir_si_no_es_la_cantidad_pedida(self):
        respuestas = iter([
            [_pregunta_generada(i) for i in range(1, 6)],
            [_pregunta_generada(i) for i in range(1, 4)],
        ])
        pedidos = []

        def solicitar_falso(system, mensajes, esquema):
            pedidos.append(mensajes[-1]['content'])
            return {'preguntas': next(respuestas)}, []

        preguntas = generador.generar_actividad(CONTEXTO_TAREA, solicitar=solicitar_falso)

        self.assertEqual(len(preguntas), 3)
        self.assertIn('exactamente 3 preguntas', pedidos[1])

    def test_el_prompt_incluye_lo_que_pidio_el_tutor(self):
        prompt = generador.construir_prompt_actividad(CONTEXTO_TAREA)

        self.assertIn('Sumas con frutas', prompt)
        self.assertIn('usando frutas para contar', prompt)
        self.assertIn('Escribe exactamente 3 preguntas', prompt)

    def test_limita_preguntas_escritas_en_tareas_cortas(self):
        preguntas = [
            _pregunta_generada(i, tipo='texto', opciones=[], respuesta_esperada=str(i + 1))
            for i in range(1, 4)
        ]
        errores = generador.validar(
            preguntas, 'matematicas', total=3,
            max_texto=generador.max_texto_actividad('matematicas', 3),
        )
        self.assertTrue(any('tipo "texto"' in e for e in errores))

    def test_reemplazo_no_puede_repetir_una_pregunta(self):
        existentes = [_pregunta_generada(i) for i in range(1, 4)]
        respuestas = iter([[existentes[1]], [_pregunta_generada(9)]])

        def solicitar_falso(system, mensajes, esquema):
            return {'preguntas': next(respuestas)}, []

        nueva = generador.generar_reemplazo(
            CONTEXTO_TAREA, existentes, existentes[0], solicitar=solicitar_falso
        )
        self.assertEqual(nueva['enunciado'], _pregunta_generada(9)['enunciado'])


@mock.patch.object(actividades, 'EN_SEGUNDO_PLANO', False)
@mock.patch.object(actividades, 'PREGENERAR_VOZ', False)
@mock.patch('aprendizaje.services.actividades.ia.descripcion', return_value='ia-falsa')
class TareasDelTutorTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Matemáticas')
        self.nivel = Nivel.objects.create(
            materia=self.materia, numero=1,
            dificultad=Nivel.Dificultad.BASICO, titulo='Sumas'
        )
        for i in range(1, 7):
            pregunta = Pregunta.objects.create(
                codigo=f'MAT-N01-P{i:03d}', nivel=self.nivel,
                enunciado=f'Pregunta del nivel {i}', tipo='multiple',
                respuesta_esperada='1',
            )
            OpcionRespuesta.objects.create(pregunta=pregunta, texto='1', es_correcta=True)

    def crear(self, generar=None, **datos):
        formulario = {
            'materia': self.materia.id,
            'nivel': self.nivel.id,
            'tema': 'Sumas con frutas',
            'descripcion': 'Sumas sencillas usando frutas para contar.',
            'dificultad': 'basico',
            'cantidad_ejercicios': '3',
            'fecha_publicacion': timezone.localdate().isoformat(),
        }
        formulario.update(datos)
        generar = generar or mock.Mock(return_value=[
            generador.limpiar_pregunta(_pregunta_generada(i)) for i in range(1, 4)
        ])
        with mock.patch('aprendizaje.services.actividades.generador.generar_actividad', generar):
            respuesta = self.client.post(reverse('nueva_actividad'), formulario)
        return respuesta, generar

    def accion(self, actividad, accion, **extra):
        return self.client.post(
            reverse('accion_actividad', args=[actividad.id]),
            {'accion': accion, **extra},
        )

    def publicar(self):
        self.crear()
        actividad = Actividad.objects.get()
        self.accion(actividad, 'aprobar')
        actividad.refresh_from_db()
        return actividad

    def test_zona_del_tutor_sin_login_con_boton_estilizado_y_salida(self, _):
        panel = self.client.get(reverse('tutor'))
        self.assertEqual(panel.status_code, 200)
        self.assertContains(panel, 'Modo niña')
        self.assertEqual(self.client.get(reverse('nueva_actividad')).status_code, 200)

        inicio = self.client.get(reverse('listar_materias'))
        self.assertContains(inicio, 'class="boton-tutor"')
        self.assertContains(inicio, f'href="{reverse("tutor")}"')

    def test_crear_tarea_deja_un_borrador_para_revisar(self, _):
        respuesta, generar = self.crear()
        actividad = Actividad.objects.get()

        self.assertRedirects(respuesta, reverse('ver_actividad', args=[actividad.id]))
        self.assertEqual(actividad.estado, Actividad.Estado.REVISION)
        self.assertEqual(len(actividad.borrador), 3)
        self.assertEqual(actividad.proveedor_ia, 'ia-falsa')
        contexto = generar.call_args.args[0]
        self.assertEqual((contexto.tema, contexto.cantidad), ('Sumas con frutas', 3))

        pagina = self.client.get(reverse('ver_actividad', args=[actividad.id]))
        self.assertContains(pagina, 'Publicar para Samari')
        self.assertContains(pagina, 'Otra versión')

    def test_formulario_pide_una_descripcion_util(self, _):
        respuesta, generar = self.crear(descripcion='nada')

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'un poco más de detalle')
        self.assertContains(respuesta, 'value="Sumas con frutas"')
        self.assertFalse(Actividad.objects.exists())
        generar.assert_not_called()

    def test_si_la_ia_falla_se_puede_reintentar(self, _):
        falla = mock.Mock(side_effect=generador.ErrorGeneracion(['Pregunta 1: falta la pista.']))
        self.crear(generar=falla)
        actividad = Actividad.objects.get()
        self.assertEqual(actividad.estado, Actividad.Estado.ERROR)
        self.assertIn('falta la pista', actividad.error)

        bien = mock.Mock(return_value=[generador.limpiar_pregunta(_pregunta_generada(1))])
        with mock.patch('aprendizaje.services.actividades.generador.generar_actividad', bien):
            self.accion(actividad, 'regenerar')

        actividad.refresh_from_db()
        self.assertEqual(actividad.estado, Actividad.Estado.REVISION)

    def test_quitar_y_cambiar_preguntas_del_borrador(self, _):
        self.crear()
        actividad = Actividad.objects.get()
        primera = actividad.borrador[0]['enunciado']

        self.accion(actividad, 'quitar', indice=0)
        actividad.refresh_from_db()
        self.assertEqual(len(actividad.borrador), 2)
        self.assertNotIn(primera, [p['enunciado'] for p in actividad.borrador])

        nueva = generador.limpiar_pregunta(_pregunta_generada(8))
        with mock.patch(
            'aprendizaje.services.actividades.generador.generar_reemplazo',
            return_value=nueva,
        ):
            self.accion(actividad, 'cambiar', indice=1)
        actividad.refresh_from_db()
        self.assertEqual(actividad.borrador[1], nueva)

    def test_publicar_y_la_nina_juega_la_tarea(self, _):
        actividad = self.publicar()

        self.assertEqual(actividad.estado, Actividad.Estado.APROBADA)
        codigos = list(actividad.preguntas.values_list('codigo', flat=True))
        self.assertEqual(codigos[0], f'TUT-{actividad.id:04d}-P001')

        inicio = self.client.get(reverse('listar_materias'))
        self.assertContains(inicio, 'Tareas de tu tutor')
        self.assertContains(inicio, 'Sumas con frutas')
        self.assertContains(inicio, '¡Nueva!')
        self.assertContains(inicio, pollito.mensaje_actividad(actividad))

        self.client.get(reverse('iniciar_actividad', args=[actividad.id]))
        clave = f'actividad_{actividad.id}'

        for _ in range(3):
            partida = self.client.session[clave]
            pregunta = Pregunta.objects.get(id=partida['preguntas'][partida['indice']])
            self.assertEqual(pregunta.actividad, actividad)
            correcta = pregunta.opciones.get(es_correcta=True)
            self.client.post(
                reverse('contestar_pregunta_actividad', args=[actividad.id]),
                {'indice': partida['indice'], 'opcion_id': correcta.id},
            )
            self.client.post(
                reverse('continuar_pregunta_actividad', args=[actividad.id]),
                {'indice': partida['indice']},
            )

        resultado = self.client.get(reverse('resultado_actividad', args=[actividad.id]))
        self.assertEqual(resultado.context['total_estrellas'], 3)
        self.assertContains(resultado, 'Volver al inicio')

        actividad.refresh_from_db()
        self.assertTrue(actividad.completada)
        self.assertEqual(actividad.mejor_puntos, 30)

    def test_preguntas_de_tareas_no_se_mezclan_con_el_nivel(self, _):
        actividad = self.publicar()

        self.client.get(reverse('iniciar_nivel', args=[self.nivel.id]))
        ids = self.client.session[f'partida_{self.nivel.id}']['preguntas']
        self.assertFalse(Pregunta.objects.filter(id__in=ids, actividad__isnull=False).exists())

        # Con solo 5 preguntas propias, el nivel sigue "próximamente"
        # aunque la tarea tenga más preguntas en ese nivel.
        Pregunta.objects.filter(actividad__isnull=True).first().delete()
        camino = self.client.get(reverse('listar_niveles', args=[self.materia.id])).context['camino']
        self.assertEqual(camino[0]['estado'], 'proximamente')
        self.assertEqual(actividad.preguntas.count(), 3)

    def test_borrador_y_tareas_archivadas_no_se_pueden_jugar(self, _):
        self.crear()
        actividad = Actividad.objects.get()
        respuesta = self.client.get(reverse('iniciar_actividad', args=[actividad.id]))
        self.assertEqual(respuesta.status_code, 404)

        self.accion(actividad, 'aprobar')
        self.accion(actividad, 'archivar')
        respuesta = self.client.get(reverse('iniciar_actividad', args=[actividad.id]))
        self.assertEqual(respuesta.status_code, 404)
        self.assertNotContains(self.client.get(reverse('listar_materias')), 'Tareas de tu tutor')

    def test_generacion_interrumpida_se_puede_reintentar(self, _):
        actividad = Actividad.objects.create(
            materia=self.materia, nivel=self.nivel, tema='Restas',
            descripcion='Restas sencillas con dedos.', dificultad='basico', cantidad=2,
        )
        Actividad.objects.filter(id=actividad.id).update(
            actualizada=timezone.now() - timedelta(minutes=10)
        )

        pagina = self.client.get(reverse('ver_actividad', args=[actividad.id]))

        self.assertContains(pagina, 'se interrumpió')
        self.assertContains(pagina, 'Volver a intentar')


class PronunciacionTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Español')
        self.nivel = Nivel.objects.create(
            materia=self.materia,
            numero=11,
            dificultad=Nivel.Dificultad.AVANZADO,
            titulo='Pronunciación',
        )
        for i in range(1, 7):
            Pregunta.objects.create(
                codigo=f'ESP-N11-P00{i}',
                nivel=self.nivel,
                enunciado='Di en voz alta: manzana 🍎' if i == 1 else f'Di en voz alta: sol {i}',
                tipo=Pregunta.Tipo.PRONUNCIACION,
                respuesta_esperada='manzana' if i == 1 else f'sol',
                palabras_clave=['manzana', 'la manzana'] if i == 1 else ['sol'],
                pista='Sepáralo en sílabas: man - za - na.',
                explicacion='Se dice «manzana».',
            )

    def test_evaluacion_pronunciacion_tolera_variaciones_y_rechaza_otra_palabra(self):
        from aprendizaje.services.ejercicios import respuesta_pronunciacion_correcta

        self.assertTrue(respuesta_pronunciacion_correcta('manzana', 'manzana'))
        self.assertTrue(respuesta_pronunciacion_correcta('¡La manzana!', 'manzana'))
        self.assertTrue(respuesta_pronunciacion_correcta('mansana', 'manzana'))
        self.assertTrue(respuesta_pronunciacion_correcta('estreya', 'estrella'))
        self.assertFalse(respuesta_pronunciacion_correcta('elefante', 'manzana'))
        self.assertFalse(respuesta_pronunciacion_correcta('', 'manzana'))

    def test_partida_pronunciacion_renderiza_microfono_y_evalua_respuesta(self):
        self.client.get(reverse('iniciar_nivel', args=[self.nivel.id]))
        pagina = self.client.get(reverse('mostrar_pregunta', args=[self.nivel.id]))
        self.assertEqual(pagina.status_code, 200)
        self.assertContains(pagina, 'id="boton-microfono"')
        self.assertContains(pagina, 'SpeechRecognition')

        clave = f'partida_{self.nivel.id}'
        partida = self.client.session[clave]
        pregunta = Pregunta.objects.get(id=partida['preguntas'][partida['indice']])

        resp_error = self.client.post(
            reverse('contestar_pregunta', args=[self.nivel.id]),
            {'indice': partida['indice'], 'respuesta': 'otra palabra'},
        )
        self.assertEqual(resp_error.status_code, 302)
        self.assertEqual(self.client.session[clave]['retro']['estado'], pollito.PISTA)

        resp_ok = self.client.post(
            reverse('contestar_pregunta', args=[self.nivel.id]),
            {'indice': partida['indice'], 'respuesta': pregunta.respuesta_esperada},
        )
        self.assertEqual(resp_ok.status_code, 302)
        self.assertEqual(self.client.session[clave]['retro']['estado'], pollito.CORRECTA)


class ContextoCurricularTutorTests(TestCase):
    def test_json_cubre_todos_los_niveles_y_ejemplos_son_validos(self):
        from aprendizaje.services import contexto_tutor

        call_command('crear_niveles', verbosity=0)
        niveles = list(Nivel.objects.select_related('materia'))
        self.assertEqual(len(niveles), 33)

        temas_mapa = contexto_tutor.temas_rapidos_por_nivel(niveles)
        self.assertEqual(len(temas_mapa), 33)

        for nivel in niveles:
            slug = contexto_tutor.SLUG_POR_NOMBRE[nivel.materia.nombre]
            ficha = contexto_tutor.ficha_nivel(slug, nivel.titulo, numero=nivel.numero)
            self.assertIsNotNone(ficha, f'Falta ficha para {nivel.materia.nombre} - {nivel.titulo}')
            self.assertGreaterEqual(len(ficha.get('temas_rapidos', [])), 4)
            ejemplos = ficha.get('ejemplos', [])
            self.assertGreaterEqual(len(ejemplos), 1)
            errores = generador.validar(ejemplos, slug, total=len(ejemplos), max_texto=len(ejemplos))
            self.assertEqual(errores, [], f'Errores en {nivel.titulo}: {errores}')

    def test_prompt_enriquece_frase_corta_del_tutor_y_formulario_muestra_chips(self):
        call_command('crear_niveles', verbosity=0)
        nivel_vocales = Nivel.objects.select_related('materia').get(
            materia__nombre='Español', titulo='Vocales y letras'
        )
        ctx = generador.ContextoActividad(
            materia_slug='espanol',
            materia_nombre='Español',
            titulo_nivel=nivel_vocales.titulo,
            dificultad='Básico',
            tema='Repasar las cinco vocales',
            descripcion='Genérame ejercicios para repasar vocales',
            cantidad=3,
        )
        prompt = generador.construir_prompt_actividad(ctx)
        self.assertIn('Contexto curricular automático', prompt)
        self.assertIn('Identificar las vocales (A, E, I, O, U)', prompt)
        self.assertIn('¿Con qué vocal empieza la palabra «oso»?', prompt)

        respuesta = self.client.get(reverse('nueva_actividad'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'id="contenedor-temas-rapidos"')
        self.assertContains(respuesta, 'id="temas-por-nivel"')
        self.assertContains(respuesta, 'Repasar las cinco vocales')
        self.assertContains(respuesta, 'name="descripcion"')
        self.assertContains(respuesta, 'minlength="10"')

    def test_validador_contenido_detecta_huecos_rotos_emojis_y_fuera_de_tema(self):
        from aprendizaje.services import validador_contenido

        p_emoji = {'enunciado': '¿Cómo se dice 👄 «nariz» en inglés?'}
        validador_contenido.sanear_emojis_pregunta(p_emoji, 'ingles', 'Partes del cuerpo')
        self.assertEqual(p_emoji['enunciado'], '¿Cómo se dice 👃 «nariz» en inglés?')

        malas_completar = [
            {'enunciado': '¿Qué letra falta en «c_a_t» para decir «gato»?', 'respuesta_esperada': 'a'},
            {'enunciado': '¿Qué letra falta en «pe_a» para decir «casa»?', 'respuesta_esperada': 'r'},
        ]
        self.assertEqual(
            len(validador_contenido.validar_coherencia_actividad(malas_completar, 'espanol', 'Completar palabras', 'Palabras')),
            2,
        )
        malas_silabas = [
            {'enunciado': 'Si juntas las sílabas «pe» + «la», ¿qué formas?', 'respuesta_esperada': 'pelota'},
        ]
        self.assertEqual(
            len(validador_contenido.validar_coherencia_actividad(malas_silabas, 'espanol', 'Formación de palabras', 'Palabras')),
            1,
        )

        malas_ing = [
            {'enunciado': '¿Cómo se dice perro en inglés?', 'respuesta_esperada': 'dog', 'explicacion': ''},
        ]
        errs_ing = validador_contenido.validar_coherencia_actividad(
            malas_ing, 'ingles', 'Partes del cuerpo', 'Repaso del cuerpo humano'
        )
        self.assertEqual(len(errs_ing), 1)

        malas_mat = [
            {'enunciado': '¿Cuánto es 3 + 2?', 'respuesta_esperada': '6'},
        ]
        errs_mat = validador_contenido.validar_coherencia_actividad(
            malas_mat, 'matematicas', 'Sumas', 'Sumas'
        )
        self.assertEqual(len(errs_mat), 1)



class HeuristicasNielsenTests(TestCase):
    def setUp(self):
        self.materia = Materia.objects.create(nombre='Matemáticas')
        self.nivel_1 = Nivel.objects.create(
            materia=self.materia,
            numero=1,
            dificultad=Nivel.Dificultad.BASICO,
            titulo='Conteo',
        )
        self.nivel_2 = Nivel.objects.create(
            materia=self.materia,
            numero=2,
            dificultad=Nivel.Dificultad.BASICO,
            titulo='Sumas',
        )
        for nivel in (self.nivel_1, self.nivel_2):
            for i in range(1, 7):
                p = Pregunta.objects.create(
                    codigo=f'H-N{nivel.numero}-P{i}',
                    nivel=nivel,
                    enunciado=f'¿Cuánto es {i}?',
                    tipo='texto',
                    respuesta_esperada=str(i),
                    pista='Cuenta con tus dedos.',
                    explicacion=f'La respuesta es {i}.',
                )
                OpcionRespuesta.objects.create(pregunta=p, texto=str(i), es_correcta=True)

    def test_bloqueo_progresivo_impide_entrar_por_url_al_nivel_bloqueado(self):
        camino = self.client.get(reverse('listar_niveles', args=[self.materia.id]))
        self.assertContains(camino, 'Candadito cerrado')
        self.assertContains(camino, 'tarjeta-pictograma')

        respuesta = self.client.get(reverse('iniciar_nivel', args=[self.nivel_2.id]))
        self.assertRedirects(respuesta, reverse('listar_niveles', args=[self.materia.id]))

    def test_deshacer_al_ocultar_tarea_completada(self):
        actividad = Actividad.objects.create(
            materia=self.materia,
            nivel=self.nivel_1,
            tema='Tarea de conteo',
            descripcion='Contar objetos sencillos.',
            dificultad='basico',
            cantidad=1,
            estado=Actividad.Estado.APROBADA,
            completada=True,
            mejor_puntos=10,
        )
        Pregunta.objects.create(
            codigo='TUT-UNDO-1',
            nivel=self.nivel_1,
            actividad=actividad,
            enunciado='¿Cuánto es 1?',
            tipo='texto',
            respuesta_esperada='1',
        )

        resp_quitar = self.client.post(reverse('quitar_tarea', args=[actividad.id]), follow=True)
        actividad.refresh_from_db()
        self.assertTrue(actividad.quitada)
        self.assertContains(resp_quitar, 'Deshacer')
        self.assertContains(resp_quitar, reverse('restaurar_tarea', args=[actividad.id]))

        self.client.post(reverse('restaurar_tarea', args=[actividad.id]))
        actividad.refresh_from_db()
        self.assertFalse(actividad.quitada)

    def test_pregunta_muestra_contador_modo_enfoque_e_intentos_previos(self):
        self.client.get(reverse('iniciar_nivel', args=[self.nivel_1.id]))
        pantalla = self.client.get(reverse('mostrar_pregunta', args=[self.nivel_1.id]))
        self.assertContains(pantalla, 'Pregunta 1 de 6')
        self.assertContains(pantalla, 'pasitos-juego')
        self.assertContains(pantalla, 'modo-juego')
        self.assertContains(pantalla, 'id="modal-salir-juego"')
        self.assertContains(pantalla, 'id="modal-ayuda"')
        self.assertNotContains(pantalla, 'id="menu-lateral"')

        partida = self.client.session[f'partida_{self.nivel_1.id}']
        self.client.post(
            reverse('contestar_pregunta', args=[self.nivel_1.id]),
            {'indice': partida['indice'], 'respuesta': '99'},
        )
        pantalla_error = self.client.get(reverse('mostrar_pregunta', args=[self.nivel_1.id]))
        self.assertContains(pantalla_error, 'Ya probaste:')
        self.assertContains(pantalla_error, 'ficha-intento')
        self.assertContains(pantalla_error, '99')

    def test_historial_muestra_todas_y_protege_archivadas_de_404(self):
        act_pub = Actividad.objects.create(
            materia=self.materia, nivel=self.nivel_1, tema='Activa',
            descripcion='Activa desc', dificultad='basico', cantidad=1,
            estado=Actividad.Estado.APROBADA,
        )
        act_arch = Actividad.objects.create(
            materia=self.materia, nivel=self.nivel_1, tema='Guardada',
            descripcion='Guardada desc', dificultad='basico', cantidad=1,
            estado=Actividad.Estado.ARCHIVADA,
        )
        respuesta = self.client.get(reverse('historial_tareas'))
        self.assertContains(respuesta, 'Activa')
        self.assertContains(respuesta, 'Guardada')
        self.assertContains(respuesta, reverse('iniciar_actividad', args=[act_pub.id]))
        self.assertNotContains(respuesta, reverse('iniciar_actividad', args=[act_arch.id]))

    def test_juegos_muestra_progreso_estrellas_y_cruceta_tactil(self):
        respuesta = self.client.get(reverse('juegos'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, '0 de 8 estrellas')
        self.assertContains(respuesta, 'camino-estrellas-premio')
        self.assertContains(respuesta, 'cruceta-viborita')
        self.assertContains(respuesta, 'pausar-ping-pong')

    def test_al_iniciar_juego_pollito_no_habla_automaticamente_y_limpia_sesion(self):
        RegistroPuntos.objects.create(nivel=self.nivel_1, puntos=8)

        menu = self.client.get(reverse('juegos'))
        self.assertContains(menu, '¡Tienes juegos listos!')
        self.assertContains(menu, 'data-auto')

        inicio = self.client.get(reverse('jugar_ping_pong'), follow=True)
        self.assertEqual(inicio.status_code, 200)
        self.assertTrue(inicio.context['abrir_ping_pong'])
        self.assertTrue(inicio.context['juego_abierto'])
        self.assertNotContains(inicio, 'data-auto')

        fin = self.client.post(reverse('finalizar_ping_pong'))
        self.assertEqual(fin.status_code, 200)

        # Recargar ?abrir_ping_pong=1 tras terminar limpia la URL y no reabre el modal
        recarga = self.client.get(f"{reverse('juegos')}?abrir_ping_pong=1")
        self.assertRedirects(recarga, reverse('juegos'))

    def test_tutor_filtra_por_estado_y_marca_niveles_completados(self):
        Puntos.objects.create(materia=self.materia, nivel=self.nivel_1, puntos=60, completado=True)
        Actividad.objects.create(
            materia=self.materia, nivel=self.nivel_1, tema='En revisión',
            descripcion='Desc revisión', dificultad='basico', cantidad=1,
            estado=Actividad.Estado.REVISION,
        )
        Actividad.objects.create(
            materia=self.materia, nivel=self.nivel_1, tema='Archivada vieja',
            descripcion='Desc archivada', dificultad='basico', cantidad=1,
            estado=Actividad.Estado.ARCHIVADA,
        )

        panel_filtrado = self.client.get(reverse('tutor') + '?estado=revision')
        self.assertContains(panel_filtrado, 'En revisión')
        self.assertNotContains(panel_filtrado, 'Archivada vieja')

        form_tutor = self.client.get(reverse('nueva_actividad'))
        self.assertContains(form_tutor, 'Nivel 1 - Conteo (✓ Completado)')
