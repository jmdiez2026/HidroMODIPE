"""Hydrology, independent of QGIS. mm × m² = litres. No rounding internally."""
from dataclasses import dataclass
import math
import numpy as np

CONVENTIONS = (50.8, 50.0)
# Exact linear equivalents of the original MODIPÉ CN transformations.
ORIGINAL_FACTORS = (10 / 4.2, 1.0, 10 / 23)

def _check(x, predicate, name):
    a = np.asarray(x, dtype=float)
    if np.any(~np.isfinite(a)) or np.any(~predicate(a)):
        raise ValueError(f'{name}: valor no válido')
    return a

def p0_from_cn(cn, c=50.8):
    a = _check(cn, lambda v: (v > 0) & (v <= 100 + 1e-10), 'NC (0 < NC ≤ 100)')
    return c * (100 / np.minimum(a,100.) - 1)

def cn_from_p0(p0, c=50.8):
    a = _check(p0, lambda v: v >= 0, 'P0 (mm)')
    return 100 * c / (a + c)

def humidity(p0, j, a1=ORIGINAL_FACTORS[0], b1=0., a3=ORIGINAL_FACTORS[2], b3=0.):
    if j not in (1, 2, 3): raise ValueError('Humedad: I, II o III')
    p = _check(p0, lambda v: v >= 0, 'P0')
    if not all(math.isfinite(x) for x in (a1,b1,a3,b3)) or min(a1,a3,b1,b3)<0:
        raise ValueError('Coeficientes de humedad: deben ser finitos y no negativos')
    return p*a1+b1 if j == 1 else p*a3+b3 if j == 3 else p

def runoff(p, p0):
    p, t = np.broadcast_arrays(_check(p, lambda v:v>=0, 'P'), _check(p0, lambda v:v>=0, 'P0'))
    d = np.maximum(p-t,0.)
    return np.divide(d*d, p+4*t, out=np.zeros_like(d), where=(p>t))

def weighted_p0(p0, areas, c=50.8):
    """Equivalent to the original area-weighted CN; not arithmetic P0."""
    t = _check(p0, lambda v:v>=0, 'P0'); w = _check(areas, lambda v:v>=0, 'Áreas')
    if t.shape != w.shape or w.sum() <= 0: raise ValueError('Áreas incoherentes')
    return float(np.sum(w)/np.sum(w/(t+c))-c)

@dataclass(frozen=True)
class Unit:
    pac: float
    pi: float
    pr: float
    s1: float
    s2: float
    capacity: float
    c: float = 50.8
    # Classic [1] weighted CN vs [2] separate. Separate alternative is explicitly not original [1].
    method: str = 'classic'
    def __post_init__(self):
        if any(not math.isfinite(v) or v<0 for v in (self.pac,self.pi,self.pr,self.s1,self.s2,self.capacity)) or self.s1<=0 or self.s2<=0:
            raise ValueError('Umbrales/capacidad ≥ 0; S1 y S2 > 0')
        if self.c not in CONVENTIONS or self.method not in ('classic','separate'): raise ValueError('Método no válido')
    @property
    def pm(self): return max(0.,weighted_p0([self.pi,self.pr],[self.s1,self.s2],self.c))
    def maximum(self,p):
        if self.method=='classic' and self.pi<=self.pr:
            return float(runoff(p,self.pm))*(self.s1+self.s2)
        return float(runoff(p,self.pi))*self.s1+float(runoff(p,self.pr))*self.s2
    @property
    def limit(self):
        # For CAPA=0, take the upper end of the zero-runoff interval.
        t = self.pm if self.method=='classic' and self.pi<=self.pr else min(self.pi,self.pr)
        if self.capacity==0: return t
        lo=t; hi=max(self.pi,self.pr,1.,t+self.capacity/(self.s1+self.s2))
        while self.maximum(hi)<self.capacity: hi=2*hi+1
        for _ in range(90):
            mid=(lo+hi)/2
            if self.maximum(mid)>self.capacity: hi=mid
            else: lo=mid
        return (lo+hi)/2
    @property
    def capmin(self):
        return float(runoff(self.pi,self.pr))*self.s2 if self.pi>self.pr else 0.
    def event(self,p):
        p=float(_check(p,lambda v:v>=0,'P'))
        e1=float(runoff(p,self.pi)); vmax=self.maximum(p)
        out=max(vmax-self.capacity,0.); trapped=min(vmax,self.capacity)
        antes=p-float(runoff(p,self.pac)); pimp=p-e1
        desp=p+e1*self.s1/self.s2-out/self.s2
        prom=(self.s1*pimp+self.s2*desp)/(self.s1+self.s2)
        if desp < -1e-8: raise ValueError('Disponibilidad negativa: revisar hipótesis y parámetros')
        return dict(P_mm=p,ANTES_mm=antes,PIMP_mm=pimp,DESP_mm=desp,PROM_mm=prom,
                    Es1_L=e1*self.s1,Es2_L=out,CAPAL_L=vmax,CAPMIN_L=self.capmin,
                    almacenado_L=trapped,P2_mm=self.limit,NEQ=float(cn_from_p0(self.limit,self.c)),
                    P1_mm=self.pi,PR_mm=self.pr,PAC_mm=self.pac,P0medio_mm=self.pm,
                    altura_min_mm=vmax/self.s2,DESP_max_mm=p+e1*self.s1/self.s2,
                    residual_L=p*(self.s1+self.s2)-pimp*self.s1-desp*self.s2-out)

