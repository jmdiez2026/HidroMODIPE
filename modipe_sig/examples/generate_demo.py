"""Synthetic example, no claim of real geographic data. Requires rasterio only to regenerate."""
from pathlib import Path
import json
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import transform
from modipe_sig.thresholds import classify, moisture_maps
from modipe_sig.routing import route
ROOT=Path(__file__).parent
N=80;X=350000;Y=4620400;D=5
r,c=np.indices((N,N));dem=700-0.18*r*D-0.045*c*D+0.7*np.sin(c/9)+.4*np.cos(r/8)
clc=np.where(c<26,323,np.where(c<53,311,333)).astype('int16');hsg=np.where(r<35,2,np.where(r<60,3,4)).astype('uint8');cap=np.zeros_like(dem);cap[35:38,8:20]=400;cap[57:60,40:51]=500

def write(name,a,dx=D):
    with rasterio.open(ROOT/name,'w',driver='GTiff',width=a.shape[1],height=a.shape[0],count=1,dtype=str(a.dtype),crs='EPSG:25830',transform=from_origin(X,Y,dx,dx),nodata=255 if str(a.dtype)=='uint8' else -9999,compress='deflate') as ds:
        ds.write(a,1);ds.update_tags(SOURCE='SINTÉTICO — solo prueba funcional')
write('demo_mdt.tif',dem.astype('float32'));write('demo_mdt25.tif',dem.reshape(16,5,16,5).mean((1,3)).astype('float32'),25);write('demo_clc.tif',clc);write('demo_hsg.tif',hsg);write('demo_capa.tif',cap.astype('float32'))
slope=np.hypot(*np.gradient(dem,D,D))*100;p,qa=classify(clc,hsg,slope);write('demo_p0_II_referencia.tif',p.astype('float32'))
maps,summary=route(dem,p,50,D,D,cap);(ROOT/'demo_balance_referencia.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
# Standard GeoJSON geographic coordinates, generated from UTM synthetic rectangles.
def rectangle(key,x0,y0,x1,y1):
    points=[(X+x0*D,Y-y0*D),(X+x1*D,Y-y0*D),(X+x1*D,Y-y1*D),(X+x0*D,Y-y1*D),(X+x0*D,Y-y0*D)]
    lon,lat=transform('EPSG:25830','EPSG:4326',[p[0] for p in points],[p[1] for p in points]);return {'type':'Feature','properties':{'id':key},'geometry':{'type':'Polygon','coordinates':[[[x,y] for x,y in zip(lon,lat)]]}}
for file,features in [('demo_zonas.geojson',[rectangle('I01',5,5,20,35),rectangle('R01',5,35,20,38),rectangle('I02',36,10,50,57),rectangle('R02',36,57,50,60)]),('demo_parcelas.geojson',[rectangle('P01',0,0,40,80),rectangle('P02',40,0,80,80)])]:
    (ROOT/file).write_text(json.dumps({'type':'FeatureCollection','features':features},indent=2),encoding='utf-8')
