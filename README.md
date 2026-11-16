# 🐣 AprendeClaro

App educativa para una niña de 6 años (primero de primaria) con TDAH. Practica **Inglés**, **Español** y **Matemáticas** por niveles, acompañada de un pollito que le lee todo en voz alta, le da pistas y le explica con cariño cuando se equivoca.

Está pensada para usarse en el **celular**.

## Qué incluye

- **Niveles por materia** con camino de progreso, estrellas y desbloqueo.
- **Pollito con voz**: lee preguntas, opciones, pistas y explicaciones (Edge TTS, voz `es-MX`).
- **Tareas del tutor**: el tutor describe qué quiere que practique la niña, la IA (Gemini) escribe un borrador, el tutor lo revisa y lo publica. La niña lo ve como "⭐ Tarea de tu tutor".
- **Preparado para un modelo de IA local** con Ollama (desactivado por ahora). Ver [docs/modelo_local.md](docs/modelo_local.md).

## Instalación

Requiere **Python 3.13** o superior.

```bash
git clone https://github.com/EmilianoArenas/AprendeClaro.git
cd AprendeClaro

python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### Claves

Copia `.env.example` como `.env` y agrega tu clave de Gemini (gratis en [Google AI Studio](https://aistudio.google.com/)):

```
GEMINI_API_KEY=tu_clave
```

La clave solo hace falta para **crear tareas del tutor**. Jugar los niveles funciona sin ella.

### Base de datos y contenido

```bash
python manage.py migrate
python manage.py crear_niveles                  # materias y niveles
python manage.py cargar_preguntas               # preguntas desde aprendizaje/data/
python manage.py pregenerar_voces               # opcional: audio listo al instante (~10 min)
```

### Ejecutar

```bash
python manage.py runserver
```

Abre http://127.0.0.1:8000/.

Para probarlo en un celular de la misma red Wi-Fi, ejecuta `python manage.py runserver 0.0.0.0:8000`, agrega la IP de la computadora a `ALLOWED_HOSTS` en `config/settings.py` y abre `http://<IP>:8000/` en el celular.

## Zona del tutor

No aparece como botón para que la niña no entre por accidente: **mantén presionado "🐣 AprendeClaro"** en el inicio durante 2 segundos.

Ahí se crean, revisan y publican las tareas. No pide contraseña; si la app se publica en internet, hay que volver a protegerla.

## Comandos útiles

| Comando | Para qué |
|---|---|
| `python manage.py test aprendizaje` | Corre las pruebas. |
| `python manage.py probar_ia [--generar]` | Revisa qué IA está configurada; con `--generar`, hace una prueba real. |
| `python manage.py generar_preguntas --materia matematicas --nivel 5` | Borrador con IA de un nivel completo (15 preguntas) para revisarlo. |
| `python manage.py cargar_preguntas --materia matematicas --nivel 5` | Carga un archivo de `aprendizaje/data/` a la base de datos. |
| `python manage.py pregenerar_voces` | Genera el audio de todo lo que dice el pollito. |

## Configuración

Todas las opciones están explicadas en [.env.example](.env.example): proveedor de IA, modelos de Gemini y su respaldo, modelo local y voz del pollito.

## Estructura

```
aprendizaje/
  services/      lógica: partidas, pollito, voz, IA (Gemini / local), tareas del tutor
  management/    comandos (crear_niveles, cargar_preguntas, pregenerar_voces, ...)
  data/          preguntas de cada materia en JSON
  static/        CSS y JavaScript (voz, pollito, acceso del tutor)
templates/       pantallas
media/preguntas/ imágenes de las preguntas
docs/            guías (modelo local)
```
