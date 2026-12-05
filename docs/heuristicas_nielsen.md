# Las 10 Heurísticas de Jakob Nielsen Adaptadas a una Niña de 6 Años (1.º de Primaria y TDAH)

En **AprendeClaro**, las 10 heurísticas de Jakob Nielsen se adaptaron siguiendo principios de **Interacción Niño-Computadora (CCI)** para una niña de **6 años en etapa de lectoescritura emergente con TDAH**:
- **Voz y pictogramas antes que lectura:** No se espera que la niña lea párrafos ni instrucciones complejas; todo usa dibujos grandes, de 2 a 3 palabras máximo y lectura automática o al toque con la voz del Pollito (`🔊`).
- **Áreas táctiles amplias (Ley de Fitts infantil):** Botones grandes, separados y con relieve táctil para motricidad fina en desarrollo en celular.
- **Separación con la Zona del Tutor:** Las pantallas del tutor conservan información estructurada para el adulto, mientras que las de la niña son 100 % visuales, habladas y libres de ruido.

---

## 1. Visibilidad del estado del sistema (contable con la vista, no con texto)
- **Pasitos visuales en preguntas (`pregunta.html`):** En vez de texto abstracto, la barra superior muestra circulitos contables que se transforman en estrellas verdes (`★`) al avanzar y muestran al Pollito (`🐣`) en el paso actual, más la insignia corta `🔄 ¡Repaso!`.
- **Camino contable de 8 estrellas en Juegos (`juegos.html`):** Hilera de **8 estrellas grandes (`★ ★ ★ ☆ ☆ ☆ ☆ ☆ ➔ 🎁`)** que la niña puede contar con su dedo y tocar para que el Pollito le diga cuántas lleva y cuántas le faltan.
- **Fichas visuales de logro (`niveles.html`, `base.html`):** Insignias cortas con iconos (`⭐`, `🏁`, `🎁`) y animación de pulso cuando el Pollito está hablando.

---

## 2. Relación entre el sistema y el mundo real infantil
- **Metáforas concretas de 6 años:**
  - Candados y huevitos que responden con voz cuando la niña los toca (`🔒 "¡Candadito cerrado! Primero termina el nivel anterior"` y `🥚 "¡Este huevito todavía se está preparando!"` en `niveles.html`).
  - Guardar tareas terminadas con **`📥 Guardar`** y **`↩️ Regresar`** en `materias.html` (metáfora física de guardar en su mochila, en lugar de *"Ocultar"* / *"Deshacer"*).
  - Marcador `👧 Tú` vs `🤖 Robot` en *Ping Pong* y `🍎` manzanas en *Viborita*.
- **Controles táctiles naturales en celular:** Cruceta direccional extragrande (`74 × 64 px`) y deslizamiento con el dedo en *Viborita* y *Ping Pong*.

---

## 3. Control y libertad del usuario (salidas habladas y sin frustración)
- **Pausa hablada al tocar `✕` (`pregunta.html`):** Se abre `¿Descansamos?` mientras el Pollito pregunta en voz alta *"¿Quieres seguir jugando o descansar un ratito?"*, con botones grandes `▶ ¡Seguir jugando!`, `🏠 Salir` (guardando su avance) y `🔄 Empezar otra vez`.
- **Regresar tarea guardada (`base.html`, `views.py`):** Aviso corto `📥 ¡Tarea guardada!` con botón grande `↩️ Regresar`.
- **Control inmediato del sonido (`pollito.js`):** Tocar cualquier bocina activa detiene al Pollito al instante, además del botón global `🔊 / 🔇` y el botón `⏸ Pausa` en los minijuegos.

---

## 4. Consistencia y estándares adaptados a la edad
- **Tipografía escolar legible (`Andika`):** Letra redondeada de un solo piso (`a`, `g` manuscritas como las aprende a trazar en 1.º de primaria).
- **Código de colores constante:** Verde para avanzar/jugar (`▶ ¡Jugar!`, `Continuar ➜`), azul para confirmar (`✓ ¡Listo!`), dorado para premios/estrellas (`⭐`) y acceso adulto `⚙ Tutor` discreto para no competir con los botones infantiles.

