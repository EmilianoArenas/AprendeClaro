from django.db import transaction
from django.db.models import Sum

from aprendizaje.models import RegistroPuntos,RecompensaJuegos
from django.core.exceptions import ValidationError

ESTRELLAS_POR_RECOMPENSA=8
MAX_VIBORITA=1
MAX_PING_PONG=1

def actualizar_recompensas():
    total_estrellas=(
        RegistroPuntos.objects.aggregate(
            total=Sum('puntos')  
        )['total'] or 0
    )
    
    with transaction.atomic():
        RecompensaJuegos.objects.get_or_create(pk=1)
        
        recompensa=(
            RecompensaJuegos.objects.select_for_update().get(pk=1)
        )
        
        paquetes_ganados=(total_estrellas//ESTRELLAS_POR_RECOMPENSA)
        
        paquetes_procesados=(recompensa.estrellas_procesadas//ESTRELLAS_POR_RECOMPENSA)
        
        nuevos_paquetes=paquetes_ganados-paquetes_procesados
        
        if nuevos_paquetes>0:
            recompensa.paquetes_pendientes+=nuevos_paquetes
            recompensa.estrellas_procesadas = (paquetes_ganados * ESTRELLAS_POR_RECOMPENSA)
        
        #Entregar paquetes completos cuando haya espacio
        while recompensa.paquetes_pendientes>0:
            hay_espacio_viborita=(
                recompensa.partidas_viborita +1 <=MAX_VIBORITA
            )
            
            hay_espacio_ping_pong=(
                recompensa.partidas_ping_pong +1 <= MAX_PING_PONG
            )
            
            if not(hay_espacio_viborita and hay_espacio_ping_pong):
                break
            
            recompensa.partidas_viborita +=1
            recompensa.partidas_ping_pong +=1
            recompensa.paquetes_pendientes -=1
        recompensa.save()
        return recompensa
             
def consumir_partida(tipo):
    campos = {
        'viborita': 'partidas_viborita',
        'ping_pong': 'partidas_ping_pong',
    }
    
    if tipo not in campos:
        raise ValueError('Tipo de juego no valido')
    
    with transaction.atomic():
        recompensa=(
            RecompensaJuegos.objects.select_for_update().get(pk=1)
        )
        
        campo=campos[tipo]
        disponibles=getattr(recompensa,campo)
        
        if disponibles <=0:
            raise ValueError('No tienes partidas disponibles')
        
        setattr(recompensa,campo,disponibles-1)
        recompensa.save(update_fields=[campo,'actualizada'])
        
        # Intentar entregar recompensas pendientes.
        recompensa = actualizar_recompensas()
    return recompensa
