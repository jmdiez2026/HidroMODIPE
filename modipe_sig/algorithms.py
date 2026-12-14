"""QGIS Processing interface. Every algorithm is usable through the toolbox and batch models."""
import csv, json, math, os
from pathlib import Path
import numpy as np
from qgis.core import (QgsProcessing, QgsProcessingAlgorithm, QgsProcessingProvider,
    QgsProcessingException,QgsProcessingParameterNumber,QgsProcessingParameterEnum,
    QgsProcessingParameterString,QgsProcessingParameterFile,QgsProcessingParameterFileDestination,
    QgsProcessingParameterRasterLayer,QgsProcessingParameterRasterDestination,
    QgsProcessingParameterBoolean,QgsProcessingParameterExtent,QgsProcessingParameterCrs,
    QgsProcessingParameterFeatureSource,QgsProcessingParameterField,QgsProcessingParameterFolderDestination,
    QgsCoordinateReferenceSystem,QgsProcessingOutputNumber,QgsProcessingOutputString)
from qgis.PyQt.QtGui import QIcon
from . import core, thresholds, routing
from . import geo

ROOT=Path(__file__).parent
NUM=QgsProcessingParameterNumber
GROUP='MODIPÉ-SIG'


def csv_out(path,rows):
    if not rows: raise ValueError('No hay resultados para exportar')
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
    return path

