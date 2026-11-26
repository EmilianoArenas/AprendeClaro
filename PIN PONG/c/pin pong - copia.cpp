#include<stdio.h>
#include<conio.h>

#define V 21
#define H 75

//prototipos
char inicio(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia);
void borde(char [V][H]);
void raqueta(char campo[V][H],int intjug,int finjug);
void raqueta2(char campo[V][H],int intia,int finia);
void pelota(char campo[V][H],int pelx,int pely);
void leercampo(char campo[V][H]);

int main(void){
	//variables
    int pelx,pely,intjug,finjug,intia,finia;
    char campo[V][H];
    
    //inicilializar pelota
    pelx=37;
    pely=10;

   //inicilializar jugador 
   intjug=8;
   finjug=12;
   
   //inicilizar IA
   intia=8;
   finia=12;
   
   
   inicio(campo,pelx,pely,intjug,finjug,intia,finia); //se va a pasar los dtaos
   leercampo(campo);
   
	return 0;
	
}

char inicio(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia){
	
	borde(campo);
	raqueta(campo,intjug,finjug);
	raqueta2(campo,intia,finia);
	pelota(campo,pelx,pely);
}

void borde(char campo[V][H]){
	int i,j;
	
	for(i=0;i<V;i++){
		for(j=0;j<H;j++){
			if(i==0|| i==V-1){
				campo[i][j]='-';
			}
			else if(j==0||j==H-1){
				campo[i][j]='|';
			}
			else{
				campo[i][j]=' ';
			}
		}
	}

}


void raqueta(char campo[V][H],int intjug,int finjug){
	int i,j;
	
	for(i=intjug;i<=finjug;i++){
		for(j=2;j<=3;j++){
			campo[i][j]='X';
		}
	}
}

void raqueta2(char campo[V][H],int intia,int finia){
	int i,j;
	
	for(i=intia;i<=finia;i++){
		for(j=H-4;j<=H-3;j++){
			campo[i][j]='X';
		}
	}
}

void pelota(char campo[V][H],int pelx,int pely){
	campo[pely][pelx]='O';//se creo la pelota
}

void leercampo(char campo[V][H]){
	int i,j;
	
	for(i=0;i<V;i++){
		for(j=0;j<H;j++){
			printf("%c",campo[i][j]);
		}
		printf("\n");
	}
}
