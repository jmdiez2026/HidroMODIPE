import unittest, math
import numpy as np
from modipe_sig.core import (make_unit,Unit,p0_from_cn,cn_from_p0,humidity,runoff,weighted_p0,virtual_events,inverse_runoff)
from modipe_sig.thresholds import classify,moisture_maps,read_table
from modipe_sig.routing import route,flow_graph
from modipe_sig.budget import calculate

class Original(unittest.TestCase):
    def test_manual_example_j1(self):
        u=make_unit([80,80,70],'cn',1,8,2,100);r=u.event(50)
        for k,v in {'ANTES_mm':47.7,'PIMP_mm':47.7,'DESP_mm':59.1,'PROM_mm':50.,'CAPAL_L':14.2,'P2_mm':80.2}.items(): self.assertAlmostEqual(r[k],v,delta=.055)
        self.assertAlmostEqual(r['residual_L'],0,places=9)
    def test_manual_thresholds(self):
        for j,expected in enumerate([80.2,46.6,29.7],1):self.assertAlmostEqual(make_unit([80,80,70],'cn',j,8,2,100).limit,expected,delta=.055)
    def test_manual_series(self):
        r=[make_unit([80,80,70],'cn',j,8,2,100).event(30) for j in (1,2,3)]
        for k,v in {'ANTES_mm':74.8,'PROM_mm':89.8,'DESP_mm':149.7}.items():self.assertAlmostEqual(sum(x[k] for x in r),v,delta=.06)
        self.assertAlmostEqual(max(x['CAPAL_L'] for x in r),102.3,delta=.06)
    def test_cases_ex7(self):
        for j,v in enumerate([60.3,40.8,30.7],1):self.assertAlmostEqual(make_unit([88,90,92],'cn',j,17,3,400).limit,v,delta=.055)
        self.assertAlmostEqual(max(make_unit([88,90,92],'cn',j,17,3,400).capmin for j in (1,2,3)),.5,delta=.055)
    def test_impermeable(self):
        u=Unit(0,0,0,13.5,1.5,300);self.assertAlmostEqual(u.limit,20);r=u.event(25)
        self.assertEqual(r['Es2_L'],75);self.assertEqual(r['PROM_mm'],20);self.assertEqual(r['residual_L'],0)
    def test_branches_and_capacity_zero(self):
        self.assertAlmostEqual(Unit(10,3,5,9,1,0).limit,weighted_p0([3,5],[9,1]));self.assertEqual(Unit(10,5,3,9,1,0).limit,3)
        self.assertEqual(Unit(10,3,5,9,1,0,method='separate').limit,3)
    def test_equivalent_input(self):
        for j in (1,2,3):
            for const in (50.8,50.):
                n=[80,80,70];t=p0_from_cn(n,const);a=make_unit(n,'cn',j,8,2,100,const).event(50);b=make_unit(t,'p0',j,8,2,100,const).event(50)
                for key in a:self.assertAlmostEqual(a[key],b[key],places=9)
    def test_exact_humidity(self):
        n=np.array([5,40,70,80,93,100]);p0=p0_from_cn(n)
        np.testing.assert_allclose(humidity(p0,1),p0_from_cn(4.2*n/(10-.058*n)),atol=1e-10)
        np.testing.assert_allclose(humidity(p0,3),p0_from_cn(23*n/(10+.13*n)),atol=1e-10)
    def test_formula_edges(self):
        np.testing.assert_allclose(runoff([0,5,6,50],[0,5,6,0]),[0,0,0,50])
        self.assertEqual(float(cn_from_p0(0)),100)
        with self.assertRaises(ValueError):p0_from_cn(0)
        with self.assertRaises(ValueError):runoff(-1,5)
    def test_virtual_rain(self):
        for case in (1,2,3):
            for pm,mm,dm in [(0,0,0),(12,12,1),(18.5,12,2),(67.9,23,6),(115.5,95,4),(30,10,3)]:
                events,_,_=virtual_events(pm,mm,dm,case,True);self.assertAlmostEqual(sum(p*n for p,n in events),pm,places=8)
    def test_manual_annual(self):
        data=[(67.9,23,6),(64,35,6),(89.8,39,5),(13.7,11,3),(11.5,4.8,5),(14.7,12,4),(18.5,12,2),(30.5,28,3),(68.9,62.2,4),(115.5,95,4),(46.6,19,8),(87.1,15.5,11)]
        totals={k:0 for k in ('P_mm','ANTES_mm','DESP_mm','PROM_mm')};cap=0
        for m,(pm,mm,dm) in enumerate(data,1):
            e,p5,j=virtual_events(pm,mm,dm,3,4<=m<=9);u=make_unit([80,80,70],'cn',j,8,2,100)
            for p,n in e:
                r=u.event(p);cap=max(cap,r['CAPAL_L'])
                for key in totals:totals[key]+=r[key]*n
        for k,v in {'P_mm':628.7,'ANTES_mm':508.1,'DESP_mm':782.3,'PROM_mm':562.9}.items():self.assertAlmostEqual(totals[k],v,delta=.055)
        self.assertAlmostEqual(cap,655.7,delta=.055)
    def test_random_balance(self):
        rng=np.random.default_rng(42)
        for _ in range(100):
            pac,pi,pr=rng.uniform(0,150,3);s1,s2=rng.uniform(.1,50,2);cap,p=rng.uniform(0,300,2)
            u=Unit(pac,pi,pr,s1,s2,cap);r=u.event(p);self.assertAlmostEqual(r['residual_L'],0,places=8);self.assertGreaterEqual(r['DESP_mm'],0);self.assertAlmostEqual(u.maximum(u.limit),cap,places=7)
    def test_inverse(self):
        for t in (0,10,25,40): self.assertAlmostEqual(inverse_runoff(50,float(runoff(50,t))),t,places=8)