---

## 5. Prevención de errores sin regaños ni callejones sin salida
- **Botón `✓ ¡Listo!` guiado (`pregunta.html`):** Permanece inactivo hasta que elige una opción, escribe un número o toca las 3 imágenes, mostrando una guía mínima con icono (`👆 Elige una respuesta`, `🔢 Toca un número`, `👆 Toca 1, 2 y 3`) y evitando envíos vacíos o dobles toques.
- **Acción positiva cuando faltan estrellas (`juegos.html`):** Si aún tiene `0` partidas, en vez de un botón gris muerto que frustra al tocarlo, aparece un botón dorado **`⭐ ¡Ganar estrellas!`** que la lleva directo a practicar materias.
- **Candados validados y confirmaciones para el tutor:** Niveles bloqueados protegidos en interfaz y servidor; confirmaciones preventivas y contador de caracteres en la Zona del Tutor.

---

## 6. Reconocimiento antes que recuerdo (apoyo directo al TDAH)
- **Todo se puede escuchar (`🔊`):** Preguntas, opciones, instrucciones de ordenar, candados, estrellas de premio y tarjetas de ayuda tienen lectura por voz al tocarlos.
- **Fichas visuales de intentos numéricos (`pregunta.html`):** Si escribe un número incorrecto, aparece como ficha visual (`🤔 Ya probaste:` `[ 9 ]`) para que no repita el mismo intento por olvido; en la explicación, el teclado numérico ilumina el dígito correcto.
- **Escucha previa en pronunciación:** Botón grande `🔊 Escuchar` al lado de la palabra antes de tocar `🎙️ ¡Hablar!`.

---

## 7. Flexibilidad y eficiencia de uso
- **Múltiples formas de responder para la niña:** Tocar cualquier parte de la tarjeta de opción, usar el teclado numérico gigante en pantalla, hablar por micrófono o escribir, y usar cruceta o deslizar el dedo en los juegos.
- **Aceleradores para acompañamiento adulto:** Atajos `1`–`4`, `R`, `Espacio`/`P`, `Escape` y filtros rápidos de un clic por estado en `tutor_panel.html` y por materia en `historial.html`.

---

## 8. Diseño estético y minimalista (cero sobrecarga para TDAH)
- **Modo enfoque durante las preguntas (`modo-juego`):** Oculta menú lateral, estrellas globales y botón del tutor mientras responde para centrar toda la atención en una sola actividad.
- **Cero párrafos en pantallas infantiles:** Se reemplazaron explicaciones extensas por iconos grandes y frases de 2 a 4 palabras en inicio, niveles, preguntas, historial, juegos y errores.

---

## 9. Reconocer, diagnosticar y recuperarse de errores con cariño
- **Pistas afectivas del Pollito:** Nunca usa palabras negativas; al primer fallo orienta y descarta la opción elegida, al segundo enseña la respuesta y la agenda para repaso.
- **Respaldo simple si falla el micrófono (`pregunta.html`):** Mensajes cortos (`👂 ¡Intenta otra vez!`) y botón `⌨️ Escribir` para que nunca se quede atrapada si el navegador bloquea el micrófono.
- **Pantallas `error.html`, `404.html` y `500.html`:** El Pollito explica con calma en una frase corta y ofrece botones grandes `⬅ Regresar` o `🏠 Ir a mis materias`.

---

## 10. Ayuda y documentación pictográfica y hablada
- **Ayuda `❓ ¿Cómo jugamos?` (`base.html`):** Al abrirla en modo niña, **el Pollito empieza a explicarla automáticamente con su voz** y muestra **4 tarjetas grandes con dibujos** (`📚 👆 1. Toca un tema`, `🐣 🔊 2. Escúchame`, `💡 💛 3. Te doy pistas`, `⭐ 🎮 4. ¡Gana juegos!`) que hablan al tocarlas.
- **Guía del tutor contextual:** En la Zona del Tutor, el mismo botón `❓` muestra la guía paso a paso para adultos, complementada con el bloque desplegable en `tutor_panel.html`.
