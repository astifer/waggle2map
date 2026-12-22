'use strict';
const el=id=>document.getElementById(id);
const fmt=(v,n=1)=>v.toLocaleString('ru-RU',{maximumFractionDigits:n});
const date=s=>new Date(s+'T12:00:00').toLocaleDateString('ru-RU',{month:'long',day:'numeric'});
const pct=v=>fmt(100*v)+'%';
const siteList=SATELLITE.sites;
const canvas=el('sat'),c=canvas.getContext('2d');
const colors={hit:'#26ffd2',miss:'#ffffff',masked:'#a7acbe'};
const labels={hit:'Совпало',miss:'Мимо',masked:'Нет обзора',range:'Вне окна'};
let site,model,records,chosen,wide=false,summer=false,transform,token=0;
const cache={};
function imageFor(file){
 if(!cache[file])cache[file]=new Promise((resolve,reject)=>{
  const img=new Image();
  img.onload=()=>resolve(img);
  img.onerror=()=>reject(new Error(file));
  img.src='data/satellite/'+file;
 });
 return cache[file];
}
function drawLine(x1,y1,x2,y2,width,col){
 c.lineWidth=width;c.strokeStyle=col;c.beginPath();c.moveTo(x1,y1);c.lineTo(x2,y2);c.stroke();
}
function circle(x,y,r,col,border){
 c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fillStyle=col;c.fill();c.strokeStyle=border;c.lineWidth=3;c.stroke();
}
async function render(){
 const count=++token;
 const key=site.site;
 const [bg,overlay]=await Promise.all([imageFor(key+(summer?'-june':'')+'.jpg'),imageFor(key+'-mask.png')]);
 if(count!==token)return;
 const [cx,cy]=site.origin;
 const points=records.filter(r=>r.x!==undefined);
 let half=wide?250:Math.max(94,...points.map(r=>Math.max(Math.abs(cx-r.x),Math.abs(cy-r.y))*1.17));
 half=Math.min(250,half);
 const x0=Math.max(0,Math.min(500-half*2,cx-half)),y0=Math.max(0,Math.min(500-half*2,cy-half));
 const scale=550/half;
 transform=(x,y)=>[(x-x0)*scale,(y-y0)*scale];
 const [a,b]=transform(cx,cy);
 c.drawImage(bg,x0,y0,2*half,2*half,0,0,1100,1100);
 if(!summer&&el('mask').checked)c.drawImage(overlay,x0,y0,2*half,2*half,0,0,1100,1100);
 el('distance').textContent=wide?'1 км':'500 м';
 el('distance').style.width=(wide?50:25)*scale/11+'%';
 el('extent').textContent=wide?'К улью':'Весь снимок';
 if(el('directions').checked){
  for(const r of points){
   const [x,y]=transform(r.x,r.y);
   c.globalAlpha=chosen&&r!==chosen?.28:1;
   drawLine(a,b,x,y,5,'#0b171999');drawLine(a,b,x,y,2,colors[r.status]);
  }
  c.globalAlpha=1;
  for(const r of points){
   const [x,y]=transform(r.x,r.y);
   circle(x,y,chosen===r?12:8,colors[r.status],'#142822');
   if(r===chosen){c.setLineDash([8,5]);circle(x,y,10*scale,'#ffffff0c','#fff');c.setLineDash([])}
  }
 }
 circle(a,b,18,'#122a26','white');
 for(let i=-1;i<=1;i++)drawLine(a-9+i*2,b-i*6,a+9-i*2,b-i*6,3,'#ffc849');
}
function selectDance(r){
 chosen=r;el('reading').value=r?r.id:'';
 const desc=r?.status==='hit'?'До ближайшего жёлтого пикселя ≈ '+r.nearest_m+' м.':
  r?.status==='miss'?'В радиусе 200 м сигнал не найден.':'Зона закрыта частично или полностью.';
 el('readingText').textContent=r?fmt(r.bearing,1)+'° · ≈ '+fmt(r.metres,0)+' м. '+desc+(model==='feeder'&&r.metres>622?' Дальше диапазона калибровки.':''):'Выберите точку. Пунктир покажет радиус 200 м.';
 render();
}
function changeTime(june){
 summer=june;
 el('spring').setAttribute('aria-pressed',String(!june));
 el('june').setAttribute('aria-pressed',String(june));
 el('mask').disabled=june;
 el('later').textContent=june?'Те же поля 18 июня 2017 года. Точки и их цвета относятся к весне. Весенняя маска скрыта.':'';
 render();
}
const usable=r=>['hit','miss'].includes(r.status);
function refresh(){
 site=siteList.find(s=>s.site===el('field').value);
 model=el('model').value;
 records=site.models[model];
 wide=false;
 el('spring').textContent=date(site.acquired);
 el('june').hidden=!site.june;
 el('timing').textContent='Снимок '+date(site.acquired)+' · пригодно '+pct(site.clear)+' площади в радиусе 4,5 км';
 el('visTitle').textContent='Совпало '+records.filter(r=>r.status==='hit').length+' из '+records.filter(usable).length;
 el('local').textContent='Всего танцев — '+records.length+'. Исключено из-за помех — '+records.filter(r=>!usable(r)).length+'. '+(site.ha?'На всём снимке выделено '+fmt(site.ha,2)+' га.':'Крупных жёлтых участков на снимке не найдено.');
 el('reading').replaceChildren(new Option('Все направления',''),...records.map(r=>new Option('№ '+r.id+' · '+fmt(r.metres,0)+' м · '+labels[r.status],r.id)));
 selectDance(null);changeTime(false);
 const result=SATELLITE.summary[model][0];
 el('lead').textContent='В пределах 200 м от жёлтых участков оказались '+result.hits+' из '+result.n+' проверенных точек. Среднее число совпадений для случайных направлений — '+fmt(result.expected,2)+'. Односторонняя проверка поворотами дала p = '+fmt(result.p,4)+'.';
 el('chart').innerHTML=[['Танцы',result.rate],['Контроль',result.baseline]].map(([name,v])=>'<div>'+name+'<i style="width:'+v*1000+'%"></i><b>'+pct(v)+'</b></div>').join('');
 el('interpret').textContent=model==='feeder'?'Четыре попадания пришлись на BEL, ещё два на SOM. Без BEL остаются 2 из 70 при p = 0,182. Пока недостаточно данных, чтобы переносить вывод на другие ульи.':'Для исходной формулы убедительного преимущества перед случайным направлением не видно. Проверяемых точек меньше, потому что меняются расстояния до улья и часть точек попадает под облака.';
 el('siteList').replaceChildren();
 for(const s of siteList){
  const rr=s.models[model],good=rr.filter(usable);
  const tr=document.createElement('tr');
  if(s===site)tr.className='active';
  tr.innerHTML='<td><button>'+s.site+'</button></td>'+[date(s.date),date(s.acquired),rr.length,good.length,good.filter(r=>r.status==='hit').length,fmt(good.reduce((t,r)=>t+r.control,0),2)].map(v=>'<td>'+v+'</td>').join('');
  tr.querySelector('button').onclick=()=>{el('field').value=s.site;refresh();window.scrollTo(0,0)};
  el('siteList').append(tr);
 }
}
for(const s of siteList)el('field').append(new Option(s.site+' · '+date(s.date)+' 2017',s.site));
el('field').onchange=el('model').onchange=refresh;
el('spring').onclick=()=>changeTime(false);
el('june').onclick=()=>changeTime(true);
el('directions').onchange=el('mask').onchange=render;
el('reading').onchange=()=>{el('directions').checked=true;selectDance(records.find(r=>r.id===+el('reading').value))};
el('extent').onclick=()=>{wide=!wide;render()};
canvas.onclick=e=>{
 if(!el('directions').checked)return;
 let best,dist=30;
 for(const r of records){
  const [x,y]=transform(r.x,r.y);
  const d=Math.hypot(x-1100*e.offsetX/canvas.clientWidth,y-1100*e.offsetY/canvas.clientHeight);
  if(d<dist){best=r;dist=d}
 }
 selectDance(best);
};
refresh();
