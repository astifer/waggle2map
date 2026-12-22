"""Download native 10/20 m Sentinel-2 L2A windows from Microsoft Planetary Computer."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import numpy as np
from pyproj import Transformer
import rasterio as rio
from rasterio.windows import Window
import requests
from scipy.ndimage import binary_dilation

ROOT = Path(__file__).resolve().parent
API = 'https://planetarycomputer.microsoft.com/api'
QUERY = 'collections=sentinel-2-l2a&bbox=-80.490,37.211,-80.489,37.212&datetime=2017-06-01T00:00:00Z/2017-08-03T23:59:59Z&limit=80'
BANDS = ['B02','B03','B04','B08']
def get(url):
    r = requests.get(url,timeout=60)
    r.raise_for_status()
    return r.json()

def crop(scene,band,token):
    asset = scene['assets'][band]
    x,y = Transformer.from_crs(32147,32617,always_xy=True).transform(3323437.7719548,1099312.16207727)
    assert scene['properties']['proj:epsg']==32617
    t = asset['proj:transform']
    f = int(20/t[0])
    j,i = round((x-t[2])/20)-65,round((t[5]-y)/20)-65
    win = Window(j*f,i*f,130*f,130*f)
    for _ in range(3):
        try:
            with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',GDAL_HTTP_TIMEOUT=45,GDAL_NUM_THREADS='1',
                         CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif'),rio.open(asset['href']+'?'+token) as ds:
                return ds.read(1,window=win),[t[2]+j*20,t[5]-i*20]
        except Exception:
            pass
    raise RuntimeError(scene['id']+' '+band)

def main():
    cache=Path('cache6')
    cache.mkdir(exist_ok=True)
    (ROOT/'images').mkdir(exist_ok=True)
    items=get(API+'/stac/v1/search?'+QUERY)['features']
    token=get(API+'/sas/v1/token/sentinel2l2a01/sentinel2-l2')['token']
    def read(arg):
        s,b=arg
        date=s['id'].split('_')[2][:8]
        path=cache/(date+b+'.npz')
        if not path.exists():
            a,xy=crop(s,b,token)
            np.savez_compressed(path,a=a,xy=xy)
        return np.load(path)
    def mask(s):
        obj=read((s,'SCL'))
        a=obj['a']
        valid=~binary_dilation(~np.isin(a,[4,5,6]),iterations=2)
        frac=float(valid[15:115,15:115].mean())
        print(s['id'],round(frac,4),flush=True)
        return dict(date=s['id'].split('_')[2][:8],id=s['id'],ul=obj['xy'].tolist(),clear=frac)
    with ThreadPoolExecutor(4) as pool:
        records=list(pool.map(mask,items))
        # Keep partly clear scenes. Compose previous clear pixels separately for each day.
        for r,s in zip(records,items):
            if r['clear']>=.1:
                print('bands',r['date'],flush=True)
                arrays=list(pool.map(read,[(s,b) for b in BANDS+['SCL']]))
                np.savez_compressed(ROOT/'images'/(r['date']+'.npz'),**{b:a['a'] for b,a in zip(BANDS+['SCL'],arrays)})
                r['saved']=True
    (ROOT/'scenes.json').write_text(json.dumps(records,indent=2)+'\n')

if __name__=='__main__':
    main()
