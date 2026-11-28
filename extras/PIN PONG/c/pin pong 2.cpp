#include<stdio.h>
#include<conio.h>
#include<windows.h>//para sleep

#define V 21
#define H 75

//prototipos
char inicio(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia);
void borde(char [V][H]);
void raqueta(char campo[V][H],int intjug,int finjug);
void raqueta2(char campo[V][H],int intia,int finia);
void pelota(char campo[V][H],int pelx,int pely);
void leercampo(char campo[V][H]);
void gameloop(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia,int modx,int mody,int modia);
void draw(char campo[V][H]);
void input(char campo[V][H],int *pelx,int *pely,int *intjug,int *finjug,int *intia,int *finia,int *modx,int *mody,int *modia,int *gol);
void update(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia);

int main(void){
	//variables
    int pelx,pely,intjug,finjug,intia,finia;//posicion
    int modx,mody,modia;//modificacion
    char campo[V][H];
    
    //iniclizar varaibles de modificacion
    modx=-1; //-1 a la izquierda
    mody=-1;//hacia  arriba  y como se juntan se moveran en diagonal
    
    modia=-1;
    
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
   gameloop(campo,pelx,pely,intjug,finjug,intia,finia,modx,mody,modia);
   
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

void gameloop(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia,int modx,int mody,int modia){
	int gol;
	gol=0;
	
	do{
		draw(campo);//dibujar en pantalla
		input(campo,&pelx,&pely,&intjug,&finjug,&intia,&finia,&modx,&mody,&modia,&gol); //verificar y modficar la posiciones
		update(campo,pelx,pely,intjug,finjug,intia,finia);//actualizar la matriz campo
		Sleep(10);//dormir al procesador 
	}while(gol==0);
}


void draw(char campo[V][H]){
	
	system("cls");
	leercampo(campo);
}

void input(char campo[V][H],int *pelx,int *pely,int *intjug,int *finjug,int *intia,int *finia,int *modx,int *mody,int *modia,int *gol){
	
	int i;
	char key;
	//verificar
	if(*pely==1||*pely==V-2){
		*mody*=-1;
	}
	
	if(*pelx==1||*pelx==H-2){
		*gol=1;
	}
	
	if(*pely==4){
		for(i=(*intjug);i<=(*finjug);i++){
			if(i==(*pely)){
				*modx=-1;
			}
		}
	}
	
	if(*pelx==H-5){
		for(i=(*intia);i<=(*finia);i++){
			if(i==(*pely)){
				*modx*=-1;
			}
		}
	}
	
	if(*intia==1||*finia==V-1){
		*modia*=-1;
	}
	
	//modificar
	if(*gol==0){
	
    //pelota
	*pelx+=(*modx);
	*pely+=(*mody);
	
	//raqueta ia
	*intia+=(*modia);
	*finia+=(*modia);
	
	//raqueta jugador
	if(kbhit () ==1){//provisional
		key=getch();
		
		if(key=='8'){
			if(*intjug!=1){
				*intjug-=1;
				*finjug-=1;
			}
		}
		if(key=='2'){
			if(*finjug!=V-2){
				*intjug+=1;
				*finjug+=1;
			}
		}
	  }
   }
}

void update(char campo[V][H],int pelx,int pely,int intjug,int finjug,int intia,int finia){
	
	borde(campo);
	raqueta(campo,intjug,finjug);
	raqueta2(campo,intia,finia);
	pelota(campo,pelx,pely);
}
