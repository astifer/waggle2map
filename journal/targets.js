(() => {
  const $ = id => document.getElementById(id);
  const ru = document.documentElement.lang === 'ru';
  const tr = (a,b) => ru ? b : a;
  const m = tr(' m',' м');
  const fmt = x => x.toFixed(1).replace('.',ru?',':'.');
  const dist = (x,y) => Math.hypot(x,y);
  const avg = a => a.reduce((s,x)=>s+x,0)/a.length;
  const median = a => {
    const s = [...a].sort((x,y)=>x-y);
    return (s[Math.floor(s.length/2)] + s[Math.floor((s.length-1)/2)])/2;
  };
  const getErr = (r,i) => dist(r[i]-r[2],r[i+1]-r[3]);
  const station=$('station'),model=$('model'),row=$('row'),plot=$('plot');
  const isVA = () => station.value.startsWith('V');
  const names = tr(['Reference','Linear','Curve','Fixed direction','New hive · single','New hive · 10 min'],
                   ['Ориентир','Прямая','Кривая','Одно направление','Новый улей · один танец','Новый улей · 10 минут']);
  for(const [id,rs] of Object.entries(TARGETS)){
    const place=id.startsWith('V')?tr('Virginia','Виргиния'):tr('Germany','Германия');
    station.add(new Option(place+' · '+id+' · '+Math.round(avg(rs.map(r=>dist(r[2],r[3]))))+m,id));
  }
  station.value='V6';
  for(const [k,name] of names.slice(0,3).entries()){
    const e=Object.entries(TARGETS).filter(([s])=>s.startsWith('V')).flatMap(([,rs])=>rs.map(r=>getErr(r,4+k*2)));
    const line=$('scores').insertRow();
    for(const v of [name,fmt(median(e))+m,fmt(avg(e))+m,fmt(e.filter(x=>x<=100).length*100/e.length)+'%'])line.insertCell().textContent=v;
  }
  function change(){
    const old=model.value||'6';
    model.replaceChildren();
    names.slice(0,isVA()?6:4).forEach((name,i)=>model.add(new Option(name,4+2*i)));
    model.value=!isVA()&&Number(old)>10?'6':old;
    const rs=TARGETS[station.value];
    row.max=rs.length-1;row.value=Math.floor(rs.length/2);
    draw();
  }
  function draw(){
    const rs=TARGETS[station.value], i=Number(model.value), index=Number(row.value);
    const e=rs.map(r=>getErr(r,i)), r=rs[index], label=model.selectedOptions[0].text;
    $('n').textContent=rs.length;
    $('mid').textContent=fmt(median(e))+m;
    $('rate').textContent=fmt(100*e.filter(x=>x<=100).length/e.length)+'%';
    $('unit').textContent=isVA()?tr('dances','всего танцев'):tr('runs','всего пробегов');
    $('record').textContent=(isVA()?tr('Dance','Танец'):tr('Run','Пробег'))+' '+(index+1)+' / '+rs.length;
    $('miss').textContent=tr('Miss ','Промах ')+Math.round(e[index])+m;
    plot.setAttribute('aria-label',station.selectedOptions[0].text+', '+label+', '+$('miss').textContent);
    const w=plot.clientWidth,h=Math.round(Math.max(300,w*.5)),k=2;
    plot.width=w*k;plot.height=h*k;plot.style.height=h+'px';
    const ctx=plot.getContext('2d');
    ctx.scale(k,k);ctx.fillStyle='#fbfaf5';ctx.fillRect(0,0,w,h);
    const xs=[0],ys=[0];
    for(const p of rs){xs.push(p[2]-100,p[2]+100,p[i]);ys.push(p[3]-100,p[3]+100,p[i+1])}
    const left=Math.min(...xs),right=Math.max(...xs),top=Math.max(...ys),bottom=Math.min(...ys);
    const scale=Math.min((w-52)/(right-left),(h-84)/(top-bottom));
    const X=x=>w/2+(x-(left+right)/2)*scale, Y=y=>h/2-(y-(bottom+top)/2)*scale;
    const rule=(a,b,c,d,ink,size=1,dash=[])=>{
      ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(c,d);ctx.strokeStyle=ink;ctx.lineWidth=size;ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
    };
    const dot=(x,y,radius,fill,ink,width=1)=>{
      ctx.beginPath();ctx.arc(x,y,radius,0,2*Math.PI);ctx.fillStyle=fill;ctx.fill();
      if(ink){ctx.strokeStyle=ink;ctx.lineWidth=width;ctx.stroke()}
    };
    const step=[10,20,50,100,200,500,1000,2000,5000].find(v=>v*scale>=w*.075)||10000;
    const grid=step*scale;
    for(let x=X(0)%grid;x<w;x+=grid)rule(x,0,x,h,'#eae8df');
    for(let y=Y(0)%grid;y<h;y+=grid)rule(0,y,w,y,'#eae8df');
    const ax=X(r[2]),ay=Y(r[3]),bx=X(r[i]),by=Y(r[i+1]);
    dot(ax,ay,100*scale,'#45856916','#588b77');
    for(const p of rs)dot(X(p[i]),Y(p[i+1]),w>500?3.1:2.1,rs.length>300?'#b84d225a':'#b84d228c');
    rule(X(0),Y(0),bx,by,'#aa4627',1.4);
    rule(ax,ay,bx,by,'#25221e',1.6,[4,4]);
    dot(bx,by,5,'#af401d','#fff',1.4);
    dot(ax,ay,7,'#fbfaf5','#155844',2);
    rule(ax-4,ay,ax+4,ay,'#155844',2);rule(ax,ay-4,ax,ay+4,'#155844',2);
    ctx.fillStyle='#262620';ctx.beginPath();
    for(let j=0;j<6;j++)ctx.lineTo(X(0)+8*Math.cos(j*Math.PI/3),Y(0)+8*Math.sin(j*Math.PI/3));
    ctx.closePath();ctx.fill();
    ctx.font='500 13px sans-serif';ctx.fillText(station.value+'   /   '+label,14,22);
    ctx.fillText('N ↑',w-36,22);ctx.fillText(step+m,24+grid,h-14);
    rule(15,h-18,15+grid,h-18,'#24241c',2);
    ctx.textAlign='right';ctx.fillStyle='#964126';ctx.fillText('waggle2map',w-14,h-14);
  }
  station.onchange=change;model.onchange=draw;row.oninput=draw;
  $('save').onclick=()=>{
    const a=document.createElement('a');
    a.href=plot.toDataURL();a.download='waggle2map-'+station.value+'-'+model.value+'.png';a.click();
  };
  window.addEventListener('resize',draw);
  change();
})();
