//Maria Fernanda Navarro Cortés,Frida Samara Vazquez Dolores,Bryan Hernandez Lima
#include <stdio.h>
#include <time.h>
#include <stdlib.h>
#include <conio.h>

#define V 25 // Alto
#define H 90 // Ancho
#define N 100 //  serpiente principal
#define A 7  // serpiente aleatoria1
#define B 7  // serpiente aleatoria2

// serpiente principal
typedef struct {
    int x, y;
    int modx, mody;
    char imagen;
} vibora;

// serpiente aleatoria1
typedef struct {
    int x1, y1;
    int modx1, mody1;
    char imagen;
} vib1;

// serpiente aleatoria2
typedef struct {
    int x2, y2;
    int modx2, mody2;
    char imagen;
} vib2;

//  manzana
typedef struct {
    int x, y;
} frut;

vibora viborita[N];
vib1 aleatoria[A];
vib2 aleatoria2[B];
frut fruta;

//prototipos
void inicio(int *tam, int *tam1,int *tam2, char campo[V][H]);
void intro_campo(char campo[V][H]);
void intro_datos(char campo[V][H], int tam, int tam1,int tam2);
void dibujo(char campo[V][H]);//nuevos elementos
void buscar(char campo[V][H], int tam, int tam1,int tam2);//dibuja la consola en el estado actual
void input(char campo[V][H], int *tam, int *tam1,int *tam2, int *muerto);
void update(char campo[V][H], int tam, int tam1,int tam2);//refleja correctamente los cambios
void intro_datos2(char campo[V][H], int tam, int tam1,int tam2);
int aleatorio(int min, int max);

int main(void) {
	//variables
    int tam=0;//serpiente principal
    int tam1=0;//aleatoria1
    int tam2=0;//aleatoria2
    char campo[V][H];

    inicio(&tam, &tam1,&tam2, campo);
    buscar(campo, tam, tam1,tam2);



    return 0;
}

int aleatorio(int min, int max) {
    return min + rand() % (max - min + 1);
}

void inicio(int *tam, int *tam1,int *tam2, char campo[V][H]) {
    int i;

    // Posición inicial de la serpiente principal
    viborita[0].x = 45;
    viborita[0].y = 13;
    viborita[0].imagen = 'O';

    // Posición inicial de la serpiente aleatoria1
    aleatoria[0].x1 = 30;
    aleatoria[0].y1 = 20;
    aleatoria[0].imagen = 'U';
    
   // Posición inicial de la serpiente aleatoria2
    aleatoria2[0].x2 = 85;
    aleatoria2[0].y2 = 19;
    aleatoria2[0].imagen = 'U';

    // Tamaño inicial de las serpientes
    *tam = 4;
    *tam1 = A;
    *tam2 = B;

    // Semilla 
    srand(time(NULL));

    // Generar la fruta 
    fruta.x = rand() % (H - 1);
    fruta.y = rand() % (V - 1);
    while (fruta.x == 0 || fruta.y == 0) {
        fruta.x = rand() % (H - 1);
        fruta.y = rand() % (V - 1);
    }

    // Inicializar direcciones de movimiento de serpiente principal
    for (i = 0; i < *tam; i++) {
        viborita[i].modx = 1;
        viborita[i].mody = 0;
    }
    // Inicializar direcciones de movimiento de serpiente aleatoria1
    for (i = 0; i < *tam1; i++) {
        aleatoria[i].modx1 = 1;
        aleatoria[i].mody1 = 0;
    }
    // Inicializar direcciones de movimiento de serpiente aleatoria2
        for (i = 0; i < *tam2; i++) {
        aleatoria2[i].modx2 = 1;
        aleatoria2[i].mody2= 0;
    }
    intro_campo(campo);
    intro_datos(campo, *tam, *tam1,*tam2);
}

void intro_campo(char campo[V][H]) {
    int i, j;

    for (i = 0; i < V; i++) {
        for (j = 0; j < H; j++) {
            if (i == 0 || i == V - 1) {
                campo[i][j] = '-';
            } else if (j == 0 || j == H - 1) {
                campo[i][j] = '|';
            } else {
                campo[i][j] = ' ';
            }
        }
    }
}