class RasterCore(unittest.TestCase):
    def test_lookup(self):
        p,q=classify(np.array([[311,221,221,111,323,999]]),np.array([[2,3,3,4,11,1]]),np.array([[4,2,3,0,1,0]]))
        np.testing.assert_allclose(p,[[47,19,15,1,10,np.nan]],equal_nan=True);np.testing.assert_array_equal(q,[[0,0,0,0,5,3]])
    def test_codes_index(self):
        p,_=classify([23,1],[2,4],[4,4],encoding='index');np.testing.assert_allclose(p,[47,1])
    def test_ambiguity(self):
        p,q=classify([211,211,242,231],[3,3,2,4],[4,2,4,4]);self.assertTrue(np.all(np.isnan(p)));self.assertTrue(np.all(q==3))
        p,q=classify([211,211,242,231],[3,3,2,4],[4,2,4,4],policy='first',variants={'21100':'cereal_R'});np.testing.assert_allclose(p,[10,14,15,13]);self.assertEqual(q[-1],1)
    def test_dual(self):
        for policy,expected in [('wet',23),('drained',90),('nodata',np.nan)]:
            p,q=classify([311],[11],[0],dual=policy);np.testing.assert_allclose(p,[expected],equal_nan=True)
    def test_moisture(self):
        a,b,c=moisture_maps(np.array([0,10,np.nan]));np.testing.assert_allclose(b,[0,10,np.nan],equal_nan=True);self.assertGreater(a[1],b[1]);self.assertLess(c[1],b[1])
    def test_d8_mass(self):
        z=np.array([[4.,3,2],[4,3,2],[4,3,2]]);p=np.zeros_like(z);cap=np.zeros_like(z);cap[1,2]=15
        maps,s=route(z,p,10,1,1,cap)
        self.assertEqual(s['lluvia_L'],90);self.assertEqual(s['capturada_L'],15);self.assertEqual(s['salida_L'],75);self.assertAlmostEqual(s['residual_L'],0)
        self.assertEqual(maps['recibida_L'][1,2],20)
    def test_sinks(self):
        z=np.array([[5.,5,5],[5,1,5],[5,5,5]]);p=np.zeros_like(z)
        _,s=route(z,p,10,1,1,fill=False);self.assertEqual(s['excedente_depresiones_L'],90);self.assertEqual(s['salida_L'],0)
        _,s=route(z,p,10,1,1,fill=True);self.assertEqual(s['excedente_depresiones_L'],0);self.assertEqual(s['salida_L'],90)
    def test_reinfiltration(self):
        z=np.array([[3.,2,1.]]);p=np.array([[0.,30.,0.]])
        _,s1=route(z,p,10,1,1,reinfiltrate=True);_,s2=route(z,p,10,1,1,reinfiltrate=False)
        self.assertLess(s1['salida_L'],s2['salida_L']);self.assertAlmostEqual(s1['residual_L'],0)
    def test_random_d8(self):
        r=np.random.default_rng(9);z=r.integers(0,8,(30,30)).astype(float);z[14:16,14:16]=np.nan;p=r.uniform(0,40,z.shape);cap=r.uniform(0,100,z.shape)
        for fill in (0,1):
            for reinf in (0,1):
                _,s=route(z,p,25,2,2,cap,fill=fill,reinfiltrate=reinf);self.assertAlmostEqual(s['residual_L'],0,places=7)

class Cost(unittest.TestCase):
    def test_measurement(self):
        areas={'a':10000,'b':10000};design=[dict(id='a',actuacion='microcuenca',densidad_pies_ha=1000,separacion_m=0,volumen_unidad_m3=.2,seccion_m2=0,precio_codigo='X'),dict(id='b',actuacion='subsolado',densidad_pies_ha=0,separacion_m=4,volumen_unidad_m3=0,seccion_m2=.1,precio_codigo='Y')]
        prices=[dict(codigo='X',unidad='ud',precio_eur=3,fuente='SINTÉTICA'),dict(codigo='Y',unidad='m',precio_eur=2,fuente='SINTÉTICA')];rows,s=calculate(areas,design,prices,10,5,21)
        self.assertEqual(rows[0]['excavacion_m3'],200);self.assertEqual(rows[1]['longitud_m'],2500);self.assertEqual(s['PEM_eur'],8000);self.assertEqual(s['total_eur'],11132)

if __name__=='__main__':unittest.main()
