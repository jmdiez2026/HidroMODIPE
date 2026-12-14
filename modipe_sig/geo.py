"""GDAL raster I/O for QGIS. Rasters are aligned in a metric CRS, NoData never becomes zero."""
from dataclasses import dataclass
import math, json, os
from pathlib import Path
import numpy as np
from osgeo import gdal, osr, ogr

NODATA=-9999.0
MAX_CELLS=5_000_000

def open_raster(source):
    source=str(source)
    if source.startswith(('https://','http://')): source='/vsicurl/'+source
    if source.startswith(('wms:','WMS:')): raise ValueError('WMS es imagen de visualización: use un ráster numérico, WCS o vector CLC.')
    ds=gdal.Open(source,gdal.GA_ReadOnly)
    if ds is None or ds.RasterCount==0: raise ValueError(f'No se puede abrir ráster numérico: {source}')
    if not ds.GetProjection(): raise ValueError('Ráster sin CRS: asígnelo antes de calcular.')
    return ds

def metric(wkt):
    s=osr.SpatialReference(); s.ImportFromWkt(wkt)
    if not s.IsProjected() or abs(s.GetLinearUnits()-1)>1e-8: raise ValueError('Seleccione un CRS proyectado en metros, por ejemplo ETRS89 / UTM 30N.')
    return s

@dataclass(frozen=True)
class Grid:
    wkt: str
    xmin: float
    ymin: float
    xmax: float
    ymax: float
    nx: int
    ny: int
    def __post_init__(self):
        metric(self.wkt)
        if self.nx<=0 or self.ny<=0 or self.nx*self.ny>MAX_CELLS: raise ValueError(f'Malla vacía o > {MAX_CELLS:,} celdas. Recorte la extensión o aumente el píxel.')
    @property
    def dx(self): return (self.xmax-self.xmin)/self.nx
    @property
    def dy(self): return (self.ymax-self.ymin)/self.ny
    @property
    def bounds(self): return (self.xmin,self.ymin,self.xmax,self.ymax)
    @property
    def gt(self): return (self.xmin,self.dx,0,self.ymax,0,-self.dy)
    @classmethod
    def from_extent(cls,wkt,xmin,ymin,xmax,ymax,res):
        if not math.isfinite(res) or res<=0 or xmax<=xmin or ymax<=ymin: raise ValueError('Extensión / resolución inválida')
        # Enlarge only right and top grid edges to keep the specified resolution exact.
        nx=math.ceil((xmax-xmin)/res-1e-10); ny=math.ceil((ymax-ymin)/res-1e-10)
        return cls(wkt,xmin,ymin,xmin+nx*res,ymin+ny*res,nx,ny)
    @classmethod
    def from_ds(cls,ds):
        g=ds.GetGeoTransform();
        if abs(g[2])+abs(g[4])>1e-9 or g[1]<=0 or g[5]>=0: raise ValueError('Se requiere ráster norte arriba; reproyecte primero.')
        return cls(ds.GetProjection(),g[0],g[3]+g[5]*ds.RasterYSize,g[0]+g[1]*ds.RasterXSize,g[3],ds.RasterXSize,ds.RasterYSize)

def array(ds,band=1):
    if not 1<=band<=ds.RasterCount: raise ValueError('Banda inexistente')
    b=ds.GetRasterBand(band); a=b.ReadAsArray().astype(np.float64); nd=b.GetNoDataValue()
    if nd is not None: a[a==nd]=np.nan
    mask=b.GetMaskBand().ReadAsArray(); a[mask==0]=np.nan
    a[~np.isfinite(a)]=np.nan
    return a

def align(ds,grid,resampling='near',band=1):
    # GDAL Translate selects numeric band before Warp. Do not interpolate categorical codes.
    if not 1<=band<=ds.RasterCount: raise ValueError('Banda inexistente')
    vrt=None
    try:
        if ds.RasterCount!=1 or band!=1:
            import uuid
            vrt='/vsimem/modipe_'+uuid.uuid4().hex+'.vrt'
            ds=gdal.Translate(vrt,ds,format='VRT',bandList=[band])
        out=gdal.Warp('',ds,format='MEM',dstSRS=grid.wkt,outputBounds=grid.bounds,width=grid.nx,height=grid.ny,
                      resampleAlg=resampling,outputType=gdal.GDT_Float64,dstNodata=NODATA,warpOptions=['INIT_DEST=NO_DATA'])
        if out is None: raise ValueError('No fue posible alinear el ráster')
        return array(out)
    finally:
        if vrt: ds=None;gdal.Unlink(vrt)

def memory_raster(a,grid):
    d=gdal.GetDriverByName('MEM').Create('',grid.nx,grid.ny,1,gdal.GDT_Float64)
    d.SetGeoTransform(grid.gt);d.SetProjection(grid.wkt);b=d.GetRasterBand(1);b.SetNoDataValue(NODATA);b.WriteArray(np.where(np.isfinite(a),a,NODATA));return d

def slope_percent(dem,grid):
    d=gdal.DEMProcessing('',memory_raster(dem,grid),'slope',format='MEM',slopeFormat='percent',computeEdges=True)
    if d is None: raise ValueError('Error al calcular pendientes')
    a=array(d);a[~np.isfinite(dem)]=np.nan;return a

