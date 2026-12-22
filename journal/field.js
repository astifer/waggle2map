(()=>{
const ru=document.documentElement.lang==='ru',t=(en,rus)=>ru?rus:en;
const el=id=>document.getElementById(id),pick=el('pick'),canvas=el('map');
const fmt=(v,n=1)=>Number(v).toFixed(n).replace('.',t('.',','));
const pct=v=>fmt(v*100)+'%';
const rows=[
 [t('Distance to nearest record','До ближайшей записи'),t('597 m','597 м'),t('558 m','558 м'),657,.668],
 [t('Towards abundant flowers','К обильному цветению'),pct(.27794),pct(.29131),465,.448],
 [t('Abundance rank correlation','Связь с обилием, ρ'),fmt(.02533,3),fmt(-.01160,3),506,.415]
];
el('testTable').innerHTML='<table><thead><tr>'+[t('Measure','Метрика'),t('Dances','Танцы'),t('Rotations','Поворот'),'n','p'].map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((x,i)=>'<td>'+(i===4?fmt(x,3):x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
function date(d){return new Date(d+'T12:00:00Z').toLocaleDateString(ru?'ru-RU':'en-GB',{day:'numeric',month:'short',timeZone:'UTC'});}
const country=r=>r.site==='Idanha-a-Nova'?t('Portugal','Португалия'):t('Denmark','Дания');
FIELD_MAPS.forEach((r,i)=>pick.add(new Option(r.site+' · '+date(r.date),i)));
pick.setAttribute('aria-label',t('Site and date','Пасека и дата'));
el('prev').setAttribute('aria-label',t('Previous day','Предыдущая дата'));
el('next').setAttribute('aria-label',t('Next day','Следующая дата'));
const ink='#262820',green='#254f42',bg='#f4f0e4',paper='#fffdf3';
function draw(r){
 const c=canvas.getContext('2d'),cx=400,cy=397,rad=314;
 c.setTransform(2,0,0,2,0,0);c.fillStyle=bg;c.fillRect(0,0,800,800);
 function text(s,x,y,px,color=ink,weight=500,align='left',face='Arial'){
  c.textAlign=align;c.fillStyle=color;c.font=weight+' '+px+'px '+face;c.fillText(s,x,y);
 }
 function circ(x,y,d,fill,stroke,w=1){
  c.beginPath();c.arc(x,y,d,0,2*Math.PI);
  if(fill){c.fillStyle=fill;c.fill()}
  if(stroke){c.strokeStyle=stroke;c.lineWidth=w;c.stroke()}
 }
 const flat=document.createElement('canvas');flat.width=flat.height=120;
 const f=flat.getContext('2d'),pixels=f.createImageData(120,120);
 const colors=[[244,240,228],[245,212,148],[235,152,90],[189,78,43],[107,35,30]];
 const peak=Math.max(...r.grid);
 r.grid.forEach((val,i)=>{
  const z=4*Math.sqrt(val/peak),a=Math.min(3,Math.floor(z));
  for(let j=0;j<3;j++)pixels.data[4*i+j]=Math.round(colors[a][j]*(1-(z-a))+colors[a+1][j]*(z-a));
  pixels.data[4*i+3]=255;
 });
 f.putImageData(pixels,0,0);
 c.save();circ(cx,cy,rad);c.clip();c.imageSmoothingEnabled=true;
 c.drawImage(flat,cx-rad,cy-rad,rad*2,rad*2);
 c.strokeStyle='#50382124';c.lineWidth=1;
 for(let k=0;k<12;k++){
  const a=k*Math.PI/6;c.beginPath();c.moveTo(cx,cy);c.lineTo(cx+rad*Math.cos(a),cy+rad*Math.sin(a));c.stroke()
 }
 c.setLineDash([5,6]);
 for(let k=1;k<3;k++)circ(cx,cy,rad*k/3,null,'#50382181',1.3);
 c.restore();circ(cx,cy,rad,null,'#948875',1.5);
 for(let k=0;k<72;k++){
  const a=k*Math.PI/36; c.beginPath();
  for(let v of [rad+3,rad+(k%6?8:14)])c.lineTo(cx+v*Math.cos(a),cy+v*Math.sin(a));
  c.strokeStyle='#948875';c.lineWidth=k%6?1:2;c.stroke();
 }
 text(t('N','С'),cx,56,23,green,600,'center');
 text(r.site,28,47,31,ink,540,'left','SourceSerif');
 text(date(r.date)+' 2019',770,45,22,green,500,'right');
 const xy=(x,y)=>[cx+x*rad/1500,cy-y*rad/1500];
 if(el('showDances').checked)for(let [x,y] of r.dances)circ(...xy(x,y),3.6,ink,paper,1);
 if(el('showPlants').checked)for(let [x,y,k] of [...r.points].sort((a,b)=>b[2]-a[2])){
   const [u,v]=xy(x,y);circ(u,v,2+3*k,green,paper,2);
   if(k===3)circ(u,v,4,'#f9be45');
 }
 const diamond=(x,y)=>{c.save();c.translate(x,y);c.rotate(Math.PI/4);
 c.fillStyle=ink;c.fillRect(-8,-8,16,16);c.strokeStyle=paper;c.lineWidth=2;c.strokeRect(-8,-8,16,16);c.restore()};
 diamond(cx,cy);
 c.fillStyle=ink;c.fillRect(31,694,rad/3,3);for(let x of [31,31+rad/3])c.fillRect(x,689,2,12);
 text(t('500 m','500 м'),31,680,19);
 text('waggle2map',768,699,23,green,600,'right','SourceSerif');
 diamond(38,758);text(t('Hive','Улей'),58,765,19);
 if(el('showPlants').checked){
  for(let k=1;k<=3;k++){circ(131+k*24,758,2+3*k,green,paper,1);if(k===3)circ(203,758,4,'#f9be45')}
  text(t('Flowers','Цветение'),223,765,19);
 }
 const gradient=c.createLinearGradient(376,0,494,0);colors.forEach((a,i)=>gradient.addColorStop(i/4,'rgb('+a.join(',')+')'));
 c.fillStyle=gradient;c.fillRect(376,748,118,17);
 text(t('Dance density','Плотность танцев'),505,765,19);
 if(el('showDances').checked){circ(701,758,4,ink);text(t('Points','Точки'),712,765,17)}
 canvas.setAttribute('aria-label',r.site+' '+r.date+' · '+t('estimated destinations','расчётные места кормления')+' · '+r.n);
}
function update(){
 const r=FIELD_MAPS[+pick.value];
 el('place').textContent=r.site;
 el('country').textContent=country(r)+'   /   2019';
 el('n').textContent=t('Dances in range','Танцев в радиусе')+' '+r.n+' / '+r.total+'  ·  '+t('points surveyed','мест цветения')+' '+r.points.length;
 el('survey').textContent=t('Flower records','Записи ботаников')+' · '+r.survey.map(date).join(', ');
 el('mass').textContent=t('Within 1.5 km','В пределах 1,5 км')+' · '+pct(r.mass)+t(' of map probability',' вероятности');
 el('b1').style.width=pct(r.near).replace(',','.');
 el('b2').style.width=pct(r.baseline).replace(',','.');
 el('v1').textContent=pct(r.near);el('v2').textContent=pct(r.baseline);
 document.querySelector('.key').innerHTML=t('Low','Реже')+'<span></span>'+t('Daily peak','Пик дня')+' · '+fmt(Math.max(...r.grid)/1e6,3)+'% / 25 × 25 '+t('m','м');
 draw(r);
 el('save').download=r.site+'-'+r.date+'.png';
}
el('save').onclick=()=>{el('save').href=canvas.toDataURL()};
for(const [key,step] of [['prev',-1],['next',1]])el(key).onclick=()=>{
 pick.selectedIndex=(pick.selectedIndex+step+FIELD_MAPS.length)%FIELD_MAPS.length;update();
};
for(const id of ['showPlants','showDances','pick'])el(id).onchange=update;
pick.selectedIndex=0;update();document.fonts.ready.then(update);
})();
