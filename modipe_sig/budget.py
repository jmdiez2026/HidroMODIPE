"""Transparent preliminary measurements and user-supplied prices."""
import math
from decimal import Decimal, ROUND_HALF_UP

def money(x): return float(Decimal(str(x)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
def calculate(areas,design,prices,gg=0,bi=0,iva=0):
    price={};config={}
    for r in prices:
        k=r['codigo'];p=float(r['precio_eur'])
        if k in price or not math.isfinite(p) or p<0 or r['unidad'] not in ('ud','m','m3','ha','m2') or not r['fuente'].strip():raise ValueError('Tarifa duplicada, incompleta o inválida: '+k)
        price[k]=r
    for r in design:
        k=r['id']
        if k in config: raise ValueError('Diseño duplicado: '+k)
        config[k]=r
    if set(areas)!=set(config): raise ValueError('Los ID de parcelas y del CSV de diseño deben coincidir exactamente')
    rows=[]
    for k,A in areas.items():
        r=config[k];action=r['actuacion'];density,spacing,volume,section=[float(r[v] or 0) for v in ('densidad_pies_ha','separacion_m','volumen_unidad_m3','seccion_m2')]
        if not all(math.isfinite(x) and x>=0 for x in (A,density,spacing,volume,section)) or A<=0:raise ValueError('Dimensiones inválidas: '+k)
        if action in ('microcuenca','ahoyado'):
            if density<=0: raise ValueError('Se requiere densidad: '+k)
            units=math.ceil(A*density/10000);length=0.;v=units*volume
        elif action in ('subsolado','zanja','terraza'):
            if spacing<=0: raise ValueError('Se requiere separación: '+k)
            length=A/spacing;units=math.ceil(A*density/10000);v=length*section
        elif action=='superficie': length=0.;units=0;v=0.
        else: raise ValueError('Actuación desconocida: '+action)
        code=r['precio_codigo'];tar=price.get(code)
        if tar is None:raise ValueError('Falta precio '+code)
        u=tar['unidad'];q={'ud':units,'m':length,'m3':v,'ha':A/10000,'m2':A}[u]
        if q<=0:raise ValueError('Medición nula para la unidad de tarifa: '+k)
        cost=money(q*float(tar['precio_eur']))
        rows.append(dict(id=k,actuacion=action,area_m2=A,area_ha=A/10000,unidades_estimadas=units,longitud_m=length,excavacion_m3=v,codigo=code,unidad=u,medicion=q,precio_eur=float(tar['precio_eur']),importe_eur=cost,fuente=tar['fuente']))
    pem=money(sum(x['importe_eur'] for x in rows));g=money(pem*gg/100);b=money(pem*bi/100);base=money(pem+g+b);tax=money(base*iva/100)
    return rows,dict(PEM_eur=pem,gastos_generales_eur=g,beneficio_industrial_eur=b,base_eur=base,IVA_eur=tax,total_eur=money(base+tax),nota='Estimación planimétrica; no sustituye medición de trazados ni proyecto de obra. Verificar bases de precios, solapes y tributos.')
