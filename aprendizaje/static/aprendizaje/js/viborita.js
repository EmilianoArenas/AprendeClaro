
document.addEventListener('DOMContentLoaded', () => {

    // ELEMENTOS

    const modal = document.getElementById('modal-viborita');
    const canvas = document.getElementById('canvas-viborita');

    if (!modal || !canvas) return;

    const ctx = canvas.getContext('2d');

    const marcador = document.getElementById('puntos-viborita');
    const resultado = document.getElementById('resultado-viborita');
    const mensaje = document.getElementById('mensaje-viborita');
    const detalle = document.getElementById('detalle-viborita');

    const botonCerrar = document.getElementById('cerrar-viborita');
    const botonPausar = document.getElementById('pausar-viborita');
    const botonVolver = document.getElementById('volver-viborita');
    const avisoError = document.getElementById('error-viborita');
    const avisoErrorTexto = document.getElementById('error-viborita-texto');
    const botonSalirForzado = document.getElementById('salir-forzado-viborita');

    const csrfToken = document.querySelector(
        '#csrf-viborita [name=csrfmiddlewaretoken]'
    ).value;

    const partidasDisponibles = document.getElementById(
        'partidas-viborita'
    );

    // CONFIGURACIÓN DEL TABLERO
  

    const TAMANO_CELDA = 20;
    const COLUMNAS = 60;
    const FILAS = 25;

    const ANCHO = COLUMNAS * TAMANO_CELDA;
    const ALTO = FILAS * TAMANO_CELDA;

    const VELOCIDAD_JUEGO = 120;

    const DIRECCIONES = {
        arriba: { x: 0, y: -1 },
        abajo: { x: 0, y: 1 },
        izquierda: { x: -1, y: 0 },
        derecha: { x: 1, y: 0 }
    };

    const COLORES = {
        fondo: '#a0f5a0',
        cuadricula: '#8eea91',
        jugador: '#a020f0',
        enemigos: ['#00bd83', '#ff6900', '#00a5d9'],
        comida: '#ff6900',
        roca: '#666666'
    };

    // ESTADO DEL JUEGO

    let serpiente;
    let enemigos;
    let rocas;
    let manzana;

    let direccion;
    let siguienteDireccion;

    let puntuacion = 0;
    let juegoActivo = false;
    let enPausa = false;
    let partidaFinalizada = false;
    let finalEnviado = false;

    let intervalo = null;


    // FUNCIONES AUXILIARES
    function posicionIgual(a, b) {
        return a.x === b.x && a.y === b.y;
    }

    function posicionOcupada(posicion) {

        if (serpiente.some(segmento =>
            posicionIgual(segmento, posicion)
        )) {
            return true;
        }

        if (rocas.some(roca =>
            posicionIgual(roca, posicion)
        )) {
            return true;
        }

        if (enemigos.some(enemigo =>
            enemigo.cuerpo.some(segmento =>
                posicionIgual(segmento, posicion)
            )
        )) {
            return true;
        }

        return false;
    }

    function posicionAleatoria() {
        return {
            x: Math.floor(Math.random() * COLUMNAS),
            y: Math.floor(Math.random() * FILAS)
        };
    }

    function obtenerPosicionLibre() {

        let posicion;
        let intentos = 0;

        do {
            posicion = posicionAleatoria();
            intentos++;
        } while (
            posicionOcupada(posicion) &&
            intentos < 1000
        );

        return posicion;
    }

  
    // CREAR ROCAS
    function crearRocas() {

        rocas = [];

        for (let i = 0; i < 10; i++) {

            const posicion = obtenerPosicionLibre();

            rocas.push(posicion);
        }
    }


    // CREAR SERPIENTES ENEMIGAS

    function crearEnemigos() {

        const configuraciones = [
            {
                x: 45,
                y: 7,
                direccion: 'izquierda',
                color: COLORES.enemigos[0]
            },
            {
                x: 48,
                y: 18,
                direccion: 'arriba',
                color: COLORES.enemigos[1]
            },
            {
                x: 12,
                y: 5,
                direccion: 'derecha',
                color: COLORES.enemigos[2]
            }
        ];

        enemigos = configuraciones.map(configuracion => {

            const cuerpo = [];

            for (let i = 0; i < 4; i++) {

                const vector = DIRECCIONES[configuracion.direccion];

                cuerpo.push({
                    x: configuracion.x - vector.x * i,
                    y: configuracion.y - vector.y * i
                });
            }

            return {
                cuerpo,
                direccion: configuracion.direccion,
                color: configuracion.color
            };
        });
    }


    // CREAR MANZANA
    function crearManzana() {

        manzana = obtenerPosicionLibre();
    }

    // INICIAR JUEGO

    function iniciarJuego() {
        if (typeof window.detenerAudioPollito === 'function') {
            window.detenerAudioPollito();
        }

        serpiente = [
            { x: 30, y: 12 },
            { x: 29, y: 12 },
            { x: 28, y: 12 },
            { x: 27, y: 12 },
            { x: 26, y: 12 }
        ];

        rocas = [];
        enemigos = [];

        direccion = 'derecha';
        siguienteDireccion = 'derecha';

        puntuacion = 0;
        marcador.textContent = puntuacion;

        juegoActivo = true;
        enPausa = false;
        partidaFinalizada = false;
        finalEnviado = false;

        resultado.hidden = true;
        botonCerrar.hidden = false;
        if (avisoError) {
            avisoError.hidden = true;
        }
        if (botonPausar) {
            botonPausar.hidden = false;
            botonPausar.textContent = '⏸ Pausar';
            botonPausar.setAttribute('aria-pressed', 'false');
        }

        crearRocas();
        crearEnemigos();
        crearManzana();

        dibujar();

        if (intervalo !== null) {
            clearInterval(intervalo);
        }

        intervalo = setInterval(
            actualizarJuego,
            VELOCIDAD_JUEGO
        );
    }
    // DIBUJAR TABLERO
    function dibujarTablero() {

        ctx.fillStyle = COLORES.fondo;
        ctx.fillRect(0, 0, ANCHO, ALTO);

        ctx.strokeStyle = COLORES.cuadricula;
        ctx.lineWidth = 1;

        for (let x = 0; x <= ANCHO; x += TAMANO_CELDA) {

            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, ALTO);
            ctx.stroke();
        }

        for (let y = 0; y <= ALTO; y += TAMANO_CELDA) {

            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(ANCHO, y);
            ctx.stroke();
        }
    }

    // DIBUJAR SERPIENTE

    function dibujarSerpiente(cuerpo, color) {

        cuerpo.forEach(segmento => {

            const centroX =
                segmento.x * TAMANO_CELDA + TAMANO_CELDA / 2;

            const centroY =
                segmento.y * TAMANO_CELDA + TAMANO_CELDA / 2;

            ctx.beginPath();

            ctx.arc(
                centroX,
                centroY,
                TAMANO_CELDA / 2,
                0,
                Math.PI * 2
            );

            ctx.fillStyle = color;
            ctx.fill();
            ctx.closePath();
        });
    }

    // DIBUJAR ROCAS

    function dibujarRocas() {

        rocas.forEach(roca => {

            ctx.fillStyle = COLORES.roca;

            ctx.fillRect(
                roca.x * TAMANO_CELDA,
                roca.y * TAMANO_CELDA,
                TAMANO_CELDA,
                TAMANO_CELDA
            );
        });
    }

    // DIBUJAR MANZANA
    function dibujarManzana() {

        const centroX =
            manzana.x * TAMANO_CELDA + TAMANO_CELDA / 2;

        const centroY =
            manzana.y * TAMANO_CELDA + TAMANO_CELDA / 2;

        ctx.beginPath();

        ctx.arc(
            centroX,
            centroY,
            TAMANO_CELDA / 2 - 2,
            0,
            Math.PI * 2
        );

        ctx.fillStyle = COLORES.comida;
        ctx.fill();

        ctx.closePath();
    }

    // DIBUJAR TODO
    function dibujar() {

        dibujarTablero();
        dibujarRocas();

        enemigos.forEach(enemigo => {
            dibujarSerpiente(
                enemigo.cuerpo,
                enemigo.color
            );
        });

        dibujarManzana();

        dibujarSerpiente(
            serpiente,
            COLORES.jugador
        );
    }

    // CAMBIAR DIRECCIÓN
    function cambiarDireccion(nuevaDireccion) {

        const actual = DIRECCIONES[direccion];
        const nueva = DIRECCIONES[nuevaDireccion];

        // Evitar que la serpiente se mueva hacia atrás.
        if (
            actual.x + nueva.x === 0 &&
            actual.y + nueva.y === 0
        ) {
            return;
        }

        siguienteDireccion = nuevaDireccion;
    }

    function alternarPausa() {
        if (!juegoActivo || partidaFinalizada) return;
        enPausa = !enPausa;
        if (botonPausar) {
            botonPausar.textContent = enPausa ? '▶ Seguir' : '⏸ Pausar';
            botonPausar.setAttribute('aria-pressed', enPausa ? 'true' : 'false');
        }
    }

    document.addEventListener('keydown', event => {

        if (modal.hidden) return;

        if (event.key === 'Escape' && !partidaFinalizada) {
            event.preventDefault();
            cerrarModal();
            return;
        }

        if (!juegoActivo) return;

        if (event.key === ' ' || event.key === 'p' || event.key === 'P') {
            event.preventDefault();
            alternarPausa();
            return;
        }

        const teclas = {
            ArrowUp: 'arriba',
            ArrowDown: 'abajo',
            ArrowLeft: 'izquierda',
            ArrowRight: 'derecha'
        };

        const nuevaDireccion = teclas[event.key];

        if (nuevaDireccion) {
            event.preventDefault();
            if (enPausa) alternarPausa();
            cambiarDireccion(nuevaDireccion);
        }
    });

    // Controles táctiles: cruceta en pantalla y deslizamiento sobre el tablero
    document.querySelectorAll('.boton-cruceta[data-direccion]').forEach(boton => {
        boton.addEventListener('click', () => {
            if (modal.hidden || !juegoActivo) return;
            if (enPausa) alternarPausa();
            cambiarDireccion(boton.getAttribute('data-direccion'));
        });
    });

    let toqueInicioX = null;
    let toqueInicioY = null;

    canvas.addEventListener('touchstart', event => {
        if (modal.hidden || !juegoActivo || !event.touches.length) return;
        toqueInicioX = event.touches[0].clientX;
        toqueInicioY = event.touches[0].clientY;
    }, { passive: true });

    canvas.addEventListener('touchmove', event => {
        if (modal.hidden || !juegoActivo || toqueInicioX === null || !event.touches.length) return;
        const dx = event.touches[0].clientX - toqueInicioX;
        const dy = event.touches[0].clientY - toqueInicioY;
        if (Math.abs(dx) < 22 && Math.abs(dy) < 22) return;
        event.preventDefault();
        if (enPausa) alternarPausa();
        if (Math.abs(dx) > Math.abs(dy)) {
            cambiarDireccion(dx > 0 ? 'derecha' : 'izquierda');
        } else {
            cambiarDireccion(dy > 0 ? 'abajo' : 'arriba');
        }
        toqueInicioX = event.touches[0].clientX;
        toqueInicioY = event.touches[0].clientY;
    }, { passive: false });

    // MOVER JUGADOR

    function moverJugador() {

        direccion = siguienteDireccion;

        const vector = DIRECCIONES[direccion];

        const cabeza = {
            x: serpiente[0].x + vector.x,
            y: serpiente[0].y + vector.y
        };

        // Salir del tablero.
        if (
            cabeza.x < 0 ||
            cabeza.x >= COLUMNAS ||
            cabeza.y < 0 ||
            cabeza.y >= FILAS
        ) {
            finalizarJuego();
            return;
        }

        const comeManzana = posicionIgual(cabeza, manzana);

        const cuerpoARevisar = comeManzana
            ? serpiente
            : serpiente.slice(0, -1);

        // Chocar con su propio cuerpo.
        if (cuerpoARevisar.some(segmento =>
            posicionIgual(segmento, cabeza)
        )) {
            finalizarJuego();
            return;
        }

        // Chocar con una roca.
        if (rocas.some(roca =>
            posicionIgual(roca, cabeza)
        )) {
            finalizarJuego();
            return;
        }

        // Chocar con una serpiente enemiga.
        for (const enemigo of enemigos) {

            if (enemigo.cuerpo.some(segmento =>
                posicionIgual(segmento, cabeza)
            )) {
                finalizarJuego();
                return;
            }
        }

        serpiente.unshift(cabeza);

        if (comeManzana) {

            puntuacion += 10;
            marcador.textContent = puntuacion;

            crearManzana();

        } else {

            serpiente.pop();
        }
    }

    // MOVIMIENTO DE ENEMIGOS
    function moverEnemigos() {

        enemigos.forEach(enemigo => {

            const opciones = Object.keys(DIRECCIONES)
                .filter(nombre => {

                    const actual = DIRECCIONES[enemigo.direccion];
                    const nueva = DIRECCIONES[nombre];

                    return !(
                        actual.x + nueva.x === 0 &&
                        actual.y + nueva.y === 0
                    );
                })
                .sort(() => Math.random() - 0.5);

            // La serpiente puede cambiar de dirección
            // ocasionalmente.
            if (Math.random() < 0.25) {

                for (const opcion of opciones) {

                    const vector = DIRECCIONES[opcion];

                    const siguiente = {
                        x: enemigo.cuerpo[0].x + vector.x,
                        y: enemigo.cuerpo[0].y + vector.y
                    };

                    const fuera =
                        siguiente.x < 0 ||
                        siguiente.x >= COLUMNAS ||
                        siguiente.y < 0 ||
                        siguiente.y >= FILAS;

                    const chocaRoca = rocas.some(roca =>
                        posicionIgual(roca, siguiente)
                    );

                    const chocaCuerpo = enemigo.cuerpo.some(segmento =>
                        posicionIgual(segmento, siguiente)
                    );

                    if (!fuera && !chocaRoca && !chocaCuerpo) {
                        enemigo.direccion = opcion;
                        break;
                    }
                }
            }

            const vector = DIRECCIONES[enemigo.direccion];

            const cabeza = {
                x: enemigo.cuerpo[0].x + vector.x,
                y: enemigo.cuerpo[0].y + vector.y
            };

            const fuera =
                cabeza.x < 0 ||
                cabeza.x >= COLUMNAS ||
                cabeza.y < 0 ||
                cabeza.y >= FILAS;

            const chocaRoca = rocas.some(roca =>
                posicionIgual(roca, cabeza)
            );

            const chocaCuerpo = enemigo.cuerpo.some(segmento =>
                posicionIgual(segmento, cabeza)
            );

            if (fuera || chocaRoca || chocaCuerpo) {

                // Si no puede avanzar, intenta cambiar
                // de dirección en el siguiente turno.
                enemigo.direccion = opciones[0];
                return;
            }

            enemigo.cuerpo.unshift(cabeza);
            enemigo.cuerpo.pop();
        });
    }

    // ACTUALIZAR JUEGO
    function actualizarJuego() {

        if (!juegoActivo || enPausa) return;

        moverJugador();

        if (!juegoActivo) return;

        moverEnemigos();

        dibujar();
    }

    // FINALIZAR PARTIDA

    async function finalizarJuego() {

        if (finalEnviado) return;

        finalEnviado = true;
        partidaFinalizada = true;
        juegoActivo = false;

        clearInterval(intervalo);
        intervalo = null;

        botonCerrar.hidden = true;
        if (botonPausar) {
            botonPausar.hidden = true;
        }

        mensaje.textContent = '🎉 ¡Buen juego!';
        detalle.textContent =
            `🍎 ¡Ganaste ${puntuacion} puntos!`;

        resultado.hidden = false;

        try {

            const respuesta = await fetch(
                canvas.dataset.finalizar,
                {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    credentials: 'same-origin'
                }
            );

            const datos = await respuesta.json();

            if (!respuesta.ok) {
                throw new Error(
                    datos.error || 'No se pudo registrar la partida.'
                );
            }

            if (partidasDisponibles) {
                partidasDisponibles.textContent =
                    datos.partidas_restantes;
            }

            detalle.textContent =
                `Conseguiste ${puntuacion} puntos. ` +
                `Te quedan ${datos.partidas_restantes} partidas.`;

        } catch (error) {

            detalle.textContent =
                'No pudimos confirmar el registro de la partida.';

            console.error(error);
        }
    }

    // CERRAR MODAL SIN CONSUMIR PARTIDA

    async function cerrarModal() {
        if (typeof window.detenerAudioPollito === 'function') {
            window.detenerAudioPollito();
        }

        if (partidaFinalizada) {
            modal.hidden = true;
            return;
        }

        juegoActivo = false;

        clearInterval(intervalo);
        intervalo = null;

        botonCerrar.disabled = true;

        try {

            const respuesta = await fetch(
                canvas.dataset.cancelar,
                {
                    method: 'POST',
                    headers: {
                        'X-CSRFToken': csrfToken,
                        'X-Requested-With': 'XMLHttpRequest'
                    },
                    credentials: 'same-origin'
                }
            );

            if (!respuesta.ok) {
                throw new Error('No se pudo cancelar la partida.');
            }

            modal.hidden = true;
            window.location.href = window.location.pathname;

        } catch (error) {

            botonCerrar.disabled = false;
            console.error(error);

            if (avisoError && avisoErrorTexto) {
                avisoErrorTexto.textContent = 'No pudimos avisar al servidor para guardar tu partida. Prueba el botón × otra vez o sal directamente.';
                avisoError.hidden = false;
            } else {
                window.location.href = window.location.pathname;
            }
        }
    }

    // BOTONES

    botonCerrar.addEventListener('click', cerrarModal);

    if (botonPausar) {
        botonPausar.addEventListener('click', alternarPausa);
    }

    if (botonSalirForzado) {
        botonSalirForzado.addEventListener('click', () => {
            window.location.href = window.location.pathname;
        });
    }

    botonVolver.addEventListener('click', () => {
        window.location.href = window.location.pathname;
    });

    // ABRIR MODAL AUTOMÁTICAMENTE
    if (modal.dataset.abrir === 'true') {

        modal.hidden = false;

        iniciarJuego();
    }

});
