import pygame
import random
import sys

# --- Constantes ---
V, H = 25, 60
CELL_SIZE = 20
WIDTH, HEIGHT = H * CELL_SIZE, V * CELL_SIZE

A = 10
N = 100
numero_piedras=25
numero_manzanas=4

# Colores
GREEN = (0, 255, 0)
DARK_GREEN = (0, 200, 100)
LIGHT_GREEN_1 = (170, 255, 170)
LIGHT_GREEN_2 = (144, 238, 144)
RED = (255, 0, 0)
ORANGE = (255, 100, 0)
PURPLE = (160, 32, 240)
GRAY = (100, 100, 100)

# --- Clases ---
class Vibora:
    def __init__(self, x, y, modx=0, mody=0, imagen='O'):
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

#crear viboras aleatorias
aleatorias=[]
for x,y in [(30,20),(15,10),(40,15)]:
    vibora=[ViboraAleatoria(x,y)]
    
    for i in range(1,A):
        vibora.append(ViboraAleatoria(x-i,y,imagen='Y'))
    aleatorias.append(vibora)

manzanas=[Manzana() for _ in range(numero_manzanas)]
piedras = [Piedra() for _ in range(numero_piedras)]

direccion = (1, 0)
muerto = False

# --- Funciones ---
def dibujar_fondo():
    for fila in range(V):
        for col in range(H):
            color = LIGHT_GREEN_1 if (fila + col) % 2 == 0 else LIGHT_GREEN_2
            pygame.draw.rect(pantalla, color, (col * CELL_SIZE, fila * CELL_SIZE, CELL_SIZE, CELL_SIZE))

def dibujar_tablero():
    dibujar_fondo()

    # Dibujar manzana como círculo naranja
    for manzana in manzanas:
        cx = manzana.x * CELL_SIZE + CELL_SIZE // 2
        cy = manzana.y * CELL_SIZE + CELL_SIZE // 2
        pygame.draw.circle(pantalla, ORANGE, (cx, cy), CELL_SIZE // 2)

    # Dibujar piedras como bloques grises
    for piedra in piedras:
        pygame.draw.rect(pantalla, GRAY, (piedra.x * CELL_SIZE, piedra.y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # Dibujar víbora
    for i, seg in enumerate(viborita):
        color = GREEN if i == 0 else DARK_GREEN
        cx = seg.x * CELL_SIZE + CELL_SIZE // 2
        cy = seg.y * CELL_SIZE + CELL_SIZE // 2
        pygame.draw.circle(pantalla, color, (cx, cy), CELL_SIZE // 2)

    # Dibujar aleatoria
    for vibora in aleatorias:
        for seg in vibora:
            cx = seg.x * CELL_SIZE + CELL_SIZE // 2
            cy = seg.y * CELL_SIZE + CELL_SIZE // 2
            pygame.draw.circle(pantalla, PURPLE, (cx, cy), CELL_SIZE // 2)

    pygame.display.flip()

def mover_serpientes():
    for i in range(len(viborita) - 1, 0, -1):
        viborita[i].x = viborita[i - 1].x
        viborita[i].y = viborita[i - 1].y
    viborita[0].x += viborita[0].modx
    viborita[0].y += viborita[0].mody

    for vibora in aleatorias:
        for i in range(len(vibora) - 1, 0, -1):
            vibora[i].x = vibora[i - 1].x
            vibora[i].y = vibora[i - 1].y
        vibora[0].x += vibora[0].modx
        vibora[0].y += vibora[0].mody

def cambiar_direccion_aleatoria():
    for vibora in aleatorias:
        direccion = random.randint(0, 3)
        if direccion == 0:
            vibora[0].modx, vibora[0].mody = 0, -1
        elif direccion == 1:
            vibora[0].modx, vibora[0].mody = 0, 1
        elif direccion == 2:
            vibora[0].modx, vibora[0].mody = -1, 0
        elif direccion == 3:
            vibora[0].modx, vibora[0].mody = 1, 0

def checar_colisiones():
    global muerto, manzana

    cabeza = viborita[0]
    #piedras
    if cabeza.x <= 0 or cabeza.x >= H - 1 or cabeza.y <= 0 or cabeza.y >= V - 1:
        muerto = True
    ## Cuerpo de la víbora principal
    for seg in viborita[1:]:
        if cabeza.x == seg.x and cabeza.y == seg.y:
            muerto = True

    #viboras aleatorias
    for vibora in aleatorias:
        for seg in vibora:
            if cabeza.x == seg.x and cabeza.y == seg.y:
                muerto = True
    #piedras
    for piedra in piedras:
        if cabeza.x == piedra.x and cabeza.y == piedra.y:
            muerto = True
    #manzanas
    for i,manzana in enumerate(manzanas):
        if cabeza.x == manzana.x and cabeza.y == manzana.y:
            nuevo = Vibora(viborita[-1].x, viborita[-1].y, imagen='X')
            viborita.append(nuevo)
            
            manzanas[i] = Manzana()
            break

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
