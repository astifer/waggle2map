"""Offline exploratory comparison with 2017 Sentinel-2. Run after fetch_sentinel.py."""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image
from pyproj import Geod, Transformer
from scipy import ndimage as nd

from fetch_sentinel import valid, BANDS, ROOT

RAW=ROOT/'data'
DATA=ROOT/'docs/data'
SAT=DATA/'satellite'
WGS84=Geod(ellps='WGS84')
ANGLES=np.arange(360)
SEED=170419
TRIALS=9999


def calibrations():
    with (RAW/'calibration.csv').open() as f:
        feeder=list(csv.DictReader(f))
    t,d=np.array([(float(r['MeanDuration']),float(r['true.distance'])) for r in feeder]).T
    ids=np.array([r['HiveID']+'-'+r['BeeID'] for r in feeder])
    predictions=np.zeros_like(t)
    for bee in np.unique(ids):
        train=ids!=bee
        a,b=np.polyfit(d[train],t[train],1)
        predictions[~train]=(t[~train]-b)/a
    a,b=np.polyfit(d,t,1)
    params={'feeder':(-b/a,1/a),'wagglefit':(170,1380)}
    check=dict(n=len(t),bees=len(np.unique(ids)),min_m=float(d.min()),max_m=float(d.max()),
               cv_median_abs_m=float(np.median(abs(predictions-d))),
               old_median_abs_m=float(np.median(abs(170+1380*t-d))))
    return params,check


def masks(bands,cls):
    b,g,r,n=bands.astype(float)/10000
    ndyi=(g-b)/(g+b+1e-9)
    ndvi=(n-r)/(n+r+1e-9)
    clear=valid(cls)
    yellow=(ndyi>.3)&(ndvi>.4)&(r>.09)&(g>.12)&(b<.10)&(r>1.45*b)&(cls==4)&clear
    labels,k=nd.label(yellow)
    sizes=np.bincount(labels.ravel())
    sizes[0]=0
    return clear,sizes[labels]>=13,ndyi


def rgb(bands,path):
    x=np.stack([bands[i] for i in (2,1,0)],axis=-1)
    Image.fromarray((255*np.clip(x*3.7/10000,0,1)**.82).astype('uint8')).save(path,quality=95,subsampling=0)


def pixels(s,lon,lat):
    e,n=Transformer.from_crs(4326,s['epsg'],always_xy=True).transform(lon,lat)
    return (e-s['left'])/20,(s['top']-n)/20


def distances(mask):
    return nd.distance_transform_edt(~mask)*20 if mask.any() else np.full(mask.shape,np.inf)


def evaluate_site(s,rows,params,results):
    name=s['site']
    data=np.load(RAW/'satellite'/(name+'.npz'))
    bands=np.stack([data['scene_'+b] for b in BANDS])
    clear,yellow,ndyi=masks(bands,data['scene_SCL'])
    rgb(bands,SAT/(name+'.jpg'))
    overlay=np.zeros((500,500,4),dtype='uint8')
    overlay[~clear]=[85,94,128,182]
    overlay[yellow]=[255,227,0,217]
    Image.fromarray(overlay).save(SAT/(name+'-mask.png'))
    target=distances(yellow)
    edge=nd.distance_transform_edt(clear)*20
    item=dict(s,origin=pixels(s,s['lon'],s['lat']),ha=round(.04*int(yellow.sum()),2),
              patches=int(nd.label(yellow)[1]),models={})
    if 'june' in s:
        summer=np.stack([data['june_'+b] for b in BANDS])
        rgb(summer,SAT/(name+'-june.jpg'))
        ok,same,ndyi2=masks(summer,data['june_SCL'])
        area=yellow&ok
        item['repeat']=dict(n=int(area.sum()),left=int((area&same).sum()),
                            spring=float(np.median(ndyi[area])),june=float(np.median(ndyi2[area])))
    for key,(offset,slope) in params.items():
        values=[]
        local=[]
        for r in rows:
            distance=offset+slope*float(r['seconds'])
            entry=dict(site=name,id=int(r['id']),date=r['date'],image=s['acquired'],model=key,
                       seconds=float(r['seconds']),bearing=float(r['bearing']),metres=round(distance,1))
            if distance<0 or distance>4500:
                entry['status']='range'
            else:
                lon,lat,_=WGS84.fwd(np.full(360,s['lon']),np.full(360,s['lat']),
                                   ANGLES+float(r['bearing']),np.full(360,distance))
                x,y=pixels(s,lon,lat)
                i,j=y.astype(int),x.astype(int)
                assert i.min()>=0 and j.min()>=0 and i.max()<500 and j.max()<500
                quality=edge[i,j]
                good=quality>200
                near=target[i,j]
                values.append((quality,near,distance))
                entry.update(x=round(x[0],2),y=round(y[0],2),lon=round(lon[0],6),lat=round(lat[0],6),
                             status=('hit' if near[0]<=200 else 'miss') if good[0] else 'masked',
                             nearest_m=round(near[0]) if good[0] and np.isfinite(near[0]) else None,
                             control=float(np.mean(near[good]<=200)) if good.any() else None)
            local.append(entry)
        item['models'][key]=local
        results[key][name]=values
    return item


