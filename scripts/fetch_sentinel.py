"""Select local clear scenes, then retrieve only observation windows from Microsoft Planetary Computer."""
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import rasterio as rio
import requests
from pyproj import Transformer
from rasterio.windows import Window
from scipy.ndimage import binary_dilation
from shapely.geometry import shape, Point

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(sys.argv[1] if len(sys.argv)>1 else 'cache')
API = 'https://planetarycomputer.microsoft.com/api'
QUERY = 'collections=sentinel-2-l2a&bbox=-0.85,51.06,0.87,51.89&datetime=2017-04-01T00:00:00Z/2017-09-30T23:59:59Z&limit=1000'
BANDS = ['B02','B03','B04','B08']
HALF = 250 # at 20 m
def get(url):
    reply=requests.get(url,timeout=80)
    reply.raise_for_status()
    return reply.json()

def sites():
    with (ROOT/'docs/data/observations.csv').open() as f:
        return {(r['site'],r['date']):(float(r['lon']),float(r['lat'])) for r in csv.DictReader(f)
                if r['area']=='Rural' and r['date']<'2017-06-01' and r['bearing']}

def prepare():
    CACHE.mkdir(exist_ok=True,parents=True)
    path=CACHE/'pc.json'
    if not path.exists():
        path.write_text(json.dumps(get(API+'/stac/v1/search?'+QUERY)))
    return {s['id']:s for s in json.loads(path.read_text())['features']}

def window(s,lon,lat):
    x,y = Transformer.from_crs(4326,s['properties']['proj:epsg'],always_xy=True).transform(lon,lat)
    a=s['assets']['SCL']['proj:transform']
    col,row=round((x-a[2])/20),round((a[5]-y)/20)
    return col-HALF,row-HALF,int(a[2]+20*(col-HALF)),int(a[5]-20*(row-HALF))

def read(job):
    name,lon,lat,sid,band=job
    s=items[sid]
    out=CACHE/f'{name}-{sid}-{band}.npy'
    if out.exists():return np.load(out)
    asset=s['assets'][band]
    factor=int(20/asset['gsd'])
    i,j,_,_=window(s,lon,lat)
    win=Window(i*factor,j*factor,2*HALF*factor,2*HALF*factor)
    for attempt in range(3):
        try:
            with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT=50,
                         GDAL_NUM_THREADS='1',CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'),rio.open(asset['href']+'?'+token) as ds:
                data=ds.read(1,window=win,boundless=True,fill_value=0)
            if factor==2:
                data=((data.reshape(500,2,500,2).sum(axis=(1,3))+2)//4).astype('uint16')
            assert data.shape==(500,500)
            np.save(out,data)
            return data
        except Exception as exc:
            print(name,sid,band,type(exc).__name__,'retry',attempt,flush=True)
            time.sleep(1+attempt)
    raise RuntimeError('Failed to read '+sid+' '+band)

def valid(scl):
    # Exclude clouds, unclassified pixels, shadows, snow, defective and missing cells plus 60 m.
    return ~binary_dilation(~np.isin(scl,[4,5,6]),iterations=3,border_value=1)

def day(sid):
    return date.fromisoformat(items[sid]['properties']['datetime'][:10])

def select():
    jobs={}
    obs=sites()
    candidates={}
    for (name,when),(lon,lat) in obs.items():
        options={}
        for sid,s in items.items():
            if abs((day(sid)-date.fromisoformat(when)).days)>5:continue
            if not shape(s['geometry']).covers(Point(lon,lat)):continue
            col,row,*_=window(s,lon,lat)
            margin=min(col,row,5490-500-col,5490-500-row)
            # Prefer a tile with space for the whole search area for overlapping granules.
            key=s['properties']['datetime'][:10]
            options[key]=max(options.get(key,(-9999,'')),(margin,sid))
        for _,sid in options.values():jobs[name,sid]=(name,lon,lat,sid,'SCL')
        candidates[name,when]=[sid for _,sid in options.values()]
    print('Cloud masks:',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        masks=dict(zip(jobs,pool.map(read,jobs.values())))
    y,x=np.ogrid[-250:250,-250:250]
    area=x*x+y*y<=225**2
    records=[]
    for (name,when),ids in sorted(candidates.items()):
        lon,lat=obs[name,when]
        options=[]
        for sid in ids:
            cover=float(valid(masks[name,sid])[area].mean())
            gap=abs((day(sid)-date.fromisoformat(when)).days)
            options.append((gap,-cover,sid))
        usable=[x for x in options if -x[1]>=.70]
        gap,neg,sid=min(usable or options or [(None,0,'')])
        print(name,when,day(sid) if sid else '-',round(-neg,2),bool(usable),flush=True)
        rec=dict(site=name,date=when,lon=lon,lat=lat,scene=sid,lag=gap,clear=-neg,used=bool(usable))
        if sid:
            s=items[sid]
            rec.update(epsg=s['properties']['proj:epsg'],left=window(s,lon,lat)[2],top=window(s,lon,lat)[3],
                       acquired=day(sid).isoformat())
        records.append(rec)
    (CACHE/'selection.json').write_text(json.dumps(records,indent=2))
    return records

def fetch(records):
    jobs=sorted({(r['site'],r['lon'],r['lat'],r['scene'],band) for r in records if r['used'] for band in BANDS})
    print('Band windows:',len(jobs),flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for k,_ in enumerate(pool.map(read,jobs),1):
            if k%8==0: print(k,'/',len(jobs),flush=True)

if __name__=='__main__':
    items=prepare()
    token=get(API+'/sas/v1/token/sentinel2l2a01/sentinel2-l2')['token']
    fetch(select())
    records=json.loads((CACHE/'selection.json').read_text())
    # Follow-up only for sites with large yellow components in the spring screen.
    follow=[]
    for r in records:
        if r['used'] and r['site'] in ('YAL','BEL','SOM'):
            tile=r['scene'].split('_')[-2]
            sid=next(x for x in items if '20170618' in x and tile in x)
            assert window(items[sid],r['lon'],r['lat'])[2:] == (r['left'],r['top'])
            r['june']=sid
            follow.extend((r['site'],r['lon'],r['lat'],sid,b) for b in BANDS+['SCL'])
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(read,follow))
    dest=ROOT/'data/satellite'
    dest.mkdir(exist_ok=True,parents=True)
    for r in records:
        if not r['used']:continue
        arrays={}
        for key in ['scene','june']:
            if key not in r:continue
            for band in BANDS+['SCL']:
                arrays[key+'_'+band]=np.load(CACHE/f"{r['site']}-{r[key]}-{band}.npy")
        np.savez_compressed(dest/(r['site']+'.npz'),**arrays)
    (ROOT/'docs/data/satellite/scenes.json').write_text(json.dumps(records,indent=2))