def write(path,grid,maps,meta=None):
    path=str(path)
    if not path.lower().endswith('.tif'): raise ValueError('La salida debe ser GeoTIFF (.tif)')
    if any(np.shape(a)!=(grid.ny,grid.nx) for a in maps.values()): raise ValueError('Dimensiones de salida incoherentes')
    ds=gdal.GetDriverByName('GTiff').Create(path,grid.nx,grid.ny,len(maps),gdal.GDT_Float64,options=['TILED=YES','COMPRESS=DEFLATE','PREDICTOR=3','BIGTIFF=IF_SAFER'])
    if ds is None: raise ValueError(f'No se puede crear {path}')
    ds.SetGeoTransform(grid.gt);ds.SetProjection(grid.wkt)
    for i,(name,a) in enumerate(maps.items(),1):
        b=ds.GetRasterBand(i);b.SetDescription(name);b.SetNoDataValue(NODATA);b.WriteArray(np.where(np.isfinite(a),a,NODATA));b.FlushCache()
        if name.endswith('_mm'): b.SetUnitType('mm')
        elif name.endswith('_L'): b.SetUnitType('L')
        elif name.endswith('_m'): b.SetUnitType('m')
    if meta: ds.SetMetadata({k:json.dumps(v,ensure_ascii=True) if not isinstance(v,str) else v for k,v in meta.items()})
    ds.FlushCache();ds=None
    return path

def json_report(path,data):
    with open(path,'w',encoding='utf-8') as f: json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)


def vector_memory():
    """GDAL 3.11 merged the vector Memory driver into MEM."""
    name = 'MEM' if int(gdal.VersionInfo('VERSION_NUM')) >= 3110000 else 'Memory'
    return ogr.GetDriverByName(name).CreateDataSource('')


def rasterize_vector(source,field,grid,context):
    """Use QGIS feature source (including WFS) clipped to the rectangle; burn integer codes.
    QgsFeatureRequest destination CRS and filter rect operate in same target CRS.
    """
    from qgis.core import QgsFeatureRequest,QgsRectangle,QgsCoordinateReferenceSystem
    crs=QgsCoordinateReferenceSystem();crs.createFromWkt(grid.wkt)
    req=QgsFeatureRequest().setDestinationCrs(crs,context.transformContext())
    req.setFilterRect(QgsRectangle(*grid.bounds));req.setSubsetOfAttributes([field],source.fields())
    ogr_ds=vector_memory();s=metric(grid.wkt)
    lyr=ogr_ds.CreateLayer('zones',s,ogr.wkbUnknown);lyr.CreateField(ogr.FieldDefn('code',ogr.OFTInteger64))
    for f in source.getFeatures(req):
        if f.geometry().isEmpty(): continue
        try:
            value=float(f[field]);code=int(value)
            if value!=code: raise ValueError()
        except (ValueError,TypeError,OverflowError): raise ValueError(f'Código no entero en entidad {f.id()}')
        ft=ogr.Feature(lyr.GetLayerDefn());ft.SetField('code',code);ft.SetGeometry(ogr.CreateGeometryFromWkb(bytes(f.geometry().asWkb())));lyr.CreateFeature(ft)
    out=memory_raster(np.full((grid.ny,grid.nx),np.nan),grid)
    if gdal.RasterizeLayer(out,[1],lyr,options=['ATTRIBUTE=code'])!=0: raise ValueError('Error al rasterizar')
    return array(out)


def datasets_from_catalog(path):
    import csv
    with open(path,encoding='utf-8-sig',newline='') as f:
        entries=list(csv.DictReader(f))
    for e in entries:
        value=e.get('source','')
        if value and not value.startswith(('https://','http://','WCS:','/vsi')) and not os.path.isabs(value):
            e['source']=str(Path(path).resolve().parent/value)
    return entries


def survey_catalog(entries,grid,feedback=None):
    """Actual valid coverage by a sampling grid; never equates bounding extent with valid data."""
    groups={}; reports=[]
    for i,e in enumerate(entries):
        if feedback and feedback.isCanceled(): raise InterruptedError('Cancelado')
        try:
            res=float(e['native_m']);label=e['product'];ds=open_raster(e['source']); data=align(ds,grid,'near');mask=np.isfinite(data)
            key=(label,res);groups[key]=groups.get(key,np.zeros(mask.shape,bool))|mask
            reports.append(dict(product=label,native_m=res,source=e['source'],coverage_pct=float(mask.mean()*100),status='muestreado'))
        except Exception as exc:
            reports.append(dict(product=e.get('product',''),source=e.get('source',''),status=str(exc)))
        if feedback: feedback.setProgress(100*(i+1)/len(entries))
    totals=[]
    for (label,res),mask in sorted(groups.items(),key=lambda x:x[0][1]):
        cells=math.ceil((grid.xmax-grid.xmin)/res)*math.ceil((grid.ymax-grid.ymin)/res)
        totals.append(dict(product=label,native_m=res,coverage_pct=float(mask.mean()*100),estimated_cells=cells,estimated_uncompressed_MiB=cells*4/2**20))
    return {'products':totals,'entries':reports,'sampling_resolution_m':grid.dx,'note':'Cobertura estimada sobre malla de muestreo; no es garantía de disponibilidad fuera del catálogo suministrado.'}