def compare(values,radius,margin=200,limit=False):
    # All dances at a site rotate together. A masked direction contributes zero residual.
    rng=np.random.default_rng(SEED)
    null=np.zeros(TRIALS)
    n,success,expected,eligible=0,0,0.,0
    sites=[]
    for name,records in values.items():
        if limit:records=[x for x in records if 55<=x[2]<=622]
        if not records:continue
        valid_cells=np.stack([v>margin for v,_,_ in records])
        near=np.stack([d for _,d,_ in records])<=radius
        denom=valid_cells.sum(axis=1)
        ref=(valid_cells&near).sum(axis=1)/np.maximum(1,denom)
        residual=((near-ref[:,None])*valid_cells).sum(axis=0)
        null+=residual[rng.integers(0,360,size=TRIALS)]
        ok=valid_cells[:,0]
        eligible+=len(ok)
        n+=int(ok.sum())
        success+=int(near[ok,0].sum())
        expected+=float(ref[ok].sum())
        if (ref>0).any():sites.append(name)
    obs=success-expected
    return dict(radius=radius,in_range=eligible,n=n,hits=success,expected=expected,
                rate=success/n,baseline=expected/n,informative=sites,
                p=float((1+(null>=obs-1e-9).sum())/(TRIALS+1)))


def main():
    params,check=calibrations()
    scenes=json.loads((SAT/'scenes.json').read_text())
    with (DATA/'observations.csv').open() as f:
        obs=[r for r in csv.DictReader(f) if r['area']=='Rural' and r['date']<'2017-06-01' and r['bearing']]
    stats={k:{} for k in params}
    items=[]
    for s in scenes:
        if s['used']:
            items.append(evaluate_site(s,[r for r in obs if (r['site'],r['date'])==(s['site'],s['date'])],params,stats))
    report=dict(params=params,calibration=check,available=len(obs),sessions=len(scenes),sites=items,
                summary={k:[compare(v,r) for r in (200,100,0)] for k,v in stats.items()})
    report['sensitivity']={k:dict(center_only=compare(v,200,0),within_feeders=compare(v,200,200,True),
                                   without_BEL=compare({i:a for i,a in v.items() if i!='BEL'},200),
                                   without_SOM=compare({i:a for i,a in v.items() if i!='SOM'},200))
                           for k,v in stats.items() if k=='feeder'}
    allrows=[r for item in items for model in item['models'].values() for r in model]
    with (SAT/'matches.csv').open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in allrows for k in r)))
        out.writeheader()
        out.writerows(allrows)
    payload=json.dumps(report,indent=2,allow_nan=False)
    (SAT/'report.json').write_text(payload)
    (SAT/'report.js').write_text('const SATELLITE='+payload+';\n')
    print(check,params,len(obs))
    for s in items:
        print(s['site'],s['ha'],s.get('repeat'),len(s['models']['feeder']))
    print(json.dumps(report['summary'],indent=1))

if __name__=='__main__':
    main()
