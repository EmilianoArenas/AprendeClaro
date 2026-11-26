

/*
 * Acceso oculto a la zona del tutor.
 * Mantener presionado "AprendeClaro" durante 2 segundos.
 */
(function () {
    'use strict';

    const DURACION_MS = 2000;
    const TOLERANCIA_PX = 12;

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-tutor]').forEach(function (marca) {
            let temporizador = null;
            let inicioX = 0;
            let inicioY = 0;
            let pulsacionLarga = false;

            function cancelar() {
                clearTimeout(temporizador);
                temporizador = null;
                marca.classList.remove('marca--presionando');
            }

            marca.addEventListener('pointerdown', function (evento) {
                if (evento.button !== undefined && evento.button > 0) {
                    return;
                }

                pulsacionLarga = false;
                inicioX = evento.clientX;
                inicioY = evento.clientY;

                cancelar();
                marca.classList.add('marca--presionando');

                temporizador = setTimeout(function () {
                    pulsacionLarga = true;
                    cancelar();

                    if (navigator.vibrate) {
                        navigator.vibrate(80);
                    }

                    window.location.assign(
                        marca.getAttribute('data-tutor')
                    );
                }, DURACION_MS);
            });

            marca.addEventListener('pointermove', function (evento) {
                if (
                    temporizador &&
                    (
                        Math.abs(evento.clientX - inicioX) > TOLERANCIA_PX ||
                        Math.abs(evento.clientY - inicioY) > TOLERANCIA_PX
                    )
                ) {
                    cancelar();
                }
            });

            ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (tipo) {
                marca.addEventListener(tipo, cancelar);
            });

            marca.addEventListener('click', function (evento) {
                if (pulsacionLarga) {
                    evento.preventDefault();
                    evento.stopPropagation();
                    pulsacionLarga = false;
                }
            });

            marca.addEventListener('contextmenu', function (evento) {
                evento.preventDefault();
            });
        });
    });
})();
