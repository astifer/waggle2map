"""Export true-colour and vegetation layers from the scientific raster arrays."""
from pathlib import Path
import base64
import io
import json
import numpy as np
from PIL import Image
from analyze import PUBLIC, HERE, data, predict, pixels


def encode(rgb):
    buf=io.BytesIO()
    Image.fromarray(np.uint8(np.clip(rgb,0,255))).save(buf,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()


def main():
    d=data()
    out,n,maps,cover=predict(d)
    layers={}
    groups={}
    for day,a in maps.items():
        idx=str(len(layers))
        rgb=255*(np.clip(a['rgb']/2800,0,1)**.67)
        green=np.stack([np.interp(a['ndvi'],[-.2,.2,.5,.75,.95],v) for v in
                        ([95,194,214,96,17],[109,147,195,137,73],[130,110,126,78,59])],axis=2)
        rgb[a['age']==0]=green[a['age']==0]=[115,112,106]
        for prior in groups:
            if np.array_equal(maps[prior]['rgb'],a['rgb']):
                idx=groups[prior]['layer']
                break
        if idx not in layers:
            layers[idx]=dict(rgb=encode(rgb),ndvi=encode(green))
        rows=[]
        for i in np.argsort(d['sec'],kind='stable'):
            if d['day'][i]!=day:
                continue
            o=d['origin'][i]
            def xy(z):
                p=pixels(o+z)+.5+.5j
                return [round(float(p.real),3),round(float(p.imag),3)]
            rows.append(dict(id=str(d['id'][i]),hive=str(d['hive'][i]),site=str(d['site'][i]),n=int(n[i]),
                             time=f"{int(d['sec'][i]//3600)%24:02d}:{int(d['sec'][i]//60)%60:02d}:{int(d['sec'][i])%60:02d}",
                             hiveXY=xy(0),target=xy(d['truth'][i]),coverage=round(float(cover['combined'][i]),4),
                             pred={k:xy(out[k][i])+[float(abs(out[k][i]-d['truth'][i]))]
                                   for k in ['single','history','image','combined']}))
        groups[day]=dict(layer=idx,rows=rows)
    (PUBLIC/'view.js').write_text('const FIELD6='+json.dumps(dict(groups=groups,layers=layers),allow_nan=False,separators=(',',':'))+';\n')
    print(len(groups),len(layers))
    if (HERE.parent.parent/'docs/web/images').is_dir():
        a=maps['20170726']
        pic=Image.fromarray(np.uint8(255*(np.clip(a['rgb']/2800,0,1)**.67)))
        pic.crop((76,60,240,160)).resize((492,300)).save(HERE.parent.parent/'docs/web/images/landscape.jpg',quality=94)


if __name__=='__main__':
    main()
