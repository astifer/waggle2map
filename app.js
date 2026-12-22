'use strict';
const $ = id => document.getElementById(id);
const fmt = (n,d=0) => n.toLocaleString('ru-RU',{maximumFractionDigits:d});
const date = s => new Date(s+'T12:00:00').toLocaleDateString('ru-RU',{day:'numeric',month:'long'});
const area = s => s==='Urban'?'Город':'Сельская местность';
const monthNames = ['Апр','Май','Июн','Июл','Авг','Сен'];
const month = r => +r.date.slice(5,7);
const groups = STUDY.landscape.sites;
const canvas=$('canvas'), ctx=canvas.getContext('2d');
const DEG=Math.PI/180, R=6371;
let hive, obs=[], site='ZSL', period=0, pollen='all', layer='rays', selected;
let slope=1.38, intercept=.17, w,h,scale,dx=0,dy=0,points=[],drag,frame;
function median(list){
 const a=list.slice().sort((a,b)=>a-b), k=Math.floor(a.length/2);
 return (a[k]+a[a.length-1-k])/2;
}
function project(lat,lon){
 return [(lon+180)/360,(1-Math.asinh(Math.tan(lat*DEG))/Math.PI)/2];
}
function locate(row){
 const km=intercept+slope*row.seconds, d=km/R, a=row.bearing*DEG, b=row.lat*DEG;
 const lat=Math.asin(Math.sin(b)*Math.cos(d)+Math.cos(b)*Math.sin(d)*Math.cos(a));
 const lon=row.lon+Math.atan2(Math.sin(a)*Math.sin(d)*Math.cos(b),Math.cos(d)-Math.sin(b)*Math.sin(lat))/DEG;
 const [u,v]=project(lat/DEG,lon),[u0,v0]=project(row.lat,row.lon);
 const world=2*Math.PI*R*Math.cos(b);
 return {...row,km,latitude:lat/DEG,longitude:lon,x:(u-u0)*world,y:(v-v0)*world};
}
function press(parent,value){
 for(const b of $(parent).querySelectorAll('button')) b.setAttribute('aria-pressed',String(b.dataset.v===value));
}
function tab(id){
 for(const b of document.querySelectorAll('nav button[data-tab]')){
  const active=b.dataset.tab===id;
  $(b.dataset.tab).hidden=!active;
  b.setAttribute('aria-pressed',String(active));
 }
 window.scrollTo(0,0);
 if(id==='atlas') resize();
}
for(const b of document.querySelectorAll('nav button[data-tab]')) b.onclick=()=>tab(b.dataset.tab);
for(const kind of ['Urban','Rural']){
 const g=document.createElement('optgroup');g.label=area(kind);
 for(const [name,row] of Object.entries(groups)) if(row.area===kind) g.append(new Option(name+' · '+area(kind).toLowerCase(),name));
 $('site').append(g);
}
function setSite(s){
 site=s;$('site').value=s;period=0;pollen='all';press('pollen',pollen);
 hive=STUDY.rows.find(r=>r.site===site);
 $('info').textContent='Англия · '+hive.lat.toFixed(4)+'° N, '+Math.abs(hive.lon).toFixed(4)+'° '+(hive.lon<0?'W':'E');
 updatePeriod();
}
function updatePeriod(){
 const records=STUDY.rows.filter(r=>r.site===site && r.bearing!==null);
 const counts=monthNames.map((_,i)=>records.filter(r=>month(r)===i+4).length);
 $('months').innerHTML=monthNames.map((name,i)=>'<button aria-pressed="'+(i+4===period)+'" '+(!counts[i]?'disabled':'')+' title="'+counts[i]+' наблюдений"><span>'+counts[i]+'</span><div style="height:'+Math.round(38*counts[i]/Math.max(...counts))+'px"></div>'+name+'</button>').join('');
 for(const [i,b] of [...$('months').children].entries()) b.onclick=()=>{period=period===i+4?0:i+4;updatePeriod()};
 $('reset').setAttribute('aria-pressed',String(!period));
 const dates=new Set(records.filter(r=>!period||period===month(r)).map(r=>r.date));
 $('day').replaceChildren(new Option('Все даты периода',''),...[...dates].sort().map(s=>new Option(date(s),s)));
 updateObs();
}
function updateObs(){
 obs=STUDY.rows.filter(r=>r.site===site && r.bearing!==null && (!period||period===month(r)) && (!$('day').value||$('day').value===r.date) && (pollen==='all'||+pollen===r.pollen)).map(locate);
 selected=null;
 $('export').disabled=!obs.length;
 $('summary').innerHTML=obs.length?'<div><strong>'+obs.length+'</strong><span class="sub">Танцев на карте</span></div><div><strong>'+fmt(median(obs.map(r=>r.km)),2)+' км</strong><span class="sub">Медиана дальности</span></div>':'<div>Нет танцев по этим фильтрам. Измените дату или выберите «Все».</div>';
 $('details').innerHTML=obs.length?'<label for="dance">Разбор танца</label><select id="dance"></select><div id="detailsBody"></div>':'';
 if(obs.length){
  $('dance').replaceChildren(new Option('Выберите точку или танец',''),...obs.map(r=>new Option('№ '+r.id+' · '+date(r.date)+' · '+fmt(r.bearing,1)+'°',r.id)));
  $('dance').onchange=()=>choose(obs.find(r=>r.id===+$('dance').value),true);
  choose(null);
 }
 fit(false);
}
function choose(r,focus=false){
 selected=r;
 $('dance').value=r?r.id:'';
 $('detailsBody').innerHTML=r?
 '<dl><dt>Угол пробега</dt><dd>'+fmt(r.angle,2)+'°</dd><dt>Азимут Солнца</dt><dd>'+fmt(r.sun,2)+'°</dd><dt>Направление</dt><dd>'+fmt(r.bearing,2)+'°</dd><dt>Пробег</dt><dd>'+fmt(r.seconds,3)+' с</dd><dt>Дальность ≈</dt><dd>'+fmt(r.km,2)+' км</dd><dt>Пыльца</dt><dd>'+(r.pollen?'Есть':'Нет отметки')+'</dd></dl><p class="sub">Расчётная точка · '+r.latitude.toFixed(5)+', '+r.longitude.toFixed(5)+'</p>':
 '<p class="sub">Каждая точка показывает, куда указывает танец. Расстояние рассчитано по длительности виляющего пробега.</p>';
 if(focus&&r){dx=dy=0;scale=Math.min(scale,(w*.43)/(Math.abs(r.x)||.01),(h*.37)/(Math.abs(r.y)||.01))}
 draw();
}
$('site').onchange=()=>setSite($('site').value);
$('day').onchange=updateObs;
$('reset').onclick=()=>{period=0;updatePeriod()};
for(const b of $('pollen').children)b.onclick=()=>{pollen=b.dataset.v;press('pollen',pollen);updateObs()};
for(const b of $('layers').children)b.onclick=()=>{layer=b.dataset.v;press('layers',layer);draw()};
function resize(){
 if(!canvas.clientWidth)return;
 w=canvas.clientWidth;h=canvas.clientHeight;
 const dpr=Math.min(devicePixelRatio,2);
 canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
 ctx.setTransform(dpr,0,0,dpr,0,0);
 if(!scale)fit(false);else draw();
}
function fit(all){
 dx=dy=0;
 const d=obs.map(r=>r.km).sort((a,b)=>a-b);
 const radius=d[Math.floor((d.length-1)*(all?1:.93))]||3;
 scale=Math.min(w*.43,h*.385)/Math.max(1.1,radius);
 draw();
}
function draw(){
 $('tooltip').hidden=true;
 if(!frame)frame=requestAnimationFrame(()=>{frame=0;if(hive&&w&&!$('atlas').hidden)paint()});
}
const paths=new Map();
function geometry(id,lines){
 if(!paths.has(id)){
  const path=new Path2D();
  for(const a of lines){path.moveTo(a[0],a[1]);for(let i=2;i<a.length;i+=2)path.lineTo(a[i],a[i+1])}
  paths.set(id,path);
 }
 return paths.get(id);
}
function background(cx,cy){
 const [u,v]=project(hive.lat,hive.lon);
 const world=2*Math.PI*R*Math.cos(hive.lat*DEG)*scale;
 const names=[];
 ctx.fillStyle='#eeeadd';ctx.fillRect(0,0,w,h);
 for(const z of (scale>45?[10,12]:[10])){
  const n=2**z, size=world/n;
  for(let x=Math.floor(u*n-cx/size);x<=Math.floor(u*n+(w-cx)/size);x++)
  for(let y=Math.floor(v*n-cy/size);y<=Math.floor(v*n+(h-cy)/size);y++){
   const key=[z,x,y].join('-'),tile=BASE[key];
   if(!tile)continue;
   const ox=cx+(x-u*n)*size,oy=cy+(y-v*n)*size,k=size/4096;
   ctx.save();ctx.translate(ox,oy);ctx.beginPath();ctx.rect(-.3,-.3,size+.6,size+.6);ctx.clip();
   ctx.fillStyle='#ece9dc';ctx.fillRect(-1,-1,size+2,size+2);
   ctx.scale(k,k);
   for(const [name,color,width] of [
    ['crops','#e7e6cd'],['green','#c9dcb5'],['forest','#a9caac'],['water','#9dcfda'],['river','#91c7d3',2],
    ['rail','#d1cdbe',1.2],['lane','#fffef7',1.1],['street','#fffef7',1.9],['road','#d7d3c4',4],['road','#fffef9',2.9]]){
    if(!tile[name])continue;
    const path=geometry(key+name,tile[name]);
    if(width){ctx.lineWidth=width/k;ctx.strokeStyle=color;ctx.stroke(path)}
    else{ctx.fillStyle=color;ctx.fill(path,'evenodd')}
   }
   ctx.restore();
   for(const [a,b,rank,name] of tile.names||[])names.push([ox+a*k,oy+b*k,rank,name]);
  }
 }
 const placed=[[cx,cy,70]];
 ctx.textAlign='center';ctx.font='500 12px -apple-system, sans-serif';
 for(const [x,y,,name] of names.sort((a,b)=>a[2]-b[2])){
  if(x<30||y<25||x>w-30||y>h-20)continue;
  const half=ctx.measureText(name).width/2;
  if(placed.some(([a,b,c])=>Math.abs(a-x)<c+half+28&&Math.abs(b-y)<55))continue;
  placed.push([x,y,half]);ctx.strokeStyle='#fffef5de';ctx.lineWidth=3;ctx.strokeText(name,x,y);ctx.fillStyle='#57615b';ctx.fillText(name,x,y);
 }
}
function circle(x,y,r,fill,stroke,width=1){
 ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);
 if(fill){ctx.fillStyle=fill;ctx.fill()}
 if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.stroke()}
}
function line(x,y,a,b,color,width=1){
 ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.lineWidth=width;ctx.strokeStyle=color;ctx.stroke();
}
function density(){
 // Accumulate a Gaussian kernel with a 200 m standard deviation in map space.
 const step=Math.min(6,Math.max(.04,Math.max(...obs.map(r=>r.km),1)/100));
 const sigma=.2/step, radius=Math.ceil(sigma*3);
 const bound=Math.ceil(Math.max(1,...obs.map(r=>r.km))/step)+radius+1;
 const side=2*bound+1, grid=new Float32Array(side*side);
 let peak=0;
 for(const r of obs){
  const x=bound+r.x/step,y=bound+r.y/step;
  for(let j=Math.ceil(y-radius);j<=y+radius;j++)
  for(let i=Math.ceil(x-radius);i<=x+radius;i++){
   const z=grid[j*side+i]+=Math.exp(-((x-i)**2+(y-j)**2)/(2*sigma*sigma));
   if(z>peak)peak=z;
  }
 }
 const off=document.createElement('canvas');off.width=off.height=side;
 const c=off.getContext('2d'),img=c.createImageData(side,side);
 grid.forEach((v,i)=>{const t=Math.sqrt(v/peak);img.data.set([255-90*t,190-160*t,0,235*t],i*4)});
 c.putImageData(img,0,0);
 const size=scale*step*side;
 ctx.drawImage(off,w/2+dx-size/2,h/2+dy-size/2,size,size);
}
function paint(){
 const cx=w/2+dx,cy=h/2+dy;
 background(cx,cy);
 const unit=[.1,.2,.5,1,2,5,10,20,50,100].find(d=>d*scale>Math.min(w,h)*.13)||100;
 ctx.setLineDash([4,5]);
 for(let i=1;i<=3;i++){
  const radius=unit*scale*i;
  circle(cx,cy,radius,null,'#244f4b55');
  ctx.font='500 11px -apple-system, sans-serif';ctx.textAlign='center';ctx.fillStyle='#244f4b';
  const t=fmt(i*unit,1)+' км';
  ctx.lineWidth=3;ctx.strokeStyle='#fffef9';ctx.strokeText(t,cx,cy-radius+3);ctx.fillText(t,cx,cy-radius+3);
 }
 ctx.setLineDash([]);
 points=obs.map(r=>({r,x:cx+r.x*scale,y:cy+r.y*scale}));
 if(layer==='density'&&points.length)density();
 for(const {r,x,y} of points)if(layer==='rays')line(cx,cy,x,y,r.pollen?'#00675768':'#c06b1357',1.25);
 if(layer!=='density')for(const {r,x,y} of points)circle(x,y,4,r.pollen?'#06756b':'#e77a0f','#fffdf4',1.25);
 if(selected){
  const x=cx+scale*selected.x,y=cy+scale*selected.y;
  line(cx,cy,x,y,'#172f2a',2.3);circle(x,y,7,'#ffbf36','#183832',2.5);
 }
 ctx.save();ctx.translate(cx,cy);ctx.beginPath();
 for(let i=0;i<6;i++)ctx.lineTo(Math.sin(i*Math.PI/3)*17,Math.cos(i*Math.PI/3)*17);
 ctx.closePath();ctx.fillStyle='#17332e';ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke();
 for(let i=0;i<3;i++)line(-6+i,5-i*5,6-i,5-i*5,'#ffbf36',3);
 ctx.restore();
 const n=points.filter(p=>p.x>=0&&p.x<=w&&p.y>=0&&p.y<=h).length;
 $('legend').innerHTML='<span><i class="hive"></i>'+site+'</span>'+(layer==='density'?'<span>Темнее — плотнее</span>':'<span><i></i>С пыльцой</span><span><i class="rural"></i>Без отметки</span>')+(n<obs.length?'<button id="fitAll">В кадре '+n+' / '+obs.length+'</button>':'');
 if($('fitAll'))$('fitAll').onclick=()=>fit(true);
}
function zoom(factor,x=w/2,y=h/2){
 const next=Math.max(2,Math.min(1300,scale*factor));
 dx=x-w/2-(x-w/2-dx)*next/scale;
 dy=y-h/2-(y-h/2-dy)*next/scale;
 scale=next;draw();
}
$('plus').onclick=()=>zoom(1.4);
$('minus').onclick=()=>zoom(1/1.4);
$('center').onclick=()=>fit(true);
canvas.onwheel=e=>{e.preventDefault();zoom(Math.exp(-Math.sign(e.deltaY)*.15),e.offsetX,e.offsetY)};
canvas.onkeydown=e=>{
 if(!['ArrowUp','ArrowDown','ArrowRight','ArrowLeft','+','=','-','Home'].includes(e.key))return;
 e.preventDefault();
 if(e.key==='Home')fit(true);
 else if(e.key.length===1)zoom(e.key==='-'?.8:1.25);
 else{dx+=e.key==='ArrowRight'?-40:e.key==='ArrowLeft'?40:0;dy+=e.key==='ArrowDown'?-40:e.key==='ArrowUp'?40:0;draw()}
};
function nearest(e){
 let best,dist=15;
 for(const p of points){
  const d=Math.hypot(p.x-e.offsetX,p.y-e.offsetY);
  if(d<dist){best=p;dist=d}
 }
 return best;
}
canvas.onpointerdown=e=>{
 canvas.setPointerCapture(e.pointerId);drag={x:e.offsetX,y:e.offsetY,dx,dy};$('tooltip').hidden=true;
};
canvas.onpointermove=e=>{
 if(drag){
  dx=drag.dx+e.offsetX-drag.x;dy=drag.dy+e.offsetY-drag.y;draw();return;
 }
 const p=nearest(e),tip=$('tooltip');tip.hidden=!p;
 canvas.style.cursor=p?'pointer':'grab';
 if(p){
  tip.innerHTML='<b>'+date(p.r.date)+' · № '+p.r.id+'</b><br>'+fmt(p.r.bearing,1)+'° · ≈ '+fmt(p.r.km,2)+' км';
  tip.style.left=Math.max(4,Math.min(w-165,p.x+12))+'px';tip.style.top=Math.max(0,p.y-68)+'px';
 }
};
canvas.onpointerup=e=>{
 if(drag && Math.hypot(e.offsetX-drag.x,e.offsetY-drag.y)<5 && obs.length){
  choose(nearest(e)?.r);
  if(innerWidth<=700 && selected)$('details').scrollIntoView({block:'nearest'});
 }
 drag=null;
};
canvas.onpointerleave=()=>$('tooltip').hidden=true;
canvas.onpointercancel=()=>{drag=null};
$('export').onclick=()=>{
 const keys=['id','site','area','date','lat','lon','angle','sun','bearing','seconds','pollen','km','latitude','longitude','intercept_km','slope_km_s'];
 const csv=[keys.join(','),...obs.map(r=>[r.id,r.site,r.area,r.date,r.lat,r.lon,r.angle,r.sun,r.bearing,r.seconds,r.pollen,r.km.toFixed(5),r.latitude.toFixed(7),r.longitude.toFixed(7),intercept,slope].join(','))];
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv.join('\r\n')],{type:'text/csv'}));
 a.download='BeeMaps-'+site+'-'+obs.length+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function calibration(){
 intercept=+$('intercept').value;slope=+$('slope').value;
 $('formula').textContent='Дальность в км ≈ '+fmt(intercept,5)+' + '+fmt(slope,5)+' × длительность в секундах. Настройка действует до перезагрузки. Обе проверки используют исходные измерения.';
}
$('calibrate').onsubmit=e=>{e.preventDefault();calibration();tab('atlas');updateObs()};
$('defaults').onclick=()=>{$('slope').value='1.38';$('intercept').value='0.17';calibration();updateObs()};
function hypotheses(){
 const a=STUDY.landscape,b=STUDY.alignment,c=STUDY.monthly;
 $('result1').innerHTML='<p>В сельской группе виляющий пробег в среднем длиннее на <b>'+fmt(a.delta,3)+' с</b>. Средние по медианам ульев составили '+fmt(a.rural,3)+' с за городом и '+fmt(a.urban,3)+' с в городе. Перестановочный тест дал <b>p = '+fmt(a.p,4)+'</b>.</p>';
 const max=Math.max(...Object.values(groups).map(r=>r.duration));
 for(const [name,g] of Object.entries(groups).sort(([,x],[,y])=>y.area.localeCompare(x.area)||y.duration-x.duration)){
  const button=document.createElement('button');
  button.innerHTML=name+'<i class="'+(g.area==='Rural'?'rural':'')+'" style="width:'+100*g.duration/max+'%"></i><span>'+fmt(g.duration,3)+'</span>';
  button.title=area(g.area)+' · '+g.n+' наблюдений';
  button.onclick=()=>{tab('atlas');setSite(name);document.querySelector('aside').scrollTop=0};
  $('bars').append(button);
 }
 $('result2').innerHTML='<p>По 2 824 танцам согласованность направлений составила <b>'+fmt(b.actual,3)+'</b>. В среднем после перемешивания дат она равна '+fmt(b.expected,3)+'. Ни одна из 9 999 перестановок не дала такого высокого результата. С поправкой на конечное число попыток <b>p = '+fmt(b.p,4)+'</b>.</p>';
 $('result2').innerHTML+='<p>Если перемешивать даты только в пределах месяца и улья, среднее растёт до <b>'+fmt(c.expected,3)+'</b>. Часть сходства связана с месяцем наблюдений. Разница сохраняется и при таком сравнении (p = '+fmt(c.p,4)+').</p>';
 $('comparison').innerHTML=[['В один день',b.actual],['Внутри месяца',c.expected],['За весь сезон',b.expected]].map(([name,v])=>'<div>'+name+'<i style="width:'+v*100+'%"></i><span>'+fmt(v,3)+'</span></div>').join('');
}
calibration();hypotheses();resize();setSite('ZSL');
new ResizeObserver(resize).observe(canvas);
