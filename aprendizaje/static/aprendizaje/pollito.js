(function () {
    'use strict';

    var hayVoz = 'speechSynthesis' in window;
    var ContextoAudio = window.AudioContext || window.webkitAudioContext;
    var contextoAudio = null;
    var CLAVE_SILENCIO = 'aprendeclaro_silencio';

    var EMOJIS = /[\p{Extended_Pictographic}\u{FE0F}\u{200D}\u{20E3}]/gu;

    var VERSION_VOZ = '13';
    var TIEMPO_MAXIMO_VOZ = 9000;
    var audiosPedidos = {};
    var lecturaPendiente = null;
    var silenciarLecturasHasta = 0;

    // La pronunciación (emojis, palabras en inglés, etc.) se adapta en el
    // servidor: aprendizaje/services/voz.py -> normalizar_texto().
    function limpiarTexto(texto) {
        return (texto || '')
            .replace(EMOJIS, '')
            .replace(/_+/g, ' … ')
            .replace(/\s+/g, ' ')
            .trim();
    }

    var temporizadorRespaldo = null;

    function estaSilenciado() {
        try {
            return window.localStorage.getItem(CLAVE_SILENCIO) === '1';
        } catch (error) {
            return false;
        }
    }

    function obtenerContextoAudio() {
        if (!ContextoAudio) {
            return null;
        }
        if (!contextoAudio) {
            try {
                contextoAudio = new ContextoAudio();
            } catch (error) {
                return null;
            }
        }
        if (contextoAudio.state === 'suspended') {
            contextoAudio.resume().catch(function () {});
        }
        return contextoAudio;
    }

    function tocarNotas(notas) {
        if (estaSilenciado()) {
            return;
        }

        var ctx = obtenerContextoAudio();
        if (!ctx) {
            return;
        }

        var ahora = ctx.currentTime;

        notas.forEach(function (n) {
            var osc = ctx.createOscillator();
            var ganancia = ctx.createGain();
            var inicio = ahora + (n.retraso || 0);
            var duracion = n.duracion || 0.14;
            var volumen = n.volumen || 0.12;

            osc.type = n.tipo || 'sine';
            osc.frequency.setValueAtTime(n.frecuencia, inicio);
            if (n.frecuenciaFinal) {
                osc.frequency.exponentialRampToValueAtTime(
                    n.frecuenciaFinal,
                    inicio + duracion
                );
            }

            ganancia.gain.setValueAtTime(0.001, inicio);
            ganancia.gain.linearRampToValueAtTime(volumen, inicio + 0.015);
            ganancia.gain.exponentialRampToValueAtTime(0.001, inicio + duracion);

            osc.connect(ganancia);
            ganancia.connect(ctx.destination);

            osc.start(inicio);
            osc.stop(inicio + duracion + 0.02);
        });
    }

    function sonidoPop() {
        tocarNotas([
            { frecuencia: 480, frecuenciaFinal: 640, duracion: 0.07, volumen: 0.09, tipo: 'sine' }
        ]);
    }

    function sonidoAcierto() {
        tocarNotas([
            { frecuencia: 523.25, duracion: 0.13, retraso: 0, volumen: 0.13, tipo: 'triangle' },
            { frecuencia: 659.25, duracion: 0.13, retraso: 0.1, volumen: 0.13, tipo: 'triangle' },
            { frecuencia: 783.99, duracion: 0.26, retraso: 0.2, volumen: 0.15, tipo: 'triangle' }
        ]);
    }

    function sonidoPista() {
        tocarNotas([
            { frecuencia: 349.23, duracion: 0.14, retraso: 0, volumen: 0.1, tipo: 'sine' },
            { frecuencia: 392.00, duracion: 0.2, retraso: 0.12, volumen: 0.1, tipo: 'sine' }
        ]);
    }

    function sonidoVictoria() {
        tocarNotas([
            { frecuencia: 523.25, duracion: 0.14, retraso: 0, volumen: 0.13, tipo: 'triangle' },
            { frecuencia: 659.25, duracion: 0.14, retraso: 0.11, volumen: 0.13, tipo: 'triangle' },
            { frecuencia: 783.99, duracion: 0.14, retraso: 0.22, volumen: 0.14, tipo: 'triangle' },
            { frecuencia: 1046.50, duracion: 0.35, retraso: 0.33, volumen: 0.16, tipo: 'triangle' }
        ]);
    }

    function actualizarBotonSonido() {
        var boton = document.getElementById('boton-sonido');
        if (!boton) {
            return;
        }

        var silenciado = estaSilenciado();
        boton.textContent = silenciado ? '🔇' : '🔊';
        boton.setAttribute('aria-pressed', silenciado ? 'true' : 'false');
        boton.setAttribute('title', silenciado ? 'Sonido en silencio' : 'Sonido activado');
        boton.classList.toggle('boton-sonido--silencio', silenciado);
    }

    function alternarSonido() {
        var nuevoEstado = !estaSilenciado();
        try {
            window.localStorage.setItem(CLAVE_SILENCIO, nuevoEstado ? '1' : '0');
        } catch (error) {}

        actualizarBotonSonido();

        if (nuevoEstado) {
            idEmisionActual += 1;
            detenerAudioPollito();
            marcarHablando(false);
        } else {
            sonidoPop();
        }
    }

    var VOCES_PREFERIDAS = /dalia|marina|sabina|paulina|helena|elena|monica|mónica|laura|google|natural|neural|mia|samantha|aria|jenny|zira/i;
    var VOCES_GRAVES = /raul|raúl|jorge|pablo|carlos|diego|david|mark|stefan|andres|andrés/i;

    var temporizadorRespaldo = null;
    var rafBoca = null;
    var idEmisionActual = 0;
    var fuenteAudioActual = null;
    var audioHtmlActual = null;

    function detenerAudioPollito() {
        if (fuenteAudioActual) {
            try {
                fuenteAudioActual.onended = null;
                fuenteAudioActual.stop();
            } catch (error) {}
            fuenteAudioActual = null;
        }
        if (audioHtmlActual) {
            try {
                audioHtmlActual.pause();
                audioHtmlActual.src = '';
            } catch (error) {}
            audioHtmlActual = null;
        }
        if (hayVoz) {
            window.speechSynthesis.cancel();
        }
    }

    function puntuarVoz(voz, codigo, prefijo) {
        var puntos = 0;
        var lang = (voz.lang || '').toLowerCase();
        var nombre = voz.name || '';

        if (lang === codigo.toLowerCase()) {
            puntos += 20;
        } else if (lang.indexOf(prefijo) === 0) {
            puntos += 10;
        } else {
            return -100;
        }

        if (/natural|online|neural/i.test(nombre)) {
            puntos += 12;
        }
        if (VOCES_PREFERIDAS.test(nombre)) {
            puntos += 8;
        }
        if (VOCES_GRAVES.test(nombre)) {
            puntos -= 10;
        }
        return puntos;
    }

    function obtenerVoz(idioma) {
        var voces = window.speechSynthesis.getVoices();
        if (!voces || !voces.length) {
            return null;
        }

        var codigo = idioma || 'es-MX';
        var prefijo = codigo.split('-')[0].toLowerCase();
        var mejor = null;
        var mejorPuntaje = -50;

        voces.forEach(function (v) {
            var p = puntuarVoz(v, codigo, prefijo);
            if (p > mejorPuntaje) {
                mejorPuntaje = p;
                mejor = v;
            }
        });

        return mejor;
    }

    function fijarAperturaPico(valor) {
        var textoValor = Math.max(0, Math.min(1, valor)).toFixed(2);
        document.querySelectorAll('.pollito').forEach(function (svg) {
            svg.style.setProperty('--apertura', textoValor);
        });
    }

    function construirGuionSilabas(texto, velocidad) {
        var factor = 1 / (velocidad || 0.94);
        var tokens = texto.match(/\S+/g) || [];
        var segmentos = [];
        var tiempo = 0;

        tokens.forEach(function (token) {
            var limpioToken = token.replace(/[^a-záéíóúüñ0-9]/gi, '');
            var gruposVocales = limpioToken.match(/[aeiouáéíóúü]+/gi);
            var numSilabas = gruposVocales ? gruposVocales.length : (limpioToken.length ? 1 : 0);

            for (var i = 0; i < numSilabas; i++) {
                var durSilaba = (125 + ((i % 2) * 20)) * factor;
                var picoMax = i === 0 ? 0.95 : 0.78;
                segmentos.push({
                    inicio: tiempo,
                    fin: tiempo + durSilaba * 0.68,
                    apertura: picoMax
                });
                segmentos.push({
                    inicio: tiempo + durSilaba * 0.68,
                    fin: tiempo + durSilaba,
                    apertura: 0.12
                });
                tiempo += durSilaba;
            }

            if (/[.!?…]$/.test(token)) {
                segmentos.push({ inicio: tiempo, fin: tiempo + 310 * factor, apertura: 0 });
                tiempo += 310 * factor;
            } else if (/[,;:]$/.test(token)) {
                segmentos.push({ inicio: tiempo, fin: tiempo + 190 * factor, apertura: 0 });
                tiempo += 190 * factor;
            } else {
                segmentos.push({ inicio: tiempo, fin: tiempo + 35 * factor, apertura: 0.08 });
                tiempo += 35 * factor;
            }
        });

        return { segmentos: segmentos, duracionTotal: tiempo };
    }

    function detenerBucleBoca() {
        if (rafBoca) {
            cancelAnimationFrame(rafBoca);
            rafBoca = null;
        }
        fijarAperturaPico(0);
    }

    function iniciarBucleBoca(texto, velocidad, verificarVozActiva) {
        detenerBucleBoca();

        var guion = construirGuionSilabas(texto, velocidad);
        var inicioReloj = performance.now();
        var desfaseGuion = 0;

        function paso(ahora) {
            if (verificarVozActiva && hayVoz && !window.speechSynthesis.speaking) {
                marcarHablando(false);
                return;
            }

            var transcurrido = (ahora - inicioReloj) + desfaseGuion;
            if (transcurrido > guion.duracionTotal) {
                if (!verificarVozActiva) {
                    marcarHablando(false);
                    return;
                }
                fijarAperturaPico(0);
                rafBoca = requestAnimationFrame(paso);
                return;
            }

            var apertura = 0;
            for (var i = 0; i < guion.segmentos.length; i++) {
                var seg = guion.segmentos[i];
                if (transcurrido >= seg.inicio && transcurrido <= seg.fin) {
                    var progreso = (transcurrido - seg.inicio) / Math.max(1, seg.fin - seg.inicio);
                    apertura = seg.apertura > 0.2
                        ? seg.apertura * Math.sin(progreso * Math.PI)
                        : seg.apertura;
                    break;
                }
            }

            fijarAperturaPico(apertura);
            rafBoca = requestAnimationFrame(paso);
        }

        rafBoca = requestAnimationFrame(paso);

        return function sincronizarConPalabra(indiceCaracter) {
            var subtexto = texto.slice(0, indiceCaracter);
            var previo = construirGuionSilabas(subtexto, velocidad);
            desfaseGuion = previo.duracionTotal - (performance.now() - inicioReloj);
        };
    }

    function marcarHablando(activo, origen) {
        if (temporizadorRespaldo) {
            clearTimeout(temporizadorRespaldo);
            temporizadorRespaldo = null;
        }

        if (!activo) {
            detenerBucleBoca();
        }

        document.querySelectorAll('.pollito--hablando').forEach(function (el) {
            el.classList.remove('pollito--hablando');
        });
        document.querySelectorAll('.pollito-panel--hablando').forEach(function (el) {
            el.classList.remove('pollito-panel--hablando');
        });
        document.querySelectorAll('.boton-leer--activo').forEach(function (el) {
            el.classList.remove('boton-leer--activo');
        });

        if (!activo) {
            return;
        }

        document.querySelectorAll('.pollito').forEach(function (el) {
            el.classList.add('pollito--hablando');
        });
        document.querySelectorAll('.pollito-panel').forEach(function (el) {
            el.classList.add('pollito-panel--hablando');
        });

        if (origen) {
            var boton = origen.classList.contains('boton-leer')
                ? origen
                : origen.querySelector('.boton-leer');
            if (boton) {
                boton.classList.add('boton-leer--activo');
            }
        }
    }

    function iniciarBucleAnalizador(analizador, miEmision) {
        detenerBucleBoca();
        var muestras = new Uint8Array(analizador.fftSize);
        var suavizado = 0;

        function paso() {
            if (miEmision !== idEmisionActual) {
                return;
            }
            analizador.getByteTimeDomainData(muestras);
            var suma = 0;
            for (var i = 0; i < muestras.length; i++) {
                var normalizado = (muestras[i] - 128) / 128;
                suma += normalizado * normalizado;
            }
            var rms = Math.sqrt(suma / muestras.length);
            var objetivo = rms > 0.018 ? Math.min(1, rms * 5.2) : 0;
            suavizado = suavizado * 0.45 + objetivo * 0.55;

            fijarAperturaPico(suavizado);
            rafBoca = requestAnimationFrame(paso);
        }

        rafBoca = requestAnimationFrame(paso);
    }

    function hablarConNavegador(limpio, origen, miEmision, velocidad, idioma) {
        if (!hayVoz) {
            marcarHablando(true, origen);
            iniciarBucleBoca(limpio, velocidad, false);
            return;
        }

        var codigoIdioma = idioma || 'es-MX';
        var frase = new SpeechSynthesisUtterance(limpio);
        var sincronizarPalabra = null;

        frase.lang = codigoIdioma;
        frase.rate = velocidad;
        frase.pitch = 1.28;

        var voz = obtenerVoz(codigoIdioma);
        if (voz) {
            frase.voice = voz;
        }

        frase.onstart = function () {
            if (miEmision !== idEmisionActual) {
                return;
            }
            marcarHablando(true, origen);
            sincronizarPalabra = iniciarBucleBoca(limpio, velocidad, true);
        };

        frase.onboundary = function (evento) {
            if (
                miEmision === idEmisionActual
                && sincronizarPalabra
                && evento.name === 'word'
                && typeof evento.charIndex === 'number'
            ) {
                sincronizarPalabra(evento.charIndex);
            }
        };

        frase.onend = function () {
            if (miEmision === idEmisionActual) {
                marcarHablando(false);
            }
        };

        frase.onerror = function () {
            if (miEmision === idEmisionActual) {
                marcarHablando(false);
            }
        };

        window.speechSynthesis.speak(frase);
    }

    function puedeSonarSinToque() {
        var activacion = navigator.userActivation;
        return !activacion || activacion.hasBeenActive;
    }

    function pedirAudio(texto, idioma) {
        var codigoIdioma = idioma || 'es-MX';
        var clavePedido = codigoIdioma + '|' + texto;
        if (audiosPedidos[clavePedido]) {
            return audiosPedidos[clavePedido];
        }

        var controlador = window.AbortController ? new AbortController() : null;
        var temporizador = setTimeout(function () {
            if (controlador) {
                controlador.abort();
            }
        }, TIEMPO_MAXIMO_VOZ);

        var url = '/voz/?v=' + VERSION_VOZ + '&texto=' + encodeURIComponent(texto);
        if (codigoIdioma && codigoIdioma !== 'es-MX') {
            url += '&idioma=' + encodeURIComponent(codigoIdioma);
        }

        var promesa = fetch(
            url,
            controlador ? { signal: controlador.signal } : undefined
        )
            .then(function (resp) {
                var leido = resp.headers.get('X-Texto-Leido');
                leido = leido ? decodeURIComponent(leido) : null;
                if (!resp.ok || resp.status === 204) {
                    return { buffer: null, leido: leido };
                }
                return resp.arrayBuffer().then(function (buffer) {
                    return { buffer: buffer, leido: leido };
                });
            })
            .catch(function () {
                return { buffer: null, leido: null };
            })
            .then(function (resultado) {
                clearTimeout(temporizador);
                if (!resultado.buffer) {
                    delete audiosPedidos[clavePedido];
                }
                return resultado;
            });

        audiosPedidos[clavePedido] = promesa;
        return promesa;
    }

    function prepararContexto() {
        var ctx = obtenerContextoAudio();
        if (!ctx || ctx.state === 'running') {
            return Promise.resolve(ctx);
        }
        // En celulares resume() puede quedarse esperando hasta que el niño
        // toque la pantalla; no lo esperamos más de 300 ms.
        return Promise.race([
            ctx.resume().then(function () { return ctx; }, function () { return ctx; }),
            new Promise(function (resolver) {
                setTimeout(function () { resolver(ctx); }, 300);
            })
        ]);
    }

    function reproducirConWebAudio(ctx, buffer, origen, miEmision) {
        return ctx.decodeAudioData(buffer.slice(0)).then(function (audioBuffer) {
            if (miEmision !== idEmisionActual) {
                return true;
            }

            var fuente = ctx.createBufferSource();
            var analizador = ctx.createAnalyser();

            fuente.buffer = audioBuffer;
            analizador.fftSize = 256;

            fuente.connect(analizador);
            analizador.connect(ctx.destination);

            fuenteAudioActual = fuente;
            marcarHablando(true, origen);
            iniciarBucleAnalizador(analizador, miEmision);

            fuente.onended = function () {
                if (miEmision === idEmisionActual) {
                    fuenteAudioActual = null;
                    marcarHablando(false);
                }
            };

            fuente.start(0);
            return true;
        });
    }

    function reproducirConElemento(buffer, leido, origen, miEmision) {
        var cabecera = buffer.byteLength >= 4 ? new Uint8Array(buffer, 0, 4) : [];
        var esWav = cabecera[0] === 82 && cabecera[1] === 73 && cabecera[2] === 70 && cabecera[3] === 70;
        var urlBlob = URL.createObjectURL(
            new Blob([buffer], { type: esWav ? 'audio/wav' : 'audio/mpeg' })
        );
        var audio = new Audio(urlBlob);
        audioHtmlActual = audio;

        function terminar() {
            URL.revokeObjectURL(urlBlob);
            if (miEmision === idEmisionActual) {
                audioHtmlActual = null;
                marcarHablando(false);
            }
        }

        audio.onplay = function () {
            if (miEmision === idEmisionActual) {
                marcarHablando(true, origen);
                iniciarBucleBoca(leido, 1.0, false);
            }
        };
        audio.onended = terminar;
        audio.onerror = terminar;

        var intento = audio.play();
        if (!intento || typeof intento.then !== 'function') {
            return Promise.resolve(true);
        }
        return intento.then(
            function () { return true; },
            function () { terminar(); return false; }
        );
    }

    function reproducirAudio(buffer, leido, origen, miEmision) {
        return prepararContexto().then(function (ctx) {
            if (miEmision !== idEmisionActual) {
                return true;
            }
            if (ctx && ctx.state === 'running') {
                return reproducirConWebAudio(ctx, buffer, origen, miEmision)
                    .catch(function () {
                        return reproducirConElemento(buffer, leido, origen, miEmision);
                    });
            }
            return reproducirConElemento(buffer, leido, origen, miEmision);
        });
    }

    // Si el celular no deja sonar el audio sin un toque, el pollito avisa
    // y habla en cuanto el niño toque la pantalla.
    function marcarPendiente(texto, origen, idioma) {
        lecturaPendiente = { texto: texto, origen: origen, idioma: idioma };
        document.querySelectorAll('.pollito-panel').forEach(function (el) {
            el.classList.add('pollito-panel--toca');
        });
    }

    function quitarPendiente() {
        lecturaPendiente = null;
        document.querySelectorAll('.pollito-panel--toca').forEach(function (el) {
            el.classList.remove('pollito-panel--toca');
        });
    }

    function leer(texto, origen, idioma) {
        var limpio = limpiarTexto(texto);
        if (!limpio) {
            return;
        }

        idEmisionActual += 1;
        var miEmision = idEmisionActual;
        var velocidad = 0.94;

        detenerAudioPollito();
        marcarHablando(false);
        quitarPendiente();

        if (estaSilenciado()) {
            marcarHablando(true, origen);
            iniciarBucleBoca(limpio, velocidad, false);
            return;
        }

        pedirAudio(texto, idioma).then(function (resultado) {
            if (miEmision !== idEmisionActual) {
                return;
            }

            var leido = resultado.leido || limpio;

            if (resultado.buffer) {
                return reproducirAudio(resultado.buffer, leido, origen, miEmision)
                    .then(function (sono) {
                        if (!sono && miEmision === idEmisionActual) {
                            marcarPendiente(texto, origen, idioma);
                        }
                    });
            }

            // Sin audio del servidor: voz del navegador como respaldo.
            if (!puedeSonarSinToque()) {
                marcarPendiente(texto, origen, idioma);
                return;
            }
            hablarConNavegador(leido, origen, miEmision, velocidad, idioma);
        });
    }

    function animarGesto(clase) {
        document.querySelectorAll('.pollito').forEach(function (svg) {
            svg.classList.remove('pollito--brinco', 'pollito--atento');
            void svg.offsetWidth;
            svg.classList.add(clase);

            setTimeout(function () {
                svg.classList.remove(clase);
            }, 600);
        });
    }

    function actualizarGuiaTeclado() {
        var teclado = document.querySelector('.teclado-numerico[data-guia]');
        var campo = document.getElementById('respuesta');
        if (!teclado || !campo) {
            return;
        }

        var guia = (teclado.getAttribute('data-guia') || '').trim();
        var actual = (campo.value || '').trim();

        teclado.querySelectorAll('.tecla--resaltada').forEach(function (t) {
            t.classList.remove('tecla--resaltada');
        });

        if (!guia || actual === guia) {
            return;
        }

        if (guia.indexOf(actual) === 0) {
            var siguienteDigito = guia.charAt(actual.length);
            var botonDigito = teclado.querySelector('[data-digito="' + siguienteDigito + '"]');
            if (botonDigito) {
                botonDigito.classList.add('tecla--resaltada');
            }
        } else {
            var botonBorrar = teclado.querySelector('[data-accion="borrar"]');
            if (botonBorrar) {
                botonBorrar.classList.add('tecla--resaltada');
            }
        }
    }

    function desbloquearAudio() {
        var ctx = obtenerContextoAudio();
        if (!ctx) {
            return;
        }
        // Un sonido vacío dentro del toque desbloquea el audio en iPhone/iPad.
        try {
            var fuente = ctx.createBufferSource();
            fuente.buffer = ctx.createBuffer(1, 1, 22050);
            fuente.connect(ctx.destination);
            fuente.start(0);
        } catch (error) {}
    }

    ['pointerdown', 'touchend', 'keydown'].forEach(function (tipo) {
        document.addEventListener(tipo, desbloquearAudio, { passive: true, capture: true });
    });

    document.addEventListener('click', function (evento) {
        var botonSonido = evento.target.closest('#boton-sonido');
        if (botonSonido) {
            alternarSonido();
            return;
        }

        // Primer toque con el audio bloqueado: se escucha primero lo que el
        // pollito no pudo decir (normalmente la pregunta). La tecla igual
        // escribe y la opción igual se marca, pero sin leerlas encima.
        var atendioPendiente = false;
        if (lecturaPendiente && !evento.target.closest('a, [type="submit"]')) {
            leer(lecturaPendiente.texto, lecturaPendiente.origen, lecturaPendiente.idioma);
            silenciarLecturasHasta = Date.now() + 500;
            atendioPendiente = true;
        }

        var tecla = evento.target.closest('.tecla');
        if (tecla) {
            var campo = document.getElementById('respuesta');
            if (!campo) {
                return;
            }

            var actual = (campo.value || '').trim();
            var digito = tecla.getAttribute('data-digito');
            var accion = tecla.getAttribute('data-accion');

            if (digito !== null && actual.length < 3) {
                campo.value = actual === '0' ? digito : actual + digito;
            } else if (accion === 'borrar') {
                campo.value = actual.slice(0, -1);
            }

            sonidoPop();
            animarGesto('pollito--atento');
            actualizarGuiaTeclado();

            if (campo.value && !atendioPendiente) {
                leer(campo.value, tecla, 'es-MX');
            }
            return;
        }

        if (atendioPendiente) {
            return;
        }

        var elemento = evento.target.closest('[data-leer]');

        if (elemento) {
            if (elemento.classList.contains('boton-leer--opcion')) {
                evento.preventDefault();
                evento.stopPropagation();
            }
            var botonInterno = elemento.classList.contains('boton-leer')
                ? elemento
                : elemento.querySelector('.boton-leer');
            if (botonInterno && botonInterno.classList.contains('boton-leer--activo')) {
                idEmisionActual += 1;
                detenerAudioPollito();
                marcarHablando(false);
                return;
            }
            sonidoPop();
            animarGesto('pollito--brinco');
            leer(
                elemento.getAttribute('data-leer'),
                elemento,
                elemento.getAttribute('data-idioma')
            );
            return;
        }

        if (evento.target.tagName === 'INPUT') {
            return;
        }

        var opcion = evento.target.closest('[data-leer-opcion]');
        if (opcion) {
            var radio = opcion.querySelector('input[type="radio"]');
            if (radio && radio.checked && !radio.disabled) {
                sonidoPop();
                animarGesto('pollito--atento');
                leer(
                    opcion.getAttribute('data-leer-opcion'),
                    opcion,
                    opcion.getAttribute('data-idioma')
                );
            }
        }
    });

    document.addEventListener('change', function (evento) {
        if (evento.target.matches('.opcion input[type="radio"]')) {
            sonidoPop();
            animarGesto('pollito--atento');
            var opcion = evento.target.closest('[data-leer-opcion]');
            if (opcion && Date.now() >= silenciarLecturasHasta) {
                leer(
                    opcion.getAttribute('data-leer-opcion'),
                    opcion,
                    opcion.getAttribute('data-idioma')
                );
            }
        }
    });

    document.addEventListener('input', function (evento) {
        if (evento.target.matches('.respuesta-escrita')) {
            animarGesto('pollito--atento');
            actualizarGuiaTeclado();
            if (evento.target.value && Date.now() >= silenciarLecturasHasta) {
                leer(evento.target.value, evento.target, 'es-MX');
            }
        }
    });

    document.addEventListener('pointermove', function (evento) {
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            return;
        }
        document.querySelectorAll('.pollito').forEach(function (svg) {
            var rect = svg.getBoundingClientRect();
            if (!rect.width || !rect.height) {
                return;
            }

            var cx = rect.left + rect.width / 2;
            var cy = rect.top + rect.height * 0.42;
            var dx = (evento.clientX - cx) / Math.max(window.innerWidth * 0.4, 180);
            var dy = (evento.clientY - cy) / Math.max(window.innerHeight * 0.4, 180);

            dx = Math.max(-1, Math.min(1, dx));
            dy = Math.max(-1, Math.min(1, dy));

            svg.style.setProperty('--px', (dx * 2.2).toFixed(2) + 'px');
            svg.style.setProperty('--py', (dy * 1.8).toFixed(2) + 'px');
            svg.style.setProperty('--ry', (dx * 8).toFixed(2) + 'deg');
            svg.style.setProperty('--rx', (-dy * 6).toFixed(2) + 'deg');
        });
    });

    document.addEventListener('pointerleave', function () {
        document.querySelectorAll('.pollito').forEach(function (svg) {
            svg.style.setProperty('--px', '0px');
            svg.style.setProperty('--py', '0px');
            svg.style.setProperty('--ry', '0deg');
            svg.style.setProperty('--rx', '0deg');
        });
    });

    document.addEventListener('DOMContentLoaded', function () {
        actualizarBotonSonido();

        if (document.querySelector('.resultado')) {
            sonidoVictoria();
        } else if (document.querySelector('.pollito-panel--correcta')) {
            sonidoAcierto();
        } else if (
            document.querySelector('.pollito-panel--pista')
            || document.querySelector('.pollito-panel--explicacion')
        ) {
            sonidoPista();
        }

        if (hayVoz) {
            // Carga la lista de voces del navegador (solo para el respaldo).
            window.speechSynthesis.getVoices();
        }

        var juegoAbierto = document.querySelector(
            '.modal-juego[data-abrir="true"], .modal-juego:not([hidden])'
        );
        var automatico = !juegoAbierto && (
            document.querySelector('[data-leer][data-auto]')
            || document.querySelector('.enunciado [data-leer]')
        );

        if (automatico) {
            leer(automatico.getAttribute('data-leer'), automatico);
        }

        // Precarga lo demás (opciones, pregunta) para que suene al instante.
        setTimeout(function () {
            document.querySelectorAll('[data-leer], [data-leer-opcion]').forEach(function (el) {
                if (el.closest('[hidden]')) {
                    return;
                }
                var texto = el.getAttribute('data-leer') || el.getAttribute('data-leer-opcion');
                if (texto) {
                    pedirAudio(texto);
                }
            });
        }, 400);
    });

    function silenciarPollito() {
        idEmisionActual += 1;
        detenerAudioPollito();
        marcarHablando(false);
        quitarPendiente();
    }

    window.detenerAudioPollito = silenciarPollito;
    window.leerConPollito = leer;
})();