def make_unit(values, input_kind, j, s1,s2,capacity,c=50.8,method='classic',a1=ORIGINAL_FACTORS[0],b1=0,a3=ORIGINAL_FACTORS[2],b3=0):
    v = p0_from_cn(values,c) if input_kind=='cn' else _check(values,lambda x:x>=0,'P0')
    t=humidity(v,j,a1,b1,a3,b3)
    return Unit(*map(float,t),s1,s2,capacity,c,method)

def virtual_events(pm, mm, dm, case, growing):
    """Manual §3.13: weighted (possibly fractional) virtual storms; no time simulation."""
    if dm!=int(dm) or not 0<=dm<=31 or not all(math.isfinite(x) for x in (pm,mm)) or min(pm,mm)<0 or mm>pm:
        raise ValueError('Terna mensual no válida')
    dm=int(dm)
    if dm==0:
        if pm!=0 or mm!=0: raise ValueError('Mes sin lluvia incoherente')
        return [],0.,1
    if mm<=0 or pm>dm*mm+1e-9 or (dm==1 and abs(pm-mm)>1e-9): raise ValueError('Pm, Mm, Dm incompatibles')
    pv1=(pm-mm)/(dm-1) if dm>1 else 0.
    if case==1: p5=pm/12
    elif case==2: p5=7*pm/12
    elif case==3: p5=pm/12+mm/4+pv1 if dm>5 else pm/3
    else: raise ValueError('Caso 1, 2 o 3')
    a,b=(35.5,53) if growing else (12.5,28)
    j=1 if p5<a else 2 if p5<=b else 3
    e=[(mm,1.)]
    if dm==2: e.append((pm-mm,1.))
    elif dm>2:
        n2=(pm-mm)/mm
        if case==1: e.append((pv1,dm-1.))
        elif case==2: e.append((mm,n2))
        else: e.extend([(pv1,(dm-1-n2)/2),((mm+pv1)/2,n2)])
    e=[(p,n) for p,n in e if p>0 and n>0]
    if not math.isclose(sum(p*n for p,n in e),pm,abs_tol=1e-7): raise ArithmeticError('No cierra la lluvia mensual')
    return e,p5,j


def inverse_runoff(p, e):
    """P0 that reproduces a given event runoff; not a universal equivalent parameter."""
    if not 0<=e<=p: raise ValueError('E fuera de 0..P')
    if e==0: return p # only lower bound
    return max(0.,p+2*e-math.sqrt(e*(5*p+4*e)))
