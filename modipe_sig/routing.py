"""Experimental event-volume routing. No time, no hydraulics. All balances in litres."""
import heapq
import numpy as np
from .core import runoff
OFFSETS=[(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]

def boundary_mask(valid):
    p=np.pad(valid,1,constant_values=False); nr,nc=valid.shape
    return valid & ~ (p[:-2,1:-1] & p[2:,1:-1] & p[1:-1,:-2] & p[1:-1,2:])

def flow_graph(z, valid, dx, dy, fill=False, progress=None):
    """D8 steepest positive slope. Optional priority-flood, directing flats along parents.
    Boundary and NoData-adjacent cells are potential outlets (explicit domain choice).
    """
    z=np.asarray(z,float); valid=np.asarray(valid,bool); nr,nc=z.shape
    if not valid.any(): raise ValueError('Dominio vacío')
    edge=boundary_mask(valid); filled=z.copy(); parent=np.full(z.size,-1,np.int64); rank=np.full(z.size,-1,np.int64)
    if fill:
        seen=~valid.copy(); heap=[]
        for idx in np.flatnonzero(edge.ravel()):
            seen.flat[idx]=True; heapq.heappush(heap,(z.flat[idx],int(idx)))
        count=0
        while heap:
            h,i=heapq.heappop(heap); rank[i]=count; count+=1
            r,c=divmod(i,nc)
            for dr,dc in OFFSETS:
                rr,cc=r+dr,c+dc
                if 0<=rr<nr and 0<=cc<nc and not seen[rr,cc]:
                    seen[rr,cc]=True; k=rr*nc+cc; parent[k]=i
                    filled[rr,cc]=max(h,z[rr,cc]); heapq.heappush(heap,(filled[rr,cc],k))
            if count%20000==0 and progress: progress(20*count/max(1,valid.sum()))
    dest=np.full(z.size,-1,dtype=np.int64); best=np.zeros(z.shape)
    p=np.pad(filled,1,constant_values=np.nan); vp=np.pad(valid,1,constant_values=False)
    ids=np.arange(z.size).reshape(z.shape)
    for dr,dc in OFFSETS:
        n=p[1+dr:1+dr+nr,1+dc:1+dc+nc]; nv=vp[1+dr:1+dr+nr,1+dc:1+dc+nc]
        grade=(filled-n)/np.hypot(dr*dy,dc*dx); choose=valid&nv&(grade>best)
        dest[ids[choose]]=ids[choose]+dr*nc+dc; best[choose]=grade[choose]
    if fill:
        use=(dest<0)&(parent>=0); dest[use]=parent[use]
        order=np.lexsort((rank[valid.ravel()],filled[valid]))[::-1]
        indices=np.flatnonzero(valid.ravel())[order]
    else:
        indices=np.flatnonzero(valid.ravel())[np.argsort(filled[valid],kind='stable')[::-1]]
    return dest,indices,edge,filled

def route(z,p0,precip,dx,dy,capacity=None,fill=False,reinfiltrate=True,progress=None):
    z=np.asarray(z,float); p0=np.asarray(p0,float); rain=np.broadcast_to(np.asarray(precip,float),z.shape)
    if z.ndim!=2 or p0.shape!=z.shape or dx<=0 or dy<=0: raise ValueError('Malla no válida')
    cap=np.zeros(z.shape) if capacity is None else np.asarray(capacity,float)
    if cap.shape!=z.shape: raise ValueError('Capacidad no alineada')
    valid=np.isfinite(z)&np.isfinite(p0)&np.isfinite(rain)&np.isfinite(cap)
    if not valid.any() or any(np.any(a[valid]<0) for a in (p0,rain,cap)): raise ValueError('Datos no válidos')
    area=dx*dy; d,order,edge,filled=flow_graph(z,valid,dx,dy,fill,progress)
    n=z.size; received=np.zeros(n); local=np.zeros(n); infiltration=np.zeros(n); stored=np.zeros(n); sent=np.zeros(n); terminal=np.zeros(n); outlet=np.zeros(n)
    local[valid.ravel()]=runoff(rain[valid],p0[valid])*area
    pflat=rain.ravel(); tf=p0.ravel(); cf=cap.ravel(); ef=edge.ravel()
    for counter,i in enumerate(order):
        available=pflat[i]*area+received[i]
        if reinfiltrate:
            # Applying the same cumulative event production to total input is a hypothesis.
            q=available/area; t=tf[i]; surplus=((q-t)**2/(q+4*t) if q>t else 0)*area
        else: surplus=local[i]+received[i]
        infiltration[i]=max(0.,available-surplus)
        stored[i]=min(surplus,cf[i]); sent[i]=max(0.,surplus-stored[i])
        j=d[i]
        if j>=0: received[j]+=sent[i]
        elif ef[i]: outlet[i]=sent[i]
        else: terminal[i]=sent[i]
        if progress and counter%10000==0: progress(20+70*counter/len(order))
    total=float(np.sum(rain[valid])*area); inf=float(infiltration.sum()); store=float(stored.sum()); out=float(outlet.sum()); sink=float(terminal.sum())
    res=total-inf-store-out-sink
    if abs(res)>max(1e-6,total*1e-9): raise ArithmeticError(f'No cierra el balance: {res} L')
    direction=np.full(n,np.nan); direction[valid.ravel()]=0
    for k,(dr,dc) in enumerate(OFFSETS):
        ii=np.flatnonzero((d>=0)&(d-np.arange(n)==dr*z.shape[1]+dc))
        # For a one-column raster, validate coordinate difference to avoid code aliasing.
        ii=ii[((d[ii]//z.shape[1]-ii//z.shape[1])==dr)&((d[ii]%z.shape[1]-ii%z.shape[1])==dc)]
        direction[ii]=2**k
    def masked(a): return np.where(valid,a.reshape(z.shape),np.nan)
    maps={k:masked(a) for k,a in [('generada_L',local),('recibida_L',received),('infiltracion_L',infiltration),('capturada_L',stored),('saliente_L',sent),('salida_dominio_L',outlet),('excedente_depresion_L',terminal),('direccion_D8',direction),('disponibilidad_mm',(infiltration+stored)/area),('relleno_m',filled-z)]}
    summary=dict(area_m2=float(valid.sum()*area),celdas=int(valid.sum()),lluvia_L=total,infiltracion_L=inf,capturada_L=store,salida_L=out,excedente_depresiones_L=sink,residual_L=res,reinfiltracion=bool(reinfiltrate),relleno=bool(fill))
    return maps,summary
