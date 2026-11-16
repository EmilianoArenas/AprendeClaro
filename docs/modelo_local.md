# Modelo de IA local (Ollama)

AprendeClaro puede generar las tareas del tutor con un modelo propio en lugar de la API de Gemini. Así no depende del tráfico de la API. El código ya está listo; esta guía explica cómo activarlo.

> **Estado actual:** desactivado. La app usa Gemini (`IA_PROVEEDOR=gemini`).

## Cómo funciona

```
Celular de la niña / tutor ──► Servidor Django ──► Ollama en la laptop con GPU
                                      │                (http://IP:11434)
                                      └──► si falla ──► Gemini (respaldo automático)
```

- Solo **generar contenido** usa el modelo (crear una tarea, pedir "otra versión"). Jugar no depende de él.
- Si la laptop está apagada o el modelo falla, se usa **Gemini automáticamente**, siempre que exista `GEMINI_API_KEY`.
- Las validaciones, la autocorrección y la revisión del tutor funcionan igual con cualquier modelo.

## 1. Requisitos

| | Mínimo | Recomendado |
|---|---|---|
| Tarjeta gráfica | 4 GB de VRAM (NVIDIA de preferencia) | 8 GB o más |
| Tamaño de modelo | ~3–4B parámetros | 7–8B parámetros |
| Tiempo aprox. (tarea de 10 preguntas) | ~1 min | ~1 min, con mejor calidad |

- **NVIDIA** funciona directo con Ollama. **AMD** en Windows tiene soporte más limitado: revisa la lista de tarjetas compatibles en ollama.com.
- La laptop y el servidor Django deben estar **en la misma red** (el mismo Wi-Fi).

## 2. Instalar Ollama en la laptop con GPU

1. Descarga e instala Ollama desde https://ollama.com/download.
2. Descarga un modelo:

   ```
   ollama pull <modelo>
   ```

   **Qué modelo elegir:**
   - Uno de tipo *instruct* con buen español, de **~3–4B** si la tarjeta tiene 4 GB. Por ejemplo, de las familias Qwen, Gemma o Llama. Revisa en ollama.com/library cuáles hay en ese momento.
   - **Evita los DeepSeek-R1 "destilados"** para esto. Son modelos de razonamiento: escriben un análisis largo antes de responder y resultan mucho más lentos para preguntas cortas.
   - Prueba 2 o 3 modelos con el paso 5 y quédate con el mejor.

## 3. Permitir que el servidor se conecte

*Si Django corre en la misma laptop que Ollama, omite este paso.*

1. En la laptop con Ollama, crea la variable de entorno de Windows `OLLAMA_HOST` con el valor `0.0.0.0`: Configuración → Sistema → Acerca de → Configuración avanzada del sistema → Variables de entorno.
2. Cierra Ollama desde el ícono junto al reloj y vuelve a abrirlo.
3. Si Windows lo pregunta, permite el acceso en **redes privadas**. Si no, abre el puerto **11434** en el Firewall de Windows.
4. Anota la IP de la laptop: ejecuta `ipconfig` y busca "Dirección IPv4", por ejemplo `192.168.1.50`.

> No abras el puerto 11434 hacia internet: Ollama no tiene contraseña.

## 4. Configurar AprendeClaro

En el archivo `.env` de la computadora donde corre Django:

```
IA_PROVEEDOR=local
OLLAMA_URL=http://192.168.1.50:11434
OLLAMA_MODELO=<el mismo nombre del paso 2>
```

Reinicia el servidor de Django para que lea el `.env`.

## 5. Verificar

```
python manage.py probar_ia
```

Muestra qué IA está activa y si Ollama responde con el modelo descargado. Para una prueba real, que genera 1 pregunta y mide el tiempo:

```
python manage.py probar_ia --generar
```

Para comparar modelos, cambia `OLLAMA_MODELO`, repite `--generar` y compara:
- el tiempo,
- si la pregunta cumple las reglas: tres opciones, pista que no da la respuesta y explicación cálida,
- qué tan natural suena para una niña de 6 años.

## Opciones

| Variable | Para qué |
|---|---|
| `OLLAMA_TIEMPO_MAXIMO=300` | Segundos máximos por respuesta. Súbelo si la laptop es lenta. |
| `IA_RESPALDO=ninguno` | Desactiva el respaldo con Gemini. Si la laptop falla, se muestra el error al tutor. |
| Borrar `IA_PROVEEDOR` o poner `IA_PROVEEDOR=gemini` | Vuelve a usar solo Gemini. |

## Problemas comunes

| Mensaje | Qué hacer |
|---|---|
| "No se pudo conectar con el modelo local…" | Laptop apagada, en otra red, Ollama cerrado, o falta el paso 3. |
| "El modelo … no está descargado" | Ejecuta `ollama pull <modelo>` en la laptop. |
| "…tardó más de N segundos" | Usa un modelo más pequeño o sube `OLLAMA_TIEMPO_MAXIMO`. |
| "La IA no logró escribir una tarea que cumpla las reglas…" | El modelo es demasiado pequeño para seguir las reglas. Prueba uno más grande, o deja que el respaldo use Gemini. |

## Notas

- El comando `generar_pistas` manda imágenes de las preguntas. Con el modelo local solo funciona si el modelo **tiene visión**; si no, usa Gemini para ese comando.
- La voz del pollito no depende de este modelo: se configura aparte con `VOZ_PROVEEDOR`.
- Código relacionado: `aprendizaje/services/ia.py` (elige el proveedor y el respaldo) y `aprendizaje/services/ia_local.py` (cliente de Ollama).
