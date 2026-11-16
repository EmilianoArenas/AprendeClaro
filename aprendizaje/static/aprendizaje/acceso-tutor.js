/*
 * Acceso oculto a la zona del tutor.
 * Un toque normal en "🐣 AprendeClaro" lleva al inicio; mantenerlo
 * presionado 2 segundos abre la zona del tutor.
 */
(function () {
    'use strict';

    var DURACION_MS = 2000;
    var TOLERANCIA_PX = 12;

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-tutor]').forEach(function (marca) {
            var temporizador = null;
            var abrio = false;
            var inicioX = 0;
            var inicioY = 0;

            function cancelar() {
                clearTimeout(temporizador);
                temporizador = null;
                marca.classList.remove('marca--presionando');
            }

            marca.addEventListener('pointerdown', function (evento) {
                if (evento.button !== undefined && evento.button > 0) {
                    return;
                }
                abrio = false;
                inicioX = evento.clientX;
                inicioY = evento.clientY;
                marca.classList.add('marca--presionando');

                temporizador = setTimeout(function () {
                    abrio = true;
                    cancelar();
                    if (navigator.vibrate) {
                        navigator.vibrate(40);
                    }
                    window.location.href = marca.getAttribute('data-tutor');
                }, DURACION_MS);
            });

            marca.addEventListener('pointermove', function (evento) {
                if (
                    temporizador
                    && (Math.abs(evento.clientX - inicioX) > TOLERANCIA_PX
                        || Math.abs(evento.clientY - inicioY) > TOLERANCIA_PX)
                ) {
                    cancelar();
                }
            });

            ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (tipo) {
                marca.addEventListener(tipo, cancelar);
            });

            // Después de la pulsación larga no se sigue el enlace al inicio.
            marca.addEventListener('click', function (evento) {
                if (abrio) {
                    evento.preventDefault();
                }
            });

            // Evita el menú del navegador al mantener presionado en el celular.
            marca.addEventListener('contextmenu', function (evento) {
                evento.preventDefault();
            });
        });
    });
})();
