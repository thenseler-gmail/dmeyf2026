"""Etapa 24: demoras inyectadas solo para probar que el mes no pasa los 900 s.

En producción la variable CHURN_DEMORA_PRUEBA no existe y nada de esto hace algo. En una prueba,
por ejemplo CHURN_DEMORA_PRUEBA="reentrenamiento=800,quarto=50", cada punto duerme esos segundos.
Los procesos hijos (reentrenamiento y armado) heredan la variable.

Puntos: ingesta (antes del reentrenamiento), reentrenamiento (dentro de su proceso), armado
(después del CSV provisorio, antes de puntuar la comparación) y quarto (antes de la presentación).
"""
import os,time

VARIABLE='CHURN_DEMORA_PRUEBA'
POINTS=('ingesta','reentrenamiento','armado','quarto')


def seconds(point):
    """Los segundos de demora de ese punto; 0 si la variable no está."""
    raw=os.environ.get(VARIABLE)
    if not raw: return 0.0
    for part in raw.split(','):
        name,_,value=part.partition('=')
        name=name.strip()
        if name not in POINTS: raise ValueError(f'{VARIABLE}: punto desconocido {name!r}')
        if name==point: return max(0.0,float(value))
    return 0.0


def wait(point):
    delay=seconds(point)
    if delay: time.sleep(delay)
    return delay
