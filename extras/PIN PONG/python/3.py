import pygame
import sys

# Constantes
ANCHO = 1500
ALTO = 600
BLANCO = (255, 255, 255)
NEGRO = (10, 10, 50)
ROJO = (255, 0, 0)
AZUL = (0, 0, 255)
AMARILLO = (255, 255, 0)
FPS = 70
RAQUETA_ALTURA = 80
RAQUETA_ANCHO = 10
PELOTA_RADIO = 10
VELOCIDAD_PELOTA = 8
VELOCIDAD_RAQUETA = 7
PUNTAJE_LIMITE = 3

# pygame
pygame.init()
pantalla = pygame.display.set_mode((ANCHO, ALTO))
pygame.display.set_caption("Pong Mejorado")
reloj = pygame.time.Clock()
fuente = pygame.font.Font(None, 80)
fuente_chica = pygame.font.Font(None, 40)

# Raquetas
jugador = pygame.Rect(20, ALTO//2 - RAQUETA_ALTURA//2, RAQUETA_ANCHO, RAQUETA_ALTURA)
ia = pygame.Rect(ANCHO - 30, ALTO//2 - RAQUETA_ALTURA//2, RAQUETA_ANCHO, RAQUETA_ALTURA)

# Pelota
pelota = pygame.Rect(ANCHO//2 - PELOTA_RADIO, ALTO//2 - PELOTA_RADIO, PELOTA_RADIO*2, PELOTA_RADIO*2)
pelota_dx = -VELOCIDAD_PELOTA
pelota_dy = VELOCIDAD_PELOTA

# Puntajes
puntaje_jugador = 0
puntaje_ia = 0

def mover_pelota():
    global pelota_dx, pelota_dy, puntaje_jugador, puntaje_ia

    pelota.x += pelota_dx
    pelota.y += pelota_dy

    if pelota.top <= 0 or pelota.bottom >= ALTO:
        pelota_dy *= -1

    if pelota.colliderect(jugador) or pelota.colliderect(ia):
        pelota_dx *= -1

    if pelota.left <= 0:
        puntaje_ia += 1
        reiniciar_pelota()

    if pelota.right >= ANCHO:
        puntaje_jugador += 1
        reiniciar_pelota()

def mover_ia():
    if ia.centery < pelota.centery:
        ia.y += VELOCIDAD_RAQUETA
    elif ia.centery > pelota.centery:
        ia.y -= VELOCIDAD_RAQUETA

    ia.y = max(0, min(ALTO - RAQUETA_ALTURA, ia.y))

def mover_jugador(teclas):
    if teclas[pygame.K_UP]:
        jugador.y -= VELOCIDAD_RAQUETA
    if teclas[pygame.K_DOWN]:
        jugador.y += VELOCIDAD_RAQUETA

    jugador.y = max(0, min(ALTO - RAQUETA_ALTURA, jugador.y))

def reiniciar_pelota():
    global pelota_dx, pelota_dy
    pelota.center = (ANCHO//2, ALTO//2)
    pelota_dx *= -1

def dibujar():
    pantalla.fill(NEGRO)

    # Linea central 
    for i in range(0, ALTO, 20):
        if i % 40 == 0:
            pygame.draw.line(pantalla, AMARILLO, (ANCHO//2, i), (ANCHO//2, i+10), 4)

    # Raquetas y pelota
    pygame.draw.rect(pantalla, ROJO, jugador)
    pygame.draw.rect(pantalla, AZUL, ia)
    pygame.draw.ellipse(pantalla, BLANCO, pelota)

    # Marcador
    texto_jugador = fuente.render(str(puntaje_jugador), True, BLANCO)
    texto_ia = fuente.render(str(puntaje_ia), True, BLANCO)
    pantalla.blit(texto_jugador, (ANCHO//2 - 60, 20))
    pantalla.blit(texto_ia, (ANCHO//2 + 20, 20))

    pygame.display.flip()

def mostrar_fin():
    texto = fuente.render("Fin del juego", True, BLANCO)
    reiniciar = fuente_chica.render("Presiona ESPACIO para reiniciar", True, BLANCO)
    pantalla.blit(texto, (ANCHO//2 - texto.get_width()//2, ALTO//2 - 60))
    pantalla.blit(reiniciar, (ANCHO//2 - reiniciar.get_width()//2, ALTO//2 + 10))
    pygame.display.flip()

def reiniciar_juego():
    global puntaje_jugador, puntaje_ia
    puntaje_jugador = 0
    puntaje_ia = 0
    jugador.y = ALTO//2 - RAQUETA_ALTURA//2
    ia.y = ALTO//2 - RAQUETA_ALTURA//2
    reiniciar_pelota()

# main
en_juego = True
while True:
    for evento in pygame.event.get():
        if evento.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        if not en_juego and evento.type == pygame.KEYDOWN:
            if evento.key == pygame.K_SPACE:
                reiniciar_juego()
                en_juego = True

    if en_juego:
        teclas = pygame.key.get_pressed()
        mover_jugador(teclas)
        mover_ia()
        mover_pelota()
        dibujar()

        if puntaje_jugador == PUNTAJE_LIMITE or puntaje_ia == PUNTAJE_LIMITE:
            en_juego = False
    else:
        mostrar_fin()

    reloj.tick(FPS)
