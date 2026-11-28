import pygame
import random

#constantes
V=25
H=90
N=100
A=7
B=7

#estructuras
class Vibora:
    def __init__(self,x,y,modx,mody,imagen):
        self.x=x
        self.y=y
        self.modx=modx
        self.mody=mody
        self.imagen=imagen
        

class Vibora_Aletatoria:
    def __init__(self,x2,y2,modx2,mody2,imagen):
        self.x2=x2
        self.y2=y2
        self.modx2=modx2
        self.mody2=mody2
        self.imagen=imagen
        
class Manzana:
    def __init__(self,x,y):
        self.x=x
        self.y=y
        
#inicilizar 
Vibora=[N]
Vibora_Aletatoria=[A]


#prototipos
def inicio(tam,tam1,campo):
    i=0;

    #posicion inical de la serpierte princippal
    Vibora[0].x=45
    Vibora[0].y=13
    Vibora[0].imagen='O'
    
    #aletaoria
    Vibora_Aletatoria[0].x2=30
    Vibora_Aletatoria[0].y2=20
    Vibora_Aletatoria[0].imagen='U'
    
    #tamaño inical de las serpientes
    tam=4
    tam1=A
    
    #generar la fruta
    Manzana.x=random.randint(0,H-1)
    Manzana.y=random.randint(0,V-1)
    while  Manzana.x==0 or Manzana.y==0:
        Manzana.x=random.randint(0,H-1)
        Manzana.y=random.randint(0,V-1)
        
    #inicliazar direcciones de movimiento de serpiente principal
    for i in range(0,tam):
        Vibora[i].modx=1
        Vibora[i].mody=0
        
    #inicliazar direcciones de movimeitno de la serpiente añetoria
    for i in range(0,tam1):
        Vibora_Aletatoria[i].modx2=1
        Vibora_Aletatoria[i].mody2=0
        
    intro_campo(campo)
    intro_datos(campo,tam,tam1)
    
def intro_campo(campo):
    for i in range(0,V):
        for j in range(0,H):
            if i==0 or i==V-1:
                campo[i][j]='-'
            elif j==0 or j== H-1:
                campo[i][j]=='|'
            else:
                campo[i][j]=' '

def intro_datos(campo,tam,tam1):
    i=0
    #coocar la serpiente principal en el campo
    for i in range(1,tam):
        Vibora[i].x=Vibora[i-1].x-1
        Vibora[i].y=Vibora[i-1].y
        Vibora[i].imagen='X'
        
    for i in range(0,tam):
        campo[Vibora[i].y][Vibora[i].x]= Vibora[i].imagen
        
    #colocar aletoria en el campo
    for i in range(1,tam):
        Vibora[i].x2=Vibora[i-1].x2-1
        Vibora[i].y2=Vibora[i-1].y2
        Vibora[i].imagen='Y'
    
    for i in range(0,tam1):
        campo[Vibora[i].y2][Vibora[i].x2]= Vibora[i].imagen
        
    #colocar la fruta en el campo
    campo[Manzana.y][Manzana.x]='*'
    
def dibujo(campo):
    i=0,j=0
    for i in range (0,V):
        for j in range(0,H):
            print(campo[i[j]])
            
