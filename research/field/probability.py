"""Exploratory map evaluation. Polar quadrature over the same uncertainty model as analyze.grid."""
import numpy as np
from scipy.special import ndtr
from scipy.spatial import cKDTree
from analyze import PUBLIC, ROOT, vec, xy, ROT, tail, writecsv
import json

def mass(rotation_grid,theta,reach,noise=1.):
    # Sum over all 1-degree offsets and radial bins. Shift the predicted azimuth,
    # leaving the plant measurements fixed. Range is conditioned on positive distance.
    radii=np.arange(rotation_grid.shape[0]+1)*10.
    scale=noise*np.maximum(75,.25*reach)
    cdf=ndtr((radii[:,None]-reach)/scale)
    radial=(np.diff(cdf,axis=0)/(1-cdf[0]))/len(reach)
    da=np.angle(np.exp(1j*(ROT[:,None]-theta)))
    ang=np.exp(-.5*(da/np.deg2rad(15*noise))**2)
    weight=radial @ (ang/ang.sum(axis=0)).T
    corr=np.fft.irfft(np.conj(np.fft.rfft(weight))*np.fft.rfft(rotation_grid),n=360)
    return corr.sum(axis=0)/weight.sum()

def test():
    records=json.loads((PUBLIC/'maps.js').read_text().split('=',1)[1].strip().rstrip(';'))
    output={}
    table=[]
    for noise in [1.,.5,1.5]:
        groups={}
        for r in records:
            points=np.array(r['points'])[:,:2]
            a,b=np.array(r['dances']).T
            z=a+1j*b
            queries=xy(np.arange(5.,1500,10)[:,None]*vec(ROT))
            near=cKDTree(points).query(queries)[0]<=200
            scores=mass(near,np.arctan2(a,b),abs(z),noise)
            groups.setdefault(r['site'],[]).append(scores)
            if noise==1:
                table.append(dict(site=r['site'],date=r['date'],inside=r['mass'],
                                  near=float(scores[0]),baseline=float(scores.mean())))
        avg=[np.mean(v,axis=0) for v in groups.values()]
        output[str(noise)]=dict(near=float(np.mean(avg,axis=0)[0]),baseline=float(np.mean(avg)),p=tail(avg))
    for record,row in zip(records,table,strict=True):
        record.update({k:row[k] for k in ('near','baseline')})
    (PUBLIC/'maps.js').write_text('const FIELD_MAPS='+json.dumps(records,separators=(',',':'))+';\n')
    writecsv(ROOT/'map_scores.csv',table)
    (ROOT/'map_scores.json').write_text(json.dumps(output,indent=2)+'\n')
    print(output)
if __name__=='__main__':test()