void intro_datos(char campo[V][H], int tam, int tam1,int tam2) {
    int i;

    // Colocar la serpiente principal en el campo
    for (i = 1; i < tam; i++) {
        viborita[i].x = viborita[i - 1].x - 1;
        viborita[i].y = viborita[i - 1].y;
        viborita[i].imagen = 'X';
    }

    for (i = 0; i < tam; i++) {
        campo[viborita[i].y][viborita[i].x] = viborita[i].imagen;
    }

    // Colocar la serpiente aleatoria1 en el campo
    for (i = 1; i < tam1; i++) {
        aleatoria[i].x1 = aleatoria[i - 1].x1 - 1;
        aleatoria[i].y1 = aleatoria[i - 1].y1;
        aleatoria[i].imagen = 'Y';
    }

    for (i = 0; i < tam1; i++) {
        campo[aleatoria[i].y1][aleatoria[i].x1] = aleatoria[i].imagen;
    }
    // Colocar la serpiente aleatoria2 en el campo
    for (i = 1; i < tam2; i++) {
        aleatoria2[i].x2 = aleatoria2[i - 1].x2 - 1;
        aleatoria2[i].y2 = aleatoria2[i - 1].y2;
        aleatoria2[i].imagen = 'C';
    }

    for (i = 0; i < tam2; i++) {
        campo[aleatoria2[i].y2][aleatoria2[i].x2] = aleatoria2[i].imagen;
    }

    // Colocar la fruta en el campo
    campo[fruta.y][fruta.x] = '*';
}

void dibujo(char campo[V][H]) {
    int i, j;

    for (i = 0; i < V; i++) {
        for (j = 0; j < H; j++) {
            printf("%c", campo[i][j]);
        }
        printf("\n");
    }
}

void buscar(char campo[V][H], int tam, int tam1,int tam2) {
    int muerto = 0;

    do {
        system("cls");
        input(campo, &tam, &tam1,&tam2, &muerto);
        update(campo, tam, tam1,tam2);
          dibujo(campo);
    } while (muerto == 0);
}

void input(char campo[V][H], int *tam, int *tam1,int *tam2, int *muerto) {
    char tecla;
     //muertes
    // serpiente principal con bordes
    if (viborita[0].x == 0 || viborita[0].x == H - 1 || viborita[0].y == 0 || viborita[0].y == V - 1) {
        *muerto = 1;
    }

    // serpiente principal consigo misma
    for (int i = 1; i < *tam && *muerto == 0; i++) {
        if (viborita[0].x == viborita[i].x && viborita[0].y == viborita[i].y) {
            *muerto = 1;
        }
    }

    // serpiente principal con aleatoria 1
    for (int i = 0; i < *tam1 && *muerto == 0; i++) {
        if (viborita[0].x == aleatoria[i].x1 && viborita[0].y == aleatoria[i].y1) {
            *muerto = 1;
        }
    }
     // serpiente principal con aleatoria 2
    for (int i = 0; i < *tam2 && *muerto == 0; i++) {
        if (viborita[0].x == aleatoria2[i].x2 && viborita[0].y == aleatoria2[i].y2) {
            *muerto = 1;
        }
    }

    //  serpiente principal ha comido la fruta
    if (viborita[0].x == fruta.x && viborita[0].y == fruta.y) {
        *tam += 1;
        viborita[*tam - 1].imagen = 'X';

        // Generar nueva fruta 
        fruta.x = rand() % (H - 1);
        fruta.y = rand() % (V - 1);
        while (fruta.x == 0 || fruta.y == 0) {
            fruta.x = rand() % (H - 1);
            fruta.y = rand() % (V - 1);
        }
    }

    //  mover la serpiente principal
    if (*muerto == 0) {
        if (kbhit() == 1) {
            tecla = getch();

            switch (tecla) {
                case 's': // Abajo
                    if (viborita[0].mody != -1) {
                        viborita[0].modx = 0;
                        viborita[0].mody = 1;
                    }
                    break;
                case 'w': // Arriba
                    if (viborita[0].mody != 1) {
                        viborita[0].modx = 0;
                        viborita[0].mody = -1;
                    }
                    break;
                case 'a': // Izquierda
                    if (viborita[0].modx != 1) {
                        viborita[0].modx = -1;
                        viborita[0].mody = 0;
                    }
                    break;
                case 'd': // Derecha
                    if (viborita[0].modx != -1) {
                        viborita[0].modx = 1;
                        viborita[0].mody = 0;
                    }
                    break;
            }
        }
    }
}


void update(char campo[V][H], int tam, int tam1,int tam2) {
	intro_campo(campo);
	 intro_datos2(campo, tam, tam1, tam2);
    
    
}