def imput(campo,tam,tam1,muerto):
    tecla=0
    #muertes
    #serpiente prinicpal con borde
    if Vibora[0].x==0 or Vibora[0].x==H-1 or Vibora[0].y==0 or Vibora[0].y==V-1:
        muerto=1
    
    #serpiente principal con sigo misma
    for i in range(1,tam,muerto=0):
        if Vibora[0].x==Vibora[i].x and Vibora[0].y==Vibora[i].y:
            muerto=1    
    #serpient eprinicapl con aletoria 
    for i in range(1,tam,muerto=0):
        if Vibora[0].x==Vibora_Aletatoria[i].x and Vibora[0].y==Vibora_Aletatoria[i].y:
            muerto=1  
    #serpient principsl ha comido la fruta
    if Vibora[0].x == Manzana.x and Vibora[0].y==Manzana.y:
        tam+=1
        Vibora[tam-1].imagen='X'
    #generwr de nuevo al futa
    
    #generar la fruta
    Manzana.x=random.randint(0,H-1)
    Manzana.y=random.randint(0,V-1)
    while  Manzana.x==0 or Manzana.y==0:
        Manzana.x=random.randint(0,H-1)
        Manzana.y=random.randint(0,V-1)
        
    #mover la serpiente prinicpal
    if muerto==0:
        if tecla==pygame.K_UP:
            Vibora[0].mody=-1
            Vibora[0].modx=0
        elif tecla==pygame.K_DOWN:
            Vibora[0].mody=1
            Vibora[0].modx=0
        elif tecla==pygame.K_LEFT:
            Vibora[0].modx=-1
            Vibora[0].mody=0
        elif tecla==pygame.K_RIGHT:
            Vibora[0].modx=1
            Vibora[0].mody=0
        elif tecla==pygame.K_ESCAPE:
            pygame.quit()
            exit()
            
def update(campo,tam,tam1):
    intro_campo(campo)
    intro_datos2(campo,tam,tam1)
        
def intro_datos2(campo,tam,tam1):
    #mover la serpiente prinicpal
    for i in range(tam-1,0,-1):
        Vibora[i].x=Vibora[i-1].x
        Vibora[i].y=Vibora[i-1].y
        
    Vibora[0].x+=Vibora[0].modx
    Vibora[0].y+=Vibora[0].mody
    
    #mover la serpiente aleatoria
    for i in range(tam-1,0,-1):
        Vibora_Aletatoria[i].x=Vibora_Aletatoria[i-1].x
        Vibora_Aletatoria[i].y=Vibora_Aletatoria[i-1].y
        
    Vibora_Aletatoria[0].x+=Vibora_Aletatoria[0].modx
    Vibora_Aletatoria[0].y+=Vibora_Aletatoria[0].mody
    
    #serpiente alatoria toca los bordes
    if Vibora_Aletatoria[0].x2 <= 0 or Vibora_Aletatoria[0].x2 >= H-1 or Vibora_Aletatoria[0].y2 <=0 or Vibora_Aletatoria[0].y2 >= V-1:
        if Vibora_Aletatoria[0].x2 <=0:
            Vibora_Aletatoria[0].x2=1
        elif Vibora_Aletatoria[0].x2 >= H-1:
            Vibora_Aletatoria[0].x2=H-2
        if Vibora_Aletatoria[0].y2 <=0:
            Vibora_Aletatoria[0].y2=1
        elif Vibora_Aletatoria[0].y2 >= V-1:
            Vibora_Aletatoria[0].y2=V-2
    #direcciond de la serpiente aleatoria
    direccion=random.randint(0,3)
    if direccion==0:
        if Vibora_Aletatoria[0].modx2 !=1:
            Vibora_Aletatoria[0].modx2=0
            Vibora_Aletatoria[0].mody2=-1
        elif Vibora_Aletatoria[0].mody2 !=-1:
            Vibora_Aletatoria[0].modx2=0
            Vibora_Aletatoria[0].mody2=1
        elif Vibora_Aletatoria[0].modx2 !=1:
            Vibora_Aletatoria[0].modx2=-1
            Vibora_Aletatoria[0].mody2=0
        elif Vibora_Aletatoria[0].modx2 !=-1:
            Vibora_Aletatoria[0].modx2=1
            Vibora_Aletatoria[0].mody2=0
            
def main():
    # Variables
    tam = [0]     # Tamaño serpiente principal
    tam1 = [0]    # Tamaño serpiente aleatoria 1
    tam2 = [0]    # Tamaño serpiente aleatoria 2
    campo = [[' ' for _ in range(H)] for _ in range(V)]  # Campo de juego

    # Inicializar juego
    inicio(tam, tam1, tam2, campo)

    # Buscar (asumo que esta es la lógica del juego o parte del ciclo principal)
    buscar(campo, tam[0], tam1[0], tam2[0])

if __name__ == "__main__":
    main()

            