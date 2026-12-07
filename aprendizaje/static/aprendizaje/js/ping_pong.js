document.addEventListener('DOMContentLoaded', () => {

    // ELEMENTOS DEL DOM
    const modal = document.getElementById('modal-ping-pong');
    const canvas = document.getElementById('pong');

    if (!modal || !canvas) return;

    const ctx = canvas.getContext('2d');

    const marcadorJugador = document.getElementById('puntos-jugador');
    const marcadorComputadora = document.getElementById('puntos-computadora');

    const mensajeFinal = document.getElementById('mensaje-final');
    const resultadoFinal = document.getElementById('resultado-final');
    const mensajeRecompensa = document.getElementById('mensaje-recompensa');

    const botonCerrar = document.getElementById('cerrar-ping-pong');
    const botonPausar = document.getElementById('pausar-ping-pong');
    const botonVolver = document.getElementById('volver-juegos');

    const csrfToken = document.querySelector(
        '#csrf-form [name=csrfmiddlewaretoken]'
    ).value;

    const partidasDisponibles = document.getElementById(
        'partidas-ping-pong'
    );

    // CONFIGURACIÓN

    const ANCHO = canvas.width;
    const ALTO = canvas.height;
    const PUNTOS_PARA_GANAR = 3;

    const paleta = {
        ancho: 14,
        alto: 90,
        velocidad: 10
    };

    let jugador;
    let computadora;
    let pelota;
    // Inteligencia artificial de la computadora
    let objetivoComputadora = ALTO / 2;
    let contadorReaccion = 0;

    let juegoActivo = false;
    let enPausa = false;
    let partidaFinalizada = false;
    let finalEnviado = false;
    let animacionId = null;

    const teclas = {
        arriba: false,
        abajo: false
    };

    // INICIALIZAR PARTIDA

    function iniciarJuego() {
        if (typeof window.detenerAudioPollito === 'function') {
            window.detenerAudioPollito();
        }

        jugador = {
            x: 25,
            y: ALTO / 2 - paleta.alto / 2,
            puntos: 0
        };

        computadora = {
            x: ANCHO - 25 - paleta.ancho,
            y: ALTO / 2 - paleta.alto / 2,
            puntos: 0
        };

        pelota = {
            x: ANCHO / 2,
            y: ALTO / 2,
            radio: 10,
            velocidadX: 7,
            velocidadY: 7
        };

        objetivoComputadora = ALTO / 2;
        contadorReaccion = 0;
        
        marcadorJugador.textContent = '0';
        marcadorComputadora.textContent = '0';

        mensajeFinal.hidden = true;
        botonCerrar.hidden = false;
        if (botonPausar) {
            botonPausar.hidden = false;
            botonPausar.textContent = '⏸ Pausar';
            botonPausar.setAttribute('aria-pressed', 'false');
        }

        juegoActivo = true;
        enPausa = false;
        partidaFinalizada = false;
        finalEnviado = false;

        teclas.arriba = false;
        teclas.abajo = false;

        dibujar();

        cancelarAnimacion();
        animacionId = requestAnimationFrame(bucleJuego);
    }

    // DIBUJAR TABLERO
    function dibujarTablero() {

        ctx.fillStyle = '#09092f';
        ctx.fillRect(0, 0, ANCHO, ALTO);

        // Línea central
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 3;
        ctx.setLineDash([12, 12]);

        ctx.beginPath();
        ctx.moveTo(ANCHO / 2, 0);
        ctx.lineTo(ANCHO / 2, ALTO);
        ctx.stroke();

        ctx.setLineDash([]);
    }

    // DIBUJAR PALETAS
    function dibujarPaleta(x, y) {

        ctx.fillStyle = '#ffffff';

        ctx.fillRect(
            x,
            y,
            paleta.ancho,
            paleta.alto
        );
    }

  
    // DIBUJAR PELOTA
    function dibujarPelota() {

        ctx.beginPath();

        ctx.arc(
            pelota.x,
            pelota.y,
            pelota.radio,
            0,
            Math.PI * 2
        );

        ctx.fillStyle = '#facc15';
        ctx.fill();

        ctx.closePath();
    }

    // DIBUJAR TODO

    function dibujar() {

        dibujarTablero();

        dibujarPaleta(
            jugador.x,
            jugador.y
        );

        dibujarPaleta(
            computadora.x,
            computadora.y
        );

        dibujarPelota();
    }

    // CONTROLES DEL JUGADOR
    function moverJugador() {

        if (teclas.arriba) {
            jugador.y -= paleta.velocidad;
        }

        if (teclas.abajo) {
            jugador.y += paleta.velocidad;
        }

        jugador.y = Math.max(
            0,
            Math.min(
                ALTO - paleta.alto,
                jugador.y
            )
        );
    }

    // MOVIMIENTO DE COMPUTADORA

    
function moverComputadora() {

    const centro =computadora.y + paleta.alto / 2;

    const velocidadComputadora = 3;//-----------------

    // La computadora tarda en actualizar su objetivo.
    contadorReaccion++;

    if (contadorReaccion >= 13) {//----------

        contadorReaccion = 0;

        if (pelota.velocidadX > 0) {

            // La computadora intenta anticipar la pelota,
            // pero a veces calcula mal su trayectoria.
            const error = Math.random() * 160 - 80;//------

            objetivoComputadora = pelota.y + error;

        } else {

            // Cuando la pelota se aleja,
            // regresa hacia el centro.
            objetivoComputadora = ALTO / 2;
        }
    }

    // Moverse hacia el objetivo.
    if (centro < objetivoComputadora -9) {//.-----

        computadora.y += velocidadComputadora;

    } else if (centro > objetivoComputadora + 9) {//------

        computadora.y -= velocidadComputadora;
    }

    // Evitar que salga del tablero.
    computadora.y = Math.max(
        0,
        Math.min(
            ALTO - paleta.alto,
            computadora.y
        )
    );
}


    // REINICIAR PELOTA

    function reiniciarPelota(direccion) {

        pelota.x = ANCHO / 2;
        pelota.y = ALTO / 2;

        pelota.velocidadX = 7 * direccion;
        pelota.velocidadY = (Math.random() > 0.5 ? 1 : -1) * (3 + Math.random() * 2);
    }

    // COLISIONES
    function comprobarColision() {

        // Pared superior e inferior
        if (pelota.y - pelota.radio <= 0) {
            pelota.y = pelota.radio;
            pelota.velocidadY = Math.abs(pelota.velocidadY);
        } else if (pelota.y + pelota.radio >= ALTO) {
            pelota.y = ALTO - pelota.radio;
            pelota.velocidadY = -Math.abs(pelota.velocidadY);
        }

        // Paleta del jugador
        if (
            pelota.velocidadX < 0 &&
            pelota.x - pelota.radio <= jugador.x + paleta.ancho &&
            pelota.x > jugador.x &&
            pelota.y + pelota.radio >= jugador.y &&
            pelota.y - pelota.radio <= jugador.y + paleta.alto
        ) {
            pelota.velocidadX = -Math.sign(pelota.velocidadX) *Math.min(Math.abs(pelota.velocidadX) * 1.05, 8);
        }

        // Paleta de la computadora
        if (
            pelota.velocidadX > 0 &&
            pelota.x + pelota.radio >= computadora.x &&
            pelota.x < computadora.x + paleta.ancho &&
            pelota.y + pelota.radio >= computadora.y &&
            pelota.y - pelota.radio <= computadora.y + paleta.alto
        ) {
            pelota.velocidadX = -Math.sign(pelota.velocidadX) *Math.min(Math.abs(pelota.velocidadX) * 1.05, 8);
        }
    }

    // ACTUALIZAR MARCADOR
    function actualizarMarcador() {

        marcadorJugador.textContent = jugador.puntos;
        marcadorComputadora.textContent = computadora.puntos;
    }

    // COMPROBAR PUNTOS
    function comprobarPunto() {

        // Punto para la computadora
        if (pelota.x < 0) {

            computadora.puntos++;

            actualizarMarcador();

            if (computadora.puntos >= PUNTOS_PARA_GANAR) {
                finalizarJuego(false);
                return;
            }

            reiniciarPelota(1);
        }

        // Punto para el jugador
        if (pelota.x > ANCHO) {

            jugador.puntos++;

            actualizarMarcador();

            if (jugador.puntos >= PUNTOS_PARA_GANAR) {
                finalizarJuego(true);
                return;
            }

            reiniciarPelota(-1);
        }
    }

    // ACTUALIZAR JUEGO

    function actualizar() {

        if (!juegoActivo || enPausa) return;

        moverJugador();
        moverComputadora();

        pelota.x += pelota.velocidadX;
        pelota.y += pelota.velocidadY;

        comprobarColision();
        comprobarPunto();
    }
    // BUCLE PRINCIPAL

    function bucleJuego() {

        actualizar();
        dibujar();

        if (juegoActivo) {
            animacionId = requestAnimationFrame(bucleJuego);
        }
    }

    function cancelarAnimacion() {

        if (animacionId !== null) {
            cancelAnimationFrame(animacionId);
            animacionId = null;
        }
    }

    // FINALIZAR PARTIDA

    async function finalizarJuego(ganoJugador) {

        if (finalEnviado) return;

        finalEnviado = true;
        partidaFinalizada = true;
        juegoActivo = false;

        cancelarAnimacion();

        botonCerrar.hidden = true;
        if (botonPausar) {
            botonPausar.hidden = true;
        }

        resultadoFinal.textContent = ganoJugador
            ? '🎉 ¡Ganaste!'
            : '💛 ¡Buen intento!';

        mensajeFinal.hidden = false;

        mensajeRecompensa.textContent =
            'Registrando tu partida...';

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

            mensajeRecompensa.textContent =
                `Te quedan ${datos.partidas_restantes} partidas de Ping Pong.`;

        } catch (error) {

            mensajeRecompensa.textContent =
                'No pudimos confirmar el registro de la partida.';

            console.error(error);
        }
    }

    // CERRAR MODAL

    function cerrarModal() {
        if (typeof window.detenerAudioPollito === 'function') {
            window.detenerAudioPollito();
        }

        juegoActivo = false;
        cancelarAnimacion();

        teclas.arriba = false;
        teclas.abajo = false;

        modal.hidden = true;

        /*
         * Cerrar antes de llegar a 3 puntos
         * no consume una partida.
         */
        if (!partidaFinalizada) {
            window.location.href = window.location.pathname;
        }
    }

    // EVENTOS DEL TECLADO

    function alternarPausa() {
        if (!juegoActivo || partidaFinalizada) return;
        enPausa = !enPausa;
        if (botonPausar) {
            botonPausar.textContent = enPausa ? '▶ Seguir' : '⏸ Pausar';
            botonPausar.setAttribute('aria-pressed', enPausa ? 'true' : 'false');
        }
    }

    document.addEventListener('keydown', (event) => {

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

        if (event.key === 'ArrowUp') {
            teclas.arriba = true;
            event.preventDefault();
        }

        if (event.key === 'ArrowDown') {
            teclas.abajo = true;
            event.preventDefault();
        }
    });

    document.addEventListener('keyup', (event) => {

        if (event.key === 'ArrowUp') {
            teclas.arriba = false;
        }

        if (event.key === 'ArrowDown') {
            teclas.abajo = false;
        }
    });
    // CONTROLES TÁCTILES / ARRASTRE EN CELULAR
    function moverConPuntero(clienteY) {
        if (modal.hidden || !juegoActivo || !jugador) return;
        const rect = canvas.getBoundingClientRect();
        if (!rect.height) return;
        const escalaY = ALTO / rect.height;
        const posicionY = (clienteY - rect.top) * escalaY - paleta.alto / 2;
        jugador.y = Math.max(0, Math.min(ALTO - paleta.alto, posicionY));
    }

    canvas.addEventListener('touchmove', (event) => {
        if (modal.hidden || !juegoActivo) return;
        if (event.touches.length > 0) {
            event.preventDefault();
            moverConPuntero(event.touches[0].clientY);
        }
    }, { passive: false });

    canvas.addEventListener('touchstart', (event) => {
        if (modal.hidden || !juegoActivo) return;
        if (event.touches.length > 0) {
            moverConPuntero(event.touches[0].clientY);
        }
    }, { passive: true });

    // BOTONES DEL MODAL

    botonCerrar.addEventListener('click', cerrarModal);

    if (botonPausar) {
        botonPausar.addEventListener('click', alternarPausa);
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