void intro_datos2(char campo[V][H], int tam, int tam1,int tam2) {
    // Mover la serpiente principal
    for (int i = tam - 1; i > 0; i--) {
        viborita[i].x = viborita[i - 1].x;
        viborita[i].y = viborita[i - 1].y;
    }
    viborita[0].x += viborita[0].modx;
    viborita[0].y += viborita[0].mody;
     //serpiente aleatoria 1
    // Mover la serpiente aleatoria1
    for (int i = tam1 - 1; i > 0; i--) {
        aleatoria[i].x1 = aleatoria[i - 1].x1;
        aleatoria[i].y1 = aleatoria[i - 1].y1;
    }

    // nueva posición de la cabeza de la serpiente aleatoria1
    aleatoria[0].x1 += aleatoria[0].modx1;
    aleatoria[0].y1 += aleatoria[0].mody1;

    // serpiente aleatoria1 toca los bordes
    if (aleatoria[0].x1 <= 0 || aleatoria[0].x1 >= H - 1 || aleatoria[0].y1 <= 0 || aleatoria[0].y1 >= V - 1) {
        // no se salga del campo
        if (aleatoria[0].x1 <= 0) {
            aleatoria[0].x1 = 1; // Mover un paso hacia adentro
        } else if (aleatoria[0].x1 >= H - 1) {
            aleatoria[0].x1 = H - 2; // Mover un paso hacia adentro
        }
        if (aleatoria[0].y1 <= 0) {
            aleatoria[0].y1 = 1; // Mover un paso hacia adentro
        } else if (aleatoria[0].y1 >= V - 1) {
            aleatoria[0].y1 = V - 2; // Mover un paso hacia adentro
        }
    }

    //  dirección para la serpiente aleatoria1
    int direccion = aleatorio(0, 3);
    switch (direccion) {
        case 0:  // Arriba
            if (aleatoria[0].mody1 != 1) {
                aleatoria[0].modx1 = 0;
                aleatoria[0].mody1 = -1;
            }
            break;
        case 1:  // Abajo
            if (aleatoria[0].mody1 != -1) {
                aleatoria[0].modx1 = 0;
                aleatoria[0].mody1 = 1;
            }
            break;
        case 2:  // Izquierda
            if (aleatoria[0].modx1 != 1) {
                aleatoria[0].modx1 = -1;
                aleatoria[0].mody1 = 0;
            }
            break;
        case 3:  // Derecha
            if (aleatoria[0].modx1 != -1) {
                aleatoria[0].modx1 = 1;
                aleatoria[0].mody1 = 0;
            }
            break;
    }
    //serpiente aleatoria2
    // Mover la serpiente aleatoria2
    for (int i = tam2 - 1; i > 0; i--) {
        aleatoria2[i].x2 = aleatoria2[i - 1].x2;
        aleatoria2[i].y2 = aleatoria2[i - 1].y2;
    }

    // nueva posición de la cabeza de la serpiente aleatoria2
    aleatoria2[0].x2 += aleatoria2[0].modx2;
    aleatoria2[0].y2 += aleatoria2[0].mody2;

    // serpiente aleatoria2 toca los bordes
    if (aleatoria2[0].x2 <= 0 || aleatoria2[0].x2 >= H - 1 || aleatoria2[0].y2 <= 0 || aleatoria2[0].y2 >= V - 1) {
        //  no se salga del campo
        if (aleatoria2[0].x2 <= 0) {
            aleatoria2[0].x2 = 1; // Mover un paso hacia adentro
        } else if (aleatoria2[0].x2 >= H - 1) {
            aleatoria2[0].x2 = H - 2; // Mover un paso hacia adentro
        }
        if (aleatoria2[0].y2 <= 0) {
            aleatoria2[0].y2 = 1; // Mover un paso hacia adentro
        } else if (aleatoria2[0].y2 >= V - 1) {
            aleatoria2[0].y2 = V - 2; // Mover un paso hacia adentro
        }
    }

    // dirección para la serpiente aleatoria2
    int direccion2 = aleatorio(0, 3);
    switch (direccion2) {
        case 1:  // Arriba
            if (aleatoria2[0].mody2 != 1) {
                aleatoria2[0].modx2 = 0;
                aleatoria2[0].mody2 = -1;
            }
            break;
        case 2:  // Abajo
            if (aleatoria2[0].mody2 != -1) {
                aleatoria2[0].modx2 = 0;
                aleatoria2[0].mody2 = 1;
            }
            break;
        case 3:  // Izquierda
            if (aleatoria2[0].modx2 != 1) {
                aleatoria2[0].modx2= -1;
                aleatoria2[0].mody2= 0;
            }
            break;
        case 4:  // Derecha
            if (aleatoria2[0].modx2 != -1) {
                aleatoria2[0].modx2 = 1;
                aleatoria2[0].mody2 = 0;
            }
            break;
    }

    //  campo con las posiciones nuevas
    //serpiente principal
    for (int i = 0; i < tam; i++) {
        campo[viborita[i].y][viborita[i].x] = viborita[i].imagen;
    }
     //serpiente aleatoria1
    for (int i = 0; i < tam1; i++) {
        campo[aleatoria[i].y1][aleatoria[i].x1] = aleatoria[i].imagen;
    }
     //serpiente aleatoria2
    for (int i = 0; i < tam2; i++) {
        campo[aleatoria2[i].y2][aleatoria2[i].x2] = aleatoria2[i].imagen;
    }

    campo[fruta.y][fruta.x] = '*';
}

