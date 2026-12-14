"""CLC / HSG / slope lookup. Quality flags prevent silent resolution of ambiguities."""
import csv
from pathlib import Path
import numpy as np
from .core import humidity, ORIGINAL_FACTORS
DEFAULT_TABLE=Path(__file__).parent/'data'/'snczi_clc2000.csv'
CLC3=[111,112,121,122,123,124,131,132,133,141,142,211,212,213,221,222,223,231,241,242,243,244,311,312,313,321,322,323,324,331,332,333,334,335,411,412,421,422,423,511,512,521,522,523]
# explicit crosswalk for CLC categories missing an exact 5-digit row
ALIASES={41100:41000,51200:51210}

def read_table(path=DEFAULT_TABLE):
    out={}
    with open(path,encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            c=int(row['code']); slope=row['slope']; vals=tuple(float(row[g]) for g in 'ABCD')
            if slope not in ('all','ge3','lt3') or any(not np.isfinite(v) or v<0 for v in vals): raise ValueError(f'Fila de tabla inválida: {row}')
            out.setdefault(c,[]).append((slope,row['variant'],vals))
    if not out: raise ValueError('Tabla vacía')
    return out

def classify(clc,hsg,slope,table=None,encoding='codes',dual='wet',policy='strict',variants=None):
    """Returns threshold II and QA flags. QA: 0 exact, 1 ambiguity resolved,
    2 inferred crosswalk, 3 no match, 4 invalid inputs, 5 dual group resolved.
    Priority: missing > ambiguity > inferred > dual. NoData is NaN.
    variants maps 5-digit codes to selected variant name prefixes.
    """
    table=read_table() if table is None else table
    clc,hsg,slope=np.broadcast_arrays(np.asarray(clc,float),np.asarray(hsg,float),np.asarray(slope,float))
    if encoding not in ('codes','index') or dual not in ('wet','drained','nodata') or policy not in ('strict','first','min','max'): raise ValueError('Configuración de clasificación desconocida')
    result=np.full(clc.shape,np.nan); qa=np.full(clc.shape,4,dtype=np.uint8)
    code=np.where(np.isfinite(clc)&(clc==np.floor(clc)),clc,0).astype(np.int32)
    if encoding=='index':
        code=np.where((code>=1)&(code<=44),np.array([0]+CLC3)[np.clip(code,0,44)],0)
    code=np.where((code>=100)&(code<=999),code*100,code)
    h=np.where(np.isfinite(hsg)&(hsg==np.floor(hsg)),hsg,0).astype(np.int32)
    isdual=(h>=11)&(h<=14)
    if dual=='wet': h=np.where(isdual,4,h)
    if dual=='drained': h=np.where(isdual,h-10,h)
    valid=(code>0)&(h>=1)&(h<=4)&np.isfinite(slope)&(slope>=0)
    qa[valid]=3
    variants=variants or {}
    for key in np.unique(code[valid]):
        key=int(key); lookup=ALIASES.get(key,key); cross=lookup!=key or key in (33230,51220)
        rows=table.get(lookup,[])
        # Only if explicitly requested, allow child rows for coarser categories.
        if not rows and key%100==0 and policy!='strict':
            rows=[r for k,rr in table.items() if k//100==key//100 for r in rr]; cross=bool(rows)
        pref=variants.get(str(key),variants.get(key,''))
        if pref:
            rows=[r for r in rows if r[1].startswith(pref) or (r[0]=='lt3' and ((pref.endswith(('_R','_N')) and r[1]==pref[:-2]) or (pref in ('R','N') and r[1]=='RN')))]
        for slopeclass,sm in [('lt3',slope<3),('ge3',slope>=3)]:
            cand=[r[2] for r in rows if r[0] in ('all',slopeclass)]
            if not cand: continue
            for g in range(1,5):
                vals=list(dict.fromkeys(r[g-1] for r in cand)); amb=len(vals)>1
                mask=valid&(code==key)&sm&(h==g)
                if amb and policy=='strict': continue
                if cross and policy=='strict' and key not in ALIASES: continue
                val=min(vals) if policy=='min' else max(vals) if policy=='max' else vals[0]
                result[mask]=val; qa[mask]=np.where(isdual[mask],5,0)
                if cross: qa[mask]=2
                if amb: qa[mask]=1
    return result,qa

def moisture_maps(p0,a1=ORIGINAL_FACTORS[0],b1=0,a3=ORIGINAL_FACTORS[2],b3=0,beta=1.):
    if not np.isfinite(beta) or beta<=0: raise ValueError('Beta debe ser positiva')
    valid=np.isfinite(p0); out=[]
    for j in (1,2,3):
        a=np.full(p0.shape,np.nan); a[valid]=humidity(p0[valid]*beta,j,a1,b1,a3,b3); out.append(a)
    return out
