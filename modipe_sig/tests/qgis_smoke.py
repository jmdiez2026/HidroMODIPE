"""Execute in QGIS Python console, AFTER enabling MODIPÉ-SIG.
from modipe_sig.tests.qgis_smoke import run
run()
Outputs go to a new temporary directory. Tests actual processing registration, GDAL, CRS and demo.
"""
def run():
    import tempfile,json
    from pathlib import Path
    from qgis.core import QgsApplication,QgsProcessingFeedback,QgsRasterLayer,QgsVectorLayer
    import processing
    root=Path(__file__).resolve().parents[1];ex=root/'examples';out=Path(tempfile.mkdtemp(prefix='modipe_test_'))
    feedback=QgsProcessingFeedback()
    ids=['clasico','umbrales','d8','zonas','catalogo','presupuesto','wcs','recortar','microcuencas','mosaico']
    assert all(QgsApplication.processingRegistry().algorithmById('modipe_sig:'+i) is not None for i in ids),'Registro incompleto'
    def call(key,p): return processing.run('modipe_sig:'+key,p,feedback=feedback)
    a=call('clasico',{'MODE':0,'PAC':80,'PI':80,'PR':70,'S1':8,'S2':2,'CAPA':100,'P':50,'J':0,'OUT':str(out/'clasico.csv'),'REPORT':str(out/'clasico.json')})
    m=json.loads((out/'clasico.json').read_text(encoding='utf-8'));assert abs(m['totales']['PROM_mm']-50)<1e-8
    r=call('umbrales',{'CRS':'EPSG:25830','EXTENT':'350000,350400,4620000,4620400 [EPSG:25830]','RES':5,'CLC':str(ex/'demo_clc.tif'),'HSG':str(ex/'demo_hsg.tif'),'DEM':str(ex/'demo_mdt.tif'),'P0':str(out/'p0.tif'),'NC':str(out/'nc.tif'),'QA':str(out/'qa.tif'),'REPORT':str(out/'qa.json')})
    report=json.loads((out/'qa.json').read_text(encoding='utf-8'));assert report['cobertura_pct']==100
    q=call('d8',{'DEM':str(ex/'demo_mdt.tif'),'PARAM':str(out/'p0.tif'),'MODE':0,'J':1,'P':50,'CAP':str(ex/'demo_capa.tif'),'OUT':str(out/'balance.tif'),'REPORT':str(out/'balance.json')})
    b=json.loads((out/'balance.json').read_text(encoding='utf-8'));assert abs(b['residual_L'])<1e-5 and abs(b['lluvia_L']-8e6)<1e-5
    call('zonas',{'PARAM':str(out/'p0.tif'),'ZONES':str(ex/'demo_zonas.geojson'),'ID':'id','J':1,'OUT':str(out/'zonas.csv')})
    call('microcuencas',{'ZONES':str(out/'zonas.csv'),'PAIRS':str(ex/'demo_pares.csv'),'OUT':str(out/'micro.csv'),'REPORT':str(out/'micro.json')})
    call('presupuesto',{'PARCELS':str(ex/'demo_parcelas.geojson'),'ID':'id','CRS':'EPSG:25830','DESIGN':str(ex/'demo_diseno.csv'),'PRICES':str(ex/'demo_tarifas_NO_OFICIALES.csv'),'OUT':str(out/'budget.csv'),'REPORT':str(out/'budget.json')})
    import csv
    with (out/'zonas.csv').open(encoding='utf-8-sig', newline='') as stream:
        zones = {r['id']:int(r['celdas_validas']) for r in csv.DictReader(stream)}
    assert zones == {'I01':450, 'R01':45, 'I02':658, 'R02':42}, zones
    micro = json.loads((out/'micro.json').read_text(encoding='utf-8'))
    assert micro['unidades'] == 2 and abs(micro['residual_L']) < 1e-5
    assert json.loads((out/'budget.json').read_text(encoding='utf-8'))['PEM_eur'] == 33600
    for label, inputs, expected in [
        ('serie', {'SERIES':str(ex/'serie_manual.csv')}, 89.8),
        ('albox', {'ANNUAL':str(ex/'albox_1989.csv'), 'CASE':2}, 562.9)
    ]:
        dest=out/(label+'.json')
        call('clasico',dict(inputs,OUT=str(out/(label+'.csv')),REPORT=str(dest)))
        totals=json.loads(dest.read_text(encoding='utf-8'))['totales']
        assert abs(totals['PROM_mm']-expected) < 0.06 and abs(totals['residual_L']) < 1e-5
    from .qgis_local import run as local_checks
    local_checks(out/'local')
    print('MODIPÉ-SIG: prueba QGIS superada. Resultados:',out)
    return out
