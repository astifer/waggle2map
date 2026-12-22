(() => {
  const $=id=>document.getElementById(id),ru=document.documentElement.lang==='ru';
  const t=(en,rus)=>ru?rus:en, m=t(' m',' м'),num=x=>x.toFixed(1).replace('.',ru?',':'.');
  const names={single:t('Dance','Танец'),history:t('Dance + history','Танец + история'),image:t('Dance + satellite','Танец + спутник'),combined:t('All three','Все три источника')};
  const model=$('model'),day=$('day'),row=$('row'),plot=$('plot'),layer=$('layer');
  const {groups,layers}=FIELD6;
  for(const [k,name] of Object.entries(names)){
    model.add(new Option(name,k));
    const e=Object.values(groups).flatMap(g=>g.rows.map(r=>r.pred[k][2])).sort((a,b)=>a-b);
    const tr=$('scores').insertRow();
    for(const item of [name,num(e[429])+m,num(e.reduce((a,b)=>a+b)/e.length)+m,e.filter(x=>x<=100).length+'/859'])tr.insertCell().textContent=item;
  }
  for(const d of Object.keys(groups))day.add(new Option(d.slice(6)+'.'+d.slice(4,6)+'.2017 · '+groups[d].rows[0].hive,d));
  day.value='20170726';model.value='combined';
  const cache={};
  let sequence=0;
  async function draw(){
    const id=++sequence, g=groups[day.value],r=g.rows[+row.value],p=r.pred[model.value];
    const src=layers[g.layer][layer.value];
    if(!cache[src]){const im=new Image();im.src=src;cache[src]=im}
    const image=cache[src];
    await image.decode();
    if(id!==sequence)return;
    for(const k of ['single','history','combined'])$(k).textContent=num(r.pred[k][2])+m;
    $('record').textContent='#'+r.id+' · '+r.time+' · '+(+row.value+1)+' / '+g.rows.length;
    $('miss').textContent=t('Miss ','Промах ')+num(p[2])+m;
    $('note').textContent=t('Feeder ','Кормушка ')+r.site+t(' · Prior dances ',' · Предыдущих танцев ')+(r.n-1)+t(' · Coverage for combined model ',' · Покрытие для трёх источников ')+Math.round(100*r.coverage)+'%'+(r.coverage<.7?t(' · History retained',' · Оставлен прогноз по истории'):'');
    plot.setAttribute('aria-label',names[model.value]+' · '+$('record').textContent+' · '+$('miss').textContent);
    const w=plot.clientWidth,h=Math.max(300,Math.round(w*.53));
    plot.width=2*w;plot.height=h*2;plot.style.height=h+'px';
    const ctx=plot.getContext('2d');ctx.scale(2,2);
    const pts=[r.target,r.hiveXY,...Object.values(r.pred)];
    const xs=pts.map(q=>q[0]),ys=pts.map(q=>q[1]);
    const mx=Math.min(...xs),my=Math.min(...ys),dx=Math.max(...xs)-mx,dy=Math.max(...ys)-my;
    const scale=Math.min((w-70)/Math.max(60,dx),(h-115)/Math.max(25,dy));
    const X=x=>w/2+(x-mx-dx/2)*scale,Y=y=>h/2+(y-my-dy/2)*scale;
    ctx.fillStyle='#73706a';ctx.fillRect(0,0,w,h);
    ctx.drawImage(image,X(0),Y(0),260*scale,260*scale);
    ctx.fillStyle='rgba(12,20,16,.22)';ctx.fillRect(0,0,w,h);
    const loc=q=>[X(q[0]),Y(q[1])];
    const [a,b]=loc(r.hiveXY),[x,y]=loc(p),[u,v]=loc(r.target);
    function line(a,b,x,y,c,s,d=[]){
      ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(x,y);ctx.strokeStyle=c;ctx.lineWidth=s;ctx.setLineDash(d);ctx.stroke();ctx.setLineDash([]);
    }
    function disk(a,b,r,fill,edge,lw){
      ctx.beginPath();ctx.arc(a,b,r,0,2*Math.PI);ctx.fillStyle=fill;ctx.fill();ctx.strokeStyle=edge;ctx.lineWidth=lw;ctx.stroke();
    }
    line(a,b,x,y,'#ffffffbb',1.4);
    line(x,y,u,v,'#25221b',3.5,[5,4]);line(x,y,u,v,'white',2,[5,4]);
    disk(u,v,10*scale,'#a1ecc912','#bef9ce',1.4);
    ctx.beginPath();for(let j=0;j<6;j++)ctx.lineTo(a+8*Math.cos(j*Math.PI/3),b+8*Math.sin(j*Math.PI/3));
    ctx.closePath();ctx.fillStyle='#26251e';ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.fill();ctx.stroke();
    if(['combined','image'].includes(model.value)){
      const [sx,sy]=loc(r.pred[model.value==='image'?'single':'history']);
      disk(sx,sy,8,'#15292a55','#97e8ff',2.5);
    }
    disk(u,v,8,'#15442f','#caffdc',2);
    line(u-4,v,u+4,v,'#caffdc',2);line(u,v-4,u,v+4,'#caffdc',2);
    ctx.save();ctx.translate(x,y);ctx.rotate(Math.PI/4);ctx.fillStyle='#eb612b';ctx.strokeStyle='white';ctx.lineWidth=1.8;
    ctx.fillRect(-6,-6,12,12);ctx.strokeRect(-6,-6,12,12);ctx.restore();
    ctx.fillStyle='rgba(20,26,21,.68)';ctx.fillRect(0,0,w,32);ctx.fillRect(0,h-29,w,29);
    ctx.fillStyle='white';ctx.font='500 12px sans-serif';
    ctx.fillText('#'+r.id+'   /   '+names[model.value],12,21);ctx.fillText('N ↑',w-34,21);
    const bar=scale*10>w*.26?50:100;
    line(12,h-14,12+bar*scale/10,h-14,'white',2);ctx.fillText(bar+m,19+bar*scale/10,h-10);
    ctx.textAlign='right';ctx.fillText(w<480?'Copernicus · 2017':'waggle2map  /  Copernicus Sentinel-2 · 2017',w-12,h-10);
    plot.dataset.rendered=r.id+'-'+model.value+'-'+layer.value;
  }
  function selectDay(initial=false){
    const rows=groups[day.value].rows;
    row.max=rows.length-1;row.value=initial?rows.findIndex(r=>r.id==='682'):Math.floor(rows.length/2);
    draw();
  }
  $('save').onclick=()=>{
    const a=document.createElement('a');
    a.href=plot.toDataURL();a.download='waggle2map-'+plot.dataset.rendered+'.png';a.click();
  };
  day.onchange=()=>selectDay();model.onchange=layer.onchange=row.oninput=draw;
  window.addEventListener('resize',draw);selectDay(true);
})();