def csv_in(path):
    with open(path,'r',encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

class Base(QgsProcessingAlgorithm):
    ID='base'; TITLE='Base'; HELP=''
    def name(self): return self.ID
    def displayName(self): return self.TITLE
    def group(self): return GROUP
    def groupId(self): return 'modipe'
    def shortHelpString(self): return self.HELP
    def createInstance(self): return type(self)()
    def icon(self): return QIcon(str(ROOT/'icon.svg'))
    def n(self,key,label,default,minv=0.,maxv=1e12,integer=False):
        self.addParameter(NUM(key,label,type=NUM.Integer if integer else NUM.Double,defaultValue=default,minValue=minv,maxValue=maxv))
    def en(self,key,label,options,default=0): self.addParameter(QgsProcessingParameterEnum(key,label,options=options,defaultValue=default))
    def b(self,key,label,default=False): self.addParameter(QgsProcessingParameterBoolean(key,label,defaultValue=default))
    def string(self,key,label,default='',optional=True): self.addParameter(QgsProcessingParameterString(key,label,defaultValue=default,optional=optional))
    def file(self,key,label,optional=False): self.addParameter(QgsProcessingParameterFile(key,label,extension='csv',optional=optional))
    def outcsv(self,key,label): self.addParameter(QgsProcessingParameterFileDestination(key,label,fileFilter='CSV (*.csv)'))
    def outjson(self,key,label): self.addParameter(QgsProcessingParameterFileDestination(key,label,fileFilter='JSON (*.json)'))
    def raster(self,key,label,optional=False): self.addParameter(QgsProcessingParameterRasterLayer(key,label,optional=optional))
    def outraster(self,key,label): self.addParameter(QgsProcessingParameterRasterDestination(key,label))
    def convention(self): self.en('CONV','Conversión NC ↔ P0',['MODIPÉ exacta: 5080 / (P0 + 50,8)','SNCZI aproximada: 5000 / (P0 + 50)'])
    def moisture(self):
        self.n('A1','Condición I: pendiente a₁',core.ORIGINAL_FACTORS[0],0,100)
        self.n('B1','Condición I: ordenada b₁ (mm)',0,0,1000)
        self.n('A3','Condición III: pendiente a₃',core.ORIGINAL_FACTORS[2],0,100)
        self.n('B3','Condición III: ordenada b₃ (mm)',0,0,1000)
    def extent_params(self):
        self.addParameter(QgsProcessingParameterCrs('CRS','CRS métrico de cálculo',defaultValue='EPSG:25830'))
        self.addParameter(QgsProcessingParameterExtent('EXTENT','Rectángulo de trabajo (dibujar en lienzo de QGIS)',optional=False))
        self.n('RES','Tamaño de píxel (m); p. ej. 0,5 / 2 / 5 / 25 / 100',5,.1,10000)
    def D(self,p,k,c): return self.parameterAsDouble(p,k,c)
    def I(self,p,k,c): return self.parameterAsInt(p,k,c)
    def E(self,p,k,c): return self.parameterAsEnum(p,k,c)
    def S(self,p,k,c): return self.parameterAsString(p,k,c)
    def B(self,p,k,c): return self.parameterAsBool(p,k,c)
    def F(self,p,k,c): return self.parameterAsFile(p,k,c)
    def O(self,p,k,c): return self.parameterAsFileOutput(p,k,c)
    def R(self,p,k,c): return self.parameterAsOutputLayer(p,k,c)
    def conv(self,p,c): return core.CONVENTIONS[self.E(p,'CONV',c)]
    def hum(self,p,c): return [self.D(p,k,c) for k in ('A1','B1','A3','B3')]
    def grid(self,p,c):
        crs=self.parameterAsCrs(p,'CRS',c); ext=self.parameterAsExtent(p,'EXTENT',c,crs)
        if ext.isEmpty() or not crs.isValid(): raise ValueError('Seleccione una extensión y CRS válidos')
        return geo.Grid.from_extent(crs.toWkt(),ext.xMinimum(),ext.yMinimum(),ext.xMaximum(),ext.yMaximum(),self.D(p,'RES',c))
    def ds(self,p,k,c,remote=None,optional=False):
        layer=self.parameterAsRasterLayer(p,k,c)
        url=self.S(p,remote,c).strip() if remote else ''
        if layer and url: raise ValueError(f'Utilice una sola fuente para {k} (capa o URL)')
        if layer:
            if layer.providerType()!='gdal': raise ValueError(f'{k}: seleccione ráster numérico GDAL o use una URL WCS/COG')
            return geo.open_raster(layer.source())
        if url: return geo.open_raster(url)
        if optional:return None
        raise ValueError(f'Falta la fuente: {k}')
    def cancel(self,f):
        if f.isCanceled(): raise InterruptedError('Cancelado')
    def processAlgorithm(self,p,c,f):
        try: return self._execute(p,c,f)
        except (ValueError,ArithmeticError,OSError,RuntimeError,InterruptedError,KeyError,TypeError) as e: raise QgsProcessingException(str(e)) from e

class Classic(Base):
    ID='clasico';TITLE='01 · MODIPÉ clásico: aguacero, serie o año'
    HELP=('Reimplementación de las ecuaciones del manual 2.0 §3.7 y §3.13. Valores de entrada en condición II. '
          'En modo P0 se calcula también NC; en modo NC se calcula P0. El método original conserva la media ponderada de NC para NI≥NR. '
          'CSV de serie: P,J (mm,1–3). CSV anual: mes,Pm,Mm,Dm,vegetativo (1/0); seleccione caso I/II/III. '
          'Si se proporciona un CSV, prevalece sobre el aguacero manual. Se supone vaciado entre episodios. '
          'Resultados CSV por episodio y resumen JSON; P2 y CAPMIN por humedad. El modelo no comprueba estabilidad ni caudal de aliviadero.')
    def initAlgorithm(self,config=None):
        self.en('MODE','Parámetros de entrada',['NC en condición II (manual original)','P0 en condición II (mm)'])
        for k,l,v in [('PAC','Ladera actual (NC o P0)',80),('PI','Impluvio (NC o P0)',80),('PR','Recepción (NC o P0)',70),('S1','S1: impluvio (m²)',8),('S2','S2: recepción (m²)',2),('CAPA','CAPA: microembalse (L)',100),('P','Precipitación aislada (mm)',50)]: self.n(k,l,v)
        self.en('J','Humedad antecedente del aguacero',['I · seca','II · media','III · húmeda'],0)
        self.convention();self.moisture()
        self.en('METHOD','Agregación de escorrentía',['Original MODIPÉ (ramas [1] y [2])','Suma independiente de escorrentías (alternativa experimental)'])
        self.file('SERIES','CSV serie de aguaceros (opcional)',True);self.file('ANNUAL','CSV de ternas mensuales (opcional)',True)
        self.en('CASE','Aguaceros virtuales: caso',['I · mínima escorrentía','II · máxima escorrentía','III · intermedia'],2)
        self.outcsv('OUT','Resultados por episodio');self.outjson('REPORT','Resumen y parámetros de las tres humedades')
    def _execute(self,p,c,f):
        mode=['cn','p0'][self.E(p,'MODE',c)];conv=self.conv(p,c);hum=self.hum(p,c);method=['classic','separate'][self.E(p,'METHOD',c)]
        vals=[self.D(p,k,c) for k in ('PAC','PI','PR')];s1,s2,cap=[self.D(p,k,c) for k in ('S1','S2','CAPA')]
        units={j:core.make_unit(vals,mode,j,s1,s2,cap,conv,method,*hum) for j in (1,2,3)}
        if not 1<=s1+s2<=500: f.pushWarning('Manual §3.8: la unidad sistematizada recomendada ocupa 1–500 m².')
        series=self.F(p,'SERIES',c);annual=self.F(p,'ANNUAL',c);events=[];months=[]
        if series and annual: raise ValueError('Elija una serie o un año, no ambos')
        if series:
            events=[(i+1,float(r['P']),int(r['J']),1.) for i,r in enumerate(csv_in(series))]
        elif annual:
            rr=csv_in(annual)
            if len(rr)!=12 or len({int(r['mes']) for r in rr})!=12 or set(int(r['mes']) for r in rr)!=set(range(1,13)): raise ValueError('Se requieren 12 meses únicos, 1..12')
            for r in sorted(rr,key=lambda v:int(v['mes'])):
                m=int(r['mes']);g=int(r['vegetativo']);
                if g not in (0,1): raise ValueError('vegetativo debe ser 0 o 1')
                ev,p5,j=core.virtual_events(float(r['Pm']),float(r['Mm']),float(r['Dm']),self.E(p,'CASE',c)+1,bool(g))
                months.append(dict(mes=m,P5_mm=p5,J=j,aguaceros_virtuales=ev));events.extend((m,pp,j,n) for pp,n in ev)
            if not events: events=[(0,0.,2,1.)]
        else: events=[(1,self.D(p,'P',c),self.E(p,'J',c)+1,1.)]
        rows=[]
        for k,(label,rain,j,weight) in enumerate(events):
            self.cancel(f)
            if j not in units: raise ValueError('J debe ser 1, 2 o 3')
            r=units[j].event(rain);rows.append(dict(episodio=k+1,mes_o_indice=label,J=j,peso=weight,**r));f.setProgress(100*(k+1)/len(events))
        sums={key:sum(r[key]*r['peso'] for r in rows) for key in ('P_mm','ANTES_mm','PIMP_mm','DESP_mm','PROM_mm','Es1_L','Es2_L','almacenado_L','residual_L')}
        sums['CAPAL_max_L']=max(r['CAPAL_L'] for r in rows);sums['CAPMIN_diseno_L']=max(u.capmin for u in units.values());sums['numero_episodios_ponderado']=sum(r['peso'] for r in rows if r['P_mm']>0)
        for j,u in units.items():
            if cap<u.capmin: f.pushWarning(f'Humedad {j}: CAPA < CAPMIN ({u.capmin:.3f} L).')
        params=[dict(J=j,PAC=u.pac,P1=u.pi,PR=u.pr,P0medio=u.pm,P2=u.limit,CAPMIN=u.capmin,NAC=float(core.cn_from_p0(u.pac,conv)),NI=float(core.cn_from_p0(u.pi,conv)),NR=float(core.cn_from_p0(u.pr,conv)),NEQ=float(core.cn_from_p0(u.limit,conv))) for j,u in units.items()]
        out=self.O(p,'OUT',c);report=self.O(p,'REPORT',c);csv_out(out,rows)
        geo.json_report(report,dict(modelo=method,entrada=mode,datos=vals,S1_m2=s1,S2_m2=s2,CAPA_L=cap,constante=conv,humedad=hum,totales=sums,parametros=params,meses=months,nota='El volumen capturado se considera disponible para infiltración posterior, no se simula el tiempo.'))
        f.pushInfo('CAPAL máxima: {:.3f} L | PROM total: {:.3f} mm'.format(sums['CAPAL_max_L'],sums['PROM_mm']))
        return {'OUT':out,'REPORT':report}

class ThresholdMap(Base):
    ID='umbrales';TITLE='02 · Mapas P0 y NC (CLC + HSG + MDT)'
    HELP=('Seleccione un rectángulo en el lienzo y CRS métrico. Puede usar capas ráster locales o URL COG / WCS. '
          'CLC también puede ser una capa vectorial local/WFS con código numérico. No use una imagen WMS para el álgebra. '
          'La tabla CLC2000 se incluye como CSV modificable; para CLC moderno se documenta la correspondencia. '
          'Ambigüedades: estricta=NoData; primera/mínima/máxima permiten calcular con bandera QA. '
          'Bandas de P0 y NC: 1=II, 2=I, 3=III. QA: 0 exacto; 1 ambigüedad resuelta; 2 correspondencia; 3 sin regla; 4 dato inválido; 5 suelo dual. '
          'El MDT se alinea al tamaño seleccionado antes de calcular la pendiente; para mayor fidelidad se recomienda pendiente nativa externa. '
          'NoData se conserva. Resolución de salida no equivale a precisión de CLC/HYSOGs. Límite de 5 millones de celdas.')
    def initAlgorithm(self,config=None):
        self.extent_params()
        self.raster('CLC','CORINE: ráster de códigos (opcional si vector o URL)',True);self.string('CLC_URL','CORINE URL COG / WCS (opcional)')
        self.addParameter(QgsProcessingParameterFeatureSource('CLC_VECTOR','CORINE vectorial / WFS (opcional)',types=[QgsProcessing.TypeVectorPolygon],optional=True))
        self.addParameter(QgsProcessingParameterField('CLC_FIELD','Campo numérico de código CLC',parentLayerParameterName='CLC_VECTOR',optional=True))
        self.en('ENC','Codificación CORINE',['Código 3 o 5 cifras (p. ej. 311 / 31100)','Índice europeo 1–44'])
        self.raster('HSG','Grupos de suelo A=1, B=2, C=3, D=4 (opcional si URL)',True);self.string('HSG_URL','HSG URL GeoTIFF/COG (opcional)')
        self.en('DUAL','HYSOGs: grupos duales 11–14',['Sin drenaje: D','Drenados: A/B/C/D','Excluir (NoData)'])
        self.raster('DEM','MDT (opcional si pendiente o URL)',True);self.string('DEM_URL','MDT URL COG o WCS (opcional)')
        self.raster('SLOPE','Pendiente (%) ya calculada (opcional)',True)
        self.file('TABLE','Tabla CSV propia (opcional)',True)
        self.en('POLICY','Cuando el código admite varios valores',['Estricto: NoData','Primera fila de la tabla (decisión explícita)','Mínimo P0 (conservador, incluida clase hija)','Máximo P0 (optimista, incluida clase hija)'],0)
        self.string('VARIANTS','Variantes JSON por código 5 cifras; p. ej. {"21100":"cereal_R"}', '{}')
        self.n('BETA','Factor β adicional (1 = sin calibración)',1,.0001,100);self.convention();self.moisture()
        self.outraster('P0','Umbrales P0 (3 bandas, mm)');self.outraster('NC','Números de curva (3 bandas)')
        self.outraster('QA','Control de calidad (banda 1) y pendiente % (banda 2)');self.outjson('REPORT','Metadatos y calidad')
    def _execute(self,p,c,f):
        grid=self.grid(p,c);f.pushInfo(f'Malla: {grid.nx} × {grid.ny} celdas, {grid.dx:g} m')
        v=self.parameterAsSource(p,'CLC_VECTOR',c);clc_ds=self.ds(p,'CLC',c,'CLC_URL',True)
        if v and clc_ds: raise ValueError('Elija CLC ráster o vector, no ambos')
        if v:
            field=self.S(p,'CLC_FIELD',c)
            if not field: raise ValueError('Seleccione el campo CLC')
            clc=geo.rasterize_vector(v,field,grid,c)
        elif clc_ds: clc=geo.align(clc_ds,grid,'near')
        else: raise ValueError('Falta CORINE')
        f.setProgress(15);self.cancel(f)
        hsg=geo.align(self.ds(p,'HSG',c,'HSG_URL'),grid,'near');f.setProgress(30);self.cancel(f)
        sl=self.ds(p,'SLOPE',c,optional=True);dem=self.ds(p,'DEM',c,'DEM_URL',True)
        if sl is not None: slope=geo.align(sl,grid,'bilinear');slope_source='pendiente externa (%)'
        elif dem is not None: slope=geo.slope_percent(geo.align(dem,grid,'bilinear'),grid);slope_source='MDT alineado'
        else: raise ValueError('Falta MDT o pendiente en porcentaje')
        f.setProgress(45);self.cancel(f)
        table=self.F(p,'TABLE',c) or str(thresholds.DEFAULT_TABLE);policy=['strict','first','min','max'][self.E(p,'POLICY',c)];dual=['wet','drained','nodata'][self.E(p,'DUAL',c)]
        variants=json.loads(self.S(p,'VARIANTS',c) or '{}')
        if not isinstance(variants,dict) or any(not isinstance(x,str) for x in variants.values()): raise ValueError('Variantes: objeto JSON de cadenas')
        raw,qa=thresholds.classify(clc,hsg,slope,thresholds.read_table(table),['codes','index'][self.E(p,'ENC',c)],dual,policy,variants)
        f.setProgress(70);self.cancel(f)
        beta=self.D(p,'BETA',c);conv=self.conv(p,c);hum=self.hum(p,c);dry,mid,wet=thresholds.moisture_maps(raw,*hum,beta=beta)
        meta=dict(modelo='SNCZI 2011 Anejo II Tabla 2; transcripción de datos con correspondencias documentadas',tabla=str(table),humedad=hum,beta=beta,constante=conv,politica=policy,dual=dual,variantes=variants,pendiente=slope_source,res_m=grid.dx,bandas='II,I,III',nota='No representa precisión submétrica; contraste en campo y calibración local.')
        pp=self.R(p,'P0',c);nn=self.R(p,'NC',c);qq=self.R(p,'QA',c);report=self.O(p,'REPORT',c)
        geo.write(pp,grid,{'P0_II_mm':mid,'P0_I_mm':dry,'P0_III_mm':wet},meta)
        geo.write(nn,grid,{k:np.where(np.isfinite(a),100*conv/(a+conv),np.nan) for k,a in [('NC_II',mid),('NC_I',dry),('NC_III',wet)]},meta)
        geo.write(qq,grid,{'QA':qa,'pendiente_pct':slope},meta)
        counts={str(k):int((qa==k).sum()) for k in range(6)};percent=float(np.isfinite(mid).mean()*100)
        geo.json_report(report,dict(**meta,celdas=grid.nx*grid.ny,cobertura_pct=percent,QA=counts,codigos_sin_regla=[int(k) for k in np.unique(clc[qa==3]) if np.isfinite(k)]))
        if percent<100: f.pushWarning(f'Solo {percent:.2f}% de las celdas tienen P0. Consulte QA; no se imputaron ceros.')
        if not np.isfinite(mid).any(): f.pushWarning('Sin celdas válidas. Revise codificación, solape, pendientes y variantes.')
        f.setProgress(100);return {'P0':pp,'NC':nn,'QA':qq,'REPORT':report}

class Distributed(Base):
    ID='d8';TITLE='03 · Balance volumétrico distribuido D8 (experimental)'
    HELP=('Sin tiempos de viaje ni Manning. Cada celda recibe lluvia y escorrentía aguas arriba. '
          'El modo de reinfiltración usa E(P+aporte/A,P0) una vez por episodio; la alternativa conserva E(P,P0) y transmite aportes. '
          'Almacenamiento adicional en litros por celda, no profundidad. Desbordes pasan aguas abajo. '
          'Por defecto no rellena depresiones; su excedente terminal se informa por separado. Los bordes y huecos NoData son potenciales salidas; '
          'el MDT debe abarcar toda la zona aportante. Puede activar relleno priority-flood, que altera depresiones y planicies; '
          'no lo use sobre estructuras reales sin revisión. Salidas multibanda y JSON de cierre. '
          'NC/P0 en condición II; para una banda ya corregida seleccione J=II. No es el modelo original de Andrés.')
    def initAlgorithm(self,config=None):
        self.raster('DEM','MDT de referencia en CRS métrico (m)')
        self.raster('PARAM','Ráster de P0 o NC en condición II');self.n('BAND','Banda de parámetros',1,1,1000,True)
        self.en('MODE','Tipo de ráster',['P0 (mm)','NC']);self.convention();self.moisture()
        self.en('J','Humedad antecedente',['I','II','III'],1);self.n('P','Precipitación uniforme (mm)',50)
        self.raster('RAIN','Precipitación espacial (mm, opcional; sustituye valor uniforme)',True)
        self.raster('CAP','Almacenamiento de obra (L por celda, opcional; NoData excluye)',True)
        self.n('CAP_CONST','Almacenamiento uniforme (L por celda, si no hay ráster)',0)
        self.b('REINF','Reinfiltración del aporte aguas arriba (hipótesis experimental)',True)
        self.b('FILL','Rellenar depresiones / resolver planicies (modifica conectividad)',False)
        self.outraster('OUT','Mapas D8 de balance (10 bandas)');self.outjson('REPORT','Balance global')
    def _execute(self,p,c,f):
        ds=self.ds(p,'DEM',c);grid=geo.Grid.from_ds(ds);z=geo.array(ds)
        t=geo.align(self.ds(p,'PARAM',c),grid,'near',self.I(p,'BAND',c));conv=self.conv(p,c);hum=self.hum(p,c);j=self.E(p,'J',c)+1;valid=np.isfinite(t)
        if self.E(p,'MODE',c)==1: t[valid]=core.p0_from_cn(t[valid],conv)
        t[valid]=core.humidity(t[valid],j,*hum)
        r=self.ds(p,'RAIN',c,optional=True);rain=geo.align(r,grid,'bilinear') if r else self.D(p,'P',c)
        capds=self.ds(p,'CAP',c,optional=True)
        if capds:
            # L/cell is extensive: never resample or reproject it silently.
            cg=geo.Grid.from_ds(capds);s1=geo.metric(cg.wkt);s2=geo.metric(grid.wkt)
            if (cg.nx,cg.ny)!=(grid.nx,grid.ny) or not np.allclose(cg.bounds,grid.bounds,rtol=0,atol=1e-6) or not s1.IsSame(s2): raise ValueError('CAP debe tener exactamente la misma malla/CRS que MDT. Es un volumen, no una variable intensiva.')
            cap=geo.array(capds)
        else:cap=np.full(z.shape,self.D(p,'CAP_CONST',c))
        def progress(x): self.cancel(f);f.setProgress(x)
        maps,summary=routing.route(z,t,rain,grid.dx,grid.dy,cap,self.B(p,'FILL',c),self.B(p,'REINF',c),progress)
        summary.update(J=j,convencion=conv,humedad=hum,dx_m=grid.dx,dy_m=grid.dy,nota='Extensión experimental. El excedente en depresiones no se declara infiltrado ni almacenado en CAPA. Los flujos internos no se suman como salida global.')
        if summary['excedente_depresiones_L']>0: f.pushWarning('Hay excedente en depresiones interiores. Revise MDT, almacenamiento y conectividad.')
        path=self.R(p,'OUT',c);report=self.O(p,'REPORT',c);geo.write(path,grid,maps,summary);geo.json_report(report,summary);f.setProgress(100)
        f.pushInfo(f"Balance: lluvia {summary['lluvia_L']:.3f} L, salida {summary['salida_L']:.3f} L, residual {summary['residual_L']:.3g} L")
        return {'OUT':path,'REPORT':report}

class Zones(Base):
    ID='zonas';TITLE='04 · Caracterización de impluvios, recepción y parcelas'
    HELP=('Extrae P0 y NC en cada polígono, con inclusión por centro de píxel. '
          'Se exportan media aritmética de P0, NC ponderado y P0 equivalente de esa media; '
          'además E media celda a celda y P0 equivalente solo para el aguacero indicado. '
          'Se informa área cartográfica muestreada y cobertura válida, no se inventan valores en huecos. '
          'La capa puede contener impluvios, áreas de recepción o parcelas; use un ID único. No cambia la geometría.')
    def initAlgorithm(self,config=None):
        self.raster('PARAM','Ráster de parámetros P0 o NC en condición II');self.n('BAND','Banda',1,1,1000,True)
        self.en('MODE','Tipo',['P0 (mm)','NC']);self.convention();self.moisture();self.en('J','Humedad',['I','II','III'],1);self.n('P','Aguacero de contraste (mm)',50)
        self.addParameter(QgsProcessingParameterFeatureSource('ZONES','Polígonos',types=[QgsProcessing.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterField('ID','Identificador único',parentLayerParameterName='ZONES'))
        self.outcsv('OUT','Caracterización por zona')
    def _execute(self,p,c,f):
        from qgis.core import QgsFeatureRequest,QgsRectangle,QgsCoordinateReferenceSystem
        from osgeo import ogr,gdal
        ds=self.ds(p,'PARAM',c);grid=geo.Grid.from_ds(ds);t=geo.array(ds,self.I(p,'BAND',c));conv=self.conv(p,c);valid=np.isfinite(t)
        if self.E(p,'MODE',c)==1:t[valid]=core.p0_from_cn(t[valid],conv)
        t[valid]=core.humidity(t[valid],self.E(p,'J',c)+1,*self.hum(p,c));rain=self.D(p,'P',c)
        zones=self.parameterAsSource(p,'ZONES',c);field=self.S(p,'ID',c);qcrs=QgsCoordinateReferenceSystem();qcrs.createFromWkt(grid.wkt)
        req=QgsFeatureRequest().setDestinationCrs(qcrs,c.transformContext());req.setSubsetOfAttributes([field],zones.fields())
        rows=[];seen=set();size=max(1,zones.featureCount())
        for i,feat in enumerate(zones.getFeatures(req)):
            self.cancel(f);key=str(feat[field]);geom=feat.geometry()
            if key in seen: raise ValueError('Identificador repetido: '+key)
            seen.add(key);r=dict(id=key,area_vector_m2=float(geom.area()),J=self.E(p,'J',c)+1,constante_NC=conv)
            if geom.isEmpty(): rows.append(r);continue
            bb=geom.boundingBox();x0=max(0,math.floor((bb.xMinimum()-grid.xmin)/grid.dx));x1=min(grid.nx,math.ceil((bb.xMaximum()-grid.xmin)/grid.dx));y0=max(0,math.floor((grid.ymax-bb.yMaximum())/grid.dy));y1=min(grid.ny,math.ceil((grid.ymax-bb.yMinimum())/grid.dy))
            if x1<=x0 or y1<=y0: rows.append(dict(**r,celdas=0,celdas_validas=0,estado='fuera de malla'));continue
            small=geo.Grid(grid.wkt,grid.xmin+x0*grid.dx,grid.ymax-y1*grid.dy,grid.xmin+x1*grid.dx,grid.ymax-y0*grid.dy,x1-x0,y1-y0)
            d=geo.vector_memory();layer=d.CreateLayer('zone',geo.metric(grid.wkt),ogr.wkbUnknown);ft=ogr.Feature(layer.GetLayerDefn());ft.SetGeometry(ogr.CreateGeometryFromWkb(bytes(geom.asWkb())));layer.CreateFeature(ft)
            target=geo.memory_raster(np.zeros((small.ny,small.nx)),small);gdal.RasterizeLayer(target,[1],layer,burn_values=[1]);mask=geo.array(target)==1
            sub=t[y0:y1,x0:x1];vv=sub[mask&np.isfinite(sub)];n=int(mask.sum());a=grid.dx*grid.dy
            r.update(celdas=n,celdas_validas=len(vv),area_muestreada_m2=n*a,area_valida_m2=len(vv)*a,cobertura_pct=100*len(vv)/n if n else 0)
            if len(vv):
                cn=float(np.mean(core.cn_from_p0(vv,conv)));e=float(np.mean(core.runoff(rain,vv)))
                r.update(P0_media_mm=float(vv.mean()),NC_medio=cn,P0_de_NC_medio_mm=float(core.p0_from_cn(cn,conv)),Es_media_mm=e,Es_L=e*len(vv)*a,P0_equivalente_episodio_mm=core.inverse_runoff(rain,e),equivalente_es_cota_inferior=(e==0),estado='completo' if n==len(vv) else 'parcial')
            else:r.update(estado='sin celdas válidas')
            rows.append(r);f.setProgress(min(100,100*(i+1)/size))
        out=self.O(p,'OUT',c);csv_out(out,rows);return {'OUT':out}

class Survey(Base):
    ID='catalogo';TITLE='05 · Disponibilidad MDT/COG/WCS en el rectángulo'
    HELP=('Lee un catálogo CSV de fuentes numéricas con columnas product,native_m,source. '
          'Puede incluir varios ficheros/teselas del mismo producto y enlaces HTTPS COG o WCS:URL?coverage=ID. '
          'Muestrea cobertura real de datos, no solo extensión, y agrupa teselas. '
          'El tamaño estimado es sin comprimir; la disponibilidad de productos no listados no se presupone. '
          'Puede consultar el WCS del IGN con la herramienta 07 para generar un catálogo editable. '
          'Para 0,5 y 2 m, incluya teselas o un catálogo verificado del CNIG. La detección automática de todas las teselas oficiales está pendiente.')
    def initAlgorithm(self,config=None):
        self.extent_params();self.file('CAT','CSV de catálogo de fuentes');self.outjson('REPORT','Cobertura por producto y detalle de fuentes')
    def _execute(self,p,c,f):
        grid=self.grid(p,c);entries=geo.datasets_from_catalog(self.F(p,'CAT',c))
        if not entries: raise ValueError('Catálogo vacío')
        report=self.O(p,'REPORT',c);data=geo.survey_catalog(entries,grid,f);geo.json_report(report,data)
        for r in data['products']: f.pushInfo(f"{r['product']} | {r['native_m']} m | {r['coverage_pct']:.2f}% | {r['estimated_cells']} celdas")
        return {'REPORT':report}

class Budget(Base):
    ID='presupuesto';TITLE='06 · Mediciones y presupuesto por parcelas'
    HELP=('Calcula superficies planimétricas y mediciones estimadas de microcuencas, ahoyado, subsolado, zanjas y terrazas. '
          'Cada parcela tiene ID y una fila en CSV de diseño: id,actuacion,densidad_pies_ha,separacion_m,volumen_unidad_m3,seccion_m2,precio_codigo. '
          'Actuaciones: microcuenca,ahoyado,subsolado,zanja,terraza,superficie. '
          'Tarifas CSV: codigo,unidad,precio_eur,fuente (ud,m,m3,ha,m2). La unidad selecciona la medición facturable. '
          'No se incluyen precios inventados: importar los vigentes de TRAGSA u otra fuente. '
          'Longitud aproximada por A/separación; no genera el trazado real ni calcula desmonte/terraplén del MDT. '
          'Volumen excavado es una estimación geométrica, no CAPA. Redondeo de unidades al entero superior.')
    def initAlgorithm(self,config=None):
        self.addParameter(QgsProcessingParameterFeatureSource('PARCELS','Parcelas de actuación',types=[QgsProcessing.TypeVectorPolygon]))
        self.addParameter(QgsProcessingParameterField('ID','ID de parcela',parentLayerParameterName='PARCELS'))
        self.addParameter(QgsProcessingParameterCrs('CRS','CRS de medición (metros)',defaultValue='EPSG:25830'))
        self.file('DESIGN','CSV de diseño por parcela');self.file('PRICES','CSV de tarifas verificadas')
        self.n('GG','Gastos generales (%)',0,0,100);self.n('BI','Beneficio industrial (%)',0,0,100);self.n('IVA','IVA (%)',0,0,100)
        self.outcsv('OUT','Mediciones y presupuesto');self.outjson('REPORT','Resumen económico')
    def _execute(self,p,c,f):
        from qgis.core import QgsFeatureRequest
        from .budget import calculate
        crs=self.parameterAsCrs(p,'CRS',c);geo.metric(crs.toWkt());src=self.parameterAsSource(p,'PARCELS',c);field=self.S(p,'ID',c)
        req=QgsFeatureRequest().setDestinationCrs(crs,c.transformContext());areas={}
        for feat in src.getFeatures(req):
            self.cancel(f);key=str(feat[field]);geom=feat.geometry()
            if key in areas: raise ValueError('ID de parcela duplicado: '+key)
            if geom.isEmpty() or not geom.isGeosValid(): raise ValueError('Geometría inválida: '+key)
            areas[key]=geom.area()
        rows,summary=calculate(areas,csv_in(self.F(p,'DESIGN',c)),csv_in(self.F(p,'PRICES',c)),self.D(p,'GG',c),self.D(p,'BI',c),self.D(p,'IVA',c))
        out=self.O(p,'OUT',c);report=self.O(p,'REPORT',c);csv_out(out,rows);geo.json_report(report,summary);return {'OUT':out,'REPORT':report}

class WCSCatalog(Base):
    ID='wcs';TITLE='07 · Consultar catálogo WCS del IGN (o servicio propio)'
    HELP=('Consulta GetCapabilities mediante el controlador WCS de GDAL. Exporta coberturas descubiertas con sus identificadores y URL. '
          'Los tamaños nativos se obtienen de la geotransformación si el CRS es métrico y la apertura tiene éxito. '
          'No afirma que MDT50 cm o MDT02 existan en WCS; verificar CNIG. Los productos de 100 m pueden generarse por remuestreo. '
          'El CSV resultante permite seleccionar/editar fuentes y usar la herramienta 05. No se descargan todas las coberturas completas.')
    def initAlgorithm(self,config=None):
        self.string('URL','Servidor WCS','https://servicios.idee.es/wcs-inspire/mdt',False)
        self.string('VER','Versión WCS','2.0.1',False);self.b('DETAIL','Consultar resolución de cada cobertura (puede ser lento)',True)
        self.outcsv('OUT','Catálogo descubierto')
    def _execute(self,p,c,f):
        from osgeo import gdal
        base=self.S(p,'URL',c).strip();ver=self.S(p,'VER',c).strip();query='WCS:'+base+('&' if '?' in base else '?')+'version='+ver
        ds=gdal.Open(query)
        if ds is None: raise ValueError('No se pudo consultar WCS; revise conexión o servicio')
        subs=ds.GetSubDatasets();rows=[]
        for i,(name,desc) in enumerate(subs):
            self.cancel(f);native='';status='sin consultar'
            if self.B(p,'DETAIL',c):
                try:
                    child=geo.open_raster(name);s=geo.metric(child.GetProjection());gt=child.GetGeoTransform();native=abs(gt[1]);status='CRS métrico'
                except Exception as e:status=str(e)
            rows.append(dict(product=desc,native_m=native,source=name,status=status));f.setProgress(100*(i+1)/max(1,len(subs)))
        if not rows: raise ValueError('El WCS no devolvió coberturas (o requiere otra versión)')
        out=self.O(p,'OUT',c);csv_out(out,rows);return {'OUT':out}

class Crop(Base):
    ID='recortar';TITLE='08 · Descargar / recortar ráster numérico a la malla'
    HELP=('Recorta y reproyecta un ráster local, COG HTTPS o cobertura WCS por rectángulo. '
          'Use vecino próximo para CLC/HSG/NC y bilineal para elevaciones. '
          'En COG el servidor debe admitir acceso por rangos. Para teselas puede aportar un VRT de mosaico. '
          'No modifica los originales; informa cobertura y genera GeoTIFF.')
    def initAlgorithm(self,config=None):
        self.extent_params();self.raster('INPUT','Capa ráster local (opcional si URL)',True);self.string('URL','URL COG o WCS (opcional)')
        self.n('BAND','Banda',1,1,1000,True);self.en('METHOD','Remuestreo',['Vecino próximo','Bilineal']);self.outraster('OUT','Ráster alineado');self.outjson('REPORT','Metadatos de recorte')
    def _execute(self,p,c,f):
        ds=self.ds(p,'INPUT',c,'URL');grid=self.grid(p,c);method=['near','bilinear'][self.E(p,'METHOD',c)];a=geo.align(ds,grid,method,self.I(p,'BAND',c))
        meta=dict(origen=ds.GetDescription(),res_m=grid.dx,cobertura_pct=float(np.isfinite(a).mean()*100),remuestreo=method,celdas=grid.nx*grid.ny)
        out=self.R(p,'OUT',c);report=self.O(p,'REPORT',c);geo.write(out,grid,{'valor':a},meta);geo.json_report(report,meta);f.setProgress(100);return {'OUT':out,'REPORT':report}

class Microcatchments(Base):
    ID='microcuencas';TITLE='09 · Simular microcuencas delimitadas por polígonos'
    HELP=('Utilice el CSV de caracterización de zonas (04) calculado en J=II. El CSV de relaciones contiene unidad,impluvio_id,recepcion_id,CAPA_L. '
          'Cada ID debe tener cobertura completa. Se usa P0 equivalente del NC medio para cada zona y superficie muestreada o vectorial a elección. '
          'Opcionalmente aporte un CSV 04 del escenario original (mismos ID). Sin él, se supone ladera original con los parámetros actuales del impluvio. '
          'Las microcuencas son independientes (MODIPÉ clásico); para conectividad espacial use D8. No suma zonas compartidas dos veces.')
    def initAlgorithm(self,config=None):
        self.file('ZONES','CSV 04 de zonas proyectadas (J=II)');self.file('BASE','CSV 04 de zonas originales (J=II, opcional)',True);self.file('PAIRS','CSV de relaciones impluvio–recepción')
        self.en('AREA','Superficie de cálculo',['Muestreada por celdas','Geométrica vectorial (aproximación por P0 muestreado)'])
        self.convention();self.moisture();self.en('J','Humedad',['I','II','III'],1);self.n('P','Aguacero (mm)',50);self.outcsv('OUT','Balance por unidad');self.outjson('REPORT','Balance total')
    def _execute(self,p,c,f):
        def readzones(path):
            rows=csv_in(path);dd={r['id']:r for r in rows}
            if len(rows)!=len(dd):raise ValueError('ID de zona repetido')
            return dd
        d=readzones(self.F(p,'ZONES',c));basepath=self.F(p,'BASE',c);base=readzones(basepath) if basepath else None
        conv=self.conv(p,c);hum=self.hum(p,c);j=self.E(p,'J',c)+1;rain=self.D(p,'P',c);area_key=['area_muestreada_m2','area_vector_m2'][self.E(p,'AREA',c)];pairs=csv_in(self.F(p,'PAIRS',c));rows=[];used=set();ids=set()
        for i,r in enumerate(pairs):
            self.cancel(f);uid=r['unidad'];a,b=r['impluvio_id'],r['recepcion_id']
            if uid in ids or a==b or a in used or b in used:raise ValueError('Unidad duplicada o zona compartida: '+uid)
            ids.add(uid);used.update([a,b]);cap=float(r['CAPA_L'])
            def value(dic,key):
                row=dic[key]
                if float(row['cobertura_pct'])<99.999999:raise ValueError('Cobertura incompleta: '+key)
                # NC mean avoids dependence on convention used for prior P0 equivalent.
                if int(row.get('J',2))!=2:raise ValueError('El CSV de zonas debe estar calculado en J=II')
                if abs(float(row.get('constante_NC',conv))-conv)>1e-8:raise ValueError('Seleccione la misma convención que en la caracterización de zonas')
                return float(row['P0_de_NC_medio_mm'])
            s1,s2=float(d[a][area_key]),float(d[b][area_key]);pi,pr=value(d,a),value(d,b)
            pac=core.weighted_p0([value(base,a),value(base,b)],[s1,s2],conv) if base is not None else pi
            u=core.make_unit([pac,pi,pr],'p0',j,s1,s2,cap,conv,'classic',*hum)
            rows.append(dict(unidad=uid,impluvio_id=a,recepcion_id=b,S1_m2=s1,S2_m2=s2,CAPA_L=cap,J=j,**u.event(rain)));f.setProgress(100*(i+1)/len(pairs))
        out=self.O(p,'OUT',c);report=self.O(p,'REPORT',c);csv_out(out,rows)
        total=sum(r['S1_m2']+r['S2_m2'] for r in rows);summary=dict(unidades=len(rows),area_m2=total,lluvia_L=rain*total,disponibilidad_L=sum(r['PROM_mm']*(r['S1_m2']+r['S2_m2']) for r in rows),salida_L=sum(r['Es2_L'] for r in rows),capturada_L=sum(r['almacenado_L'] for r in rows),residual_L=sum(r['residual_L'] for r in rows),baseline='CSV de situación original' if base is not None else 'supuesto PAC=P1',nota='No se comprueba solape geométrico entre ID; verificar delimitación antes de agregar.')
        geo.json_report(report,summary);return {'OUT':out,'REPORT':report}

class Mosaic(Base):
    ID='mosaico';TITLE='10 · Descargar / combinar teselas de un producto'
    HELP=('Utiliza un catálogo CSV (05/07), con product,native_m,source. Indique exactamente el product elegido. '
          'Recorta cada fuente a la malla, combina datos válidos por orden del CSV (primera fuente tiene prioridad) y conserva NoData. '
          'No mezcla resoluciones/productos sin autorización: todas las filas seleccionadas deben tener igual native_m. '
          'Para 0,5 m y 2 m introduzca enlaces o rutas de teselas CNIG previamente localizadas.')
    def initAlgorithm(self,config=None):
        self.extent_params();self.file('CAT','CSV de fuentes');self.string('PRODUCT','Nombre del producto (columna product)',optional=False);self.en('METHOD','Remuestreo',['Vecino próximo','Bilineal']);self.outraster('OUT','Mosaico recortado');self.outjson('REPORT','Metadatos y cobertura')
    def _execute(self,p,c,f):
        grid=self.grid(p,c);prod=self.S(p,'PRODUCT',c);entries=[e for e in geo.datasets_from_catalog(self.F(p,'CAT',c)) if e['product']==prod]
        if not entries:raise ValueError('Producto no encontrado en catálogo')
        native={float(e['native_m']) for e in entries}
        if len(native)!=1:raise ValueError('No mezcle resoluciones nativas dentro del mismo producto')
        m=np.full((grid.ny,grid.nx),np.nan);src=[];method=['near','bilinear'][self.E(p,'METHOD',c)]
        for i,e in enumerate(entries):
            self.cancel(f);a=geo.align(geo.open_raster(e['source']),grid,method);sel=~np.isfinite(m)&np.isfinite(a);m[sel]=a[sel];src.append(dict(source=e['source'],new_cells=int(sel.sum())));f.setProgress(100*(i+1)/len(entries))
        meta=dict(product=prod,native_m=native.pop(),res_m=grid.dx,cobertura_pct=float(np.isfinite(m).mean()*100),sources=src,remuestreo=method)
        out=self.R(p,'OUT',c);rep=self.O(p,'REPORT',c);geo.write(out,grid,{'valor':m},meta);geo.json_report(rep,meta);return {'OUT':out,'REPORT':rep}

class Provider(QgsProcessingProvider):
    def id(self): return 'modipe_sig'
    def name(self): return 'MODIPÉ-SIG'
    def longName(self): return self.name()
    def icon(self): return QIcon(str(ROOT/'icon.svg'))
    def loadAlgorithms(self):
        for cls in (Classic,ThresholdMap,Distributed,Zones,Survey,Budget,WCSCatalog,Crop,Microcatchments,Mosaic):self.addAlgorithm(cls())
