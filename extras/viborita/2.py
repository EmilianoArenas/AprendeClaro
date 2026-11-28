import pygame
import random
import sys

# --- Constantes ---
V, H = 25, 90   # Filas x Columnas (en celdas)
CELL_SIZE = 20  # Tamaño de cada celda
WIDTH, HEIGHT = H * CELL_SIZE, V * CELL_SIZE

A = 7  # Tamaño inicial aleatoria
N = 100  # Tamaño máximo

# Colores
GREEN = (0, 255, 0)
RED = (255, 0, 0)
PURPLE = (160, 32, 240)
GRAY = (100, 100, 100)
BLACK = (0, 0, 0)

# --- Clases ---
class Vibora:
    def __init__(self, x, y, modx=1, mody=0, imagen='O'):
        self.x = x
        self.y = y
        self.modx = modx
        self.mody = mody
        self.imagen = imagen

class ViboraAleatoria:
    def __init__(self, x, y, modx=1, mody=0, imagen='U'):
        self.x = x
        self.y = y
        self.modx = modx
        self.mody = mody
        self.imagen = imagen

class Manzana:
    def __init__(self):
        self.x = random.randint(1, H - 2)
        self.y = random.randint(1, V - 2)

class Piedra:
    def __init__(self):
        self.x = random.randint(1, H - 2)
        self.y = random.randint(1, V - 2)

# --- Inicialización ---
pygame.init()
pantalla = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Juego de la Víbora")
clock = pygame.time.Clock()

# --- Juego ---
viborita = [Vibora(45, 13)]
for i in range(1, 4):
    viborita.append(Vibora(45 - i, 13, imagen='X'))

aleatoria = [ViboraAleatoria(30, 20)]
for i in range(1, A):
    aleatoria.append(ViboraAleatoria(30 - i, 20, imagen='Y'))

manzana = Manzana()
piedras = [Piedra() for _ in range(10)]

direccion = (1, 0)  # Derecha
muerto = False

# --- Funciones ---
def dibujar_tablero():
    pantalla.fill(BLACK)

    # Dibujar manzana
    pygame.draw.rect(pantalla, RED, (manzana.x * CELL_SIZE, manzana.y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # Dibujar piedras
    for piedra in piedras:
        pygame.draw.rect(pantalla, GRAY, (piedra.x * CELL_SIZE, piedra.y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # Dibujar víbora
    for seg in viborita:
        pygame.draw.rect(pantalla, GREEN, (seg.x * CELL_SIZE, seg.y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # Dibujar aleatoria
    for seg in aleatoria:
        pygame.draw.rect(pantalla, PURPLE, (seg.x * CELL_SIZE, seg.y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    pygame.display.flip()

def mover_serpientes():
    for i in range(len(viborita) - 1, 0, -1):
        viborita[i].x = viborita[i - 1].x
        viborita[i].y = viborita[i - 1].y
    viborita[0].x += viborita[0].modx
    viborita[0].y += viborita[0].mody

    for i in range(len(aleatoria) - 1, 0, -1):
        aleatoria[i].x = aleatoria[i - 1].x
        aleatoria[i].y = aleatoria[i - 1].y
    aleatoria[0].x += aleatoria[0].modx
    aleatoria[0].y += aleatoria[0].mody

def cambiar_direccion_aleatoria():
    direccion = random.randint(0, 3)
    if direccion == 0:
        aleatoria[0].modx, aleatoria[0].mody = 0, -1
    elif direccion == 1:
        aleatoria[0].modx, aleatoria[0].mody = 0, 1
    elif direccion == 2:
        aleatoria[0].modx, aleatoria[0].mody = -1, 0
    elif direccion == 3:
        aleatoria[0].modx, aleatoria[0].mody = 1, 0

def checar_colisiones():
    global muerto, manzana

    cabeza = viborita[0]

    # Contra bordes
    if cabeza.x <= 0 or cabeza.x >= H - 1 or cabeza.y <= 0 or cabeza.y >= V - 1:
        muerto = True

    # Contra sí misma
    for seg in viborita[1:]:
        if cabeza.x == seg.x and cabeza.y == seg.y:
            muerto = True

    # Contra aleatoria
    for seg in aleatoria:
        if cabeza.x == seg.x and cabeza.y == seg.y:
            muerto = True

    # Contra piedra
    for piedra in piedras:
        if cabeza.x == piedra.x and cabeza.y == piedra.y:
            muerto = True

    # Comer manzana
    if cabeza.x == manzana.x and cabeza.y == manzana.y:
        nuevo = Vibora(viborita[-1].x, viborita[-1].y, imagen='X')
        viborita.append(nuevo)
        manzana = Manzana()

# --- Main loop ---
def main():
    global direccion, muerto
    cambiar_direccion_aleatoria()
    running = True

    while running:
        clock.tick(10)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # Teclas
        keys = pygame.key.get_pressed()
        if keys[pygame.K_UP] and viborita[0].mody != 1:
            direccion = (0, -1)
        elif keys[pygame.K_DOWN] and viborita[0].mody != -1:
            direccion = (0, 1)
        elif keys[pygame.K_LEFT] and viborita[0].modx != 1:
            direccion = (-1, 0)
        elif keys[pygame.K_RIGHT] and viborita[0].modx != -1:
            direccion = (1, 0)
        elif keys[pygame.K_ESCAPE]:
            pygame.quit()
            sys.exit()

        # Cambiar dirección actual
        viborita[0].modx, viborita[0].mody = direccion

        mover_serpientes()
        cambiar_direccion_aleatoria()
        checar_colisiones()
        dibujar_tablero()

        if muerto:
            print("¡Perdiste!")
            pygame.time.wait(2000)
            pygame.quit()
            sys.exit()

if __name__ == "__main__":
    main()
