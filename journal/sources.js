(() => {
  const $ = id => document.getElementById(id);
  const ru = document.documentElement.lang === 'ru';
  const tr = (en,rus) => ru?rus:en;
  const m=tr(' m',' м');
  const suite=$('suite'),choice=$('scene'),model=$('model'),plot=$('plot');
  const names={
    bayes:tr('Bayesian hierarchy','Байесовская модель'),
    gmm:tr('Gaussian mixture','Смесь гауссиан'),
    time:tr('Time gaps · 20 min','Паузы · 20 мин'),
    fusion:tr('Probability peaks','Пики вероятности'),
    one:tr('One point','Одна точка'),
    gap30:tr('Time gaps · 30 min','Паузы · 30 мин')
  };
  const suites={
    mix18:tr('Virginia · 18 dances','Виргиния · 18 танцев'),
    rotated:tr('Same dances · rotated','Те же танцы · поворот'),
    days:tr('Virginia · original days','Виргиния · исходные дни'),
    shuffle:tr('Same days · shuffled','Те же дни · перестановка'),
    campaign:tr('Virginia · entire hive','Виргиния · весь улей'),
    mix60:tr('Virginia · 60 dances','Виргиния · 60 танцев'),
    germany:tr('Germany · 60 runs','Германия · 60 пробегов')
  };
  const notes={
    mix18:tr('Real dances, simulated overlap.','Реальные танцы, одновременность смоделирована.'),
    rotated:tr('Spatial simulation. The same targets and dances rotate together.','Симуляция. Каждая цель повёрнута вместе с её танцами.'),
    days:tr('Original timestamps. The feeder changed position during the experiment.','Исходное время записей. Во время эксперимента кормушку перемещали.'),
    shuffle:tr('Original times with dances randomly reassigned.','Танцы случайно переставлены между реальными моментами записи.'),
    campaign:tr('All recorded days for one hive.','Все дни наблюдений за одним ульем.'),
    germany:tr('Real individual runs, simulated overlap.','Реальные отдельные пробеги, одновременность смоделирована.')
  };
  const records=new Map(SCENES.map(s=>[s.code,s]));
  for(const [key,text] of Object.entries(suites))suite.add(new Option(text,key));
  function select(){
    const prev=records.get(choice.value);
    const pair=prev&&[['mix18','rotated'],['days','shuffle']].some(g=>g.includes(prev.suite)&&g.includes(suite.value));
    const idx=pair?choice.selectedIndex:prev?0:29;
    choice.replaceChildren();
    for(const s of SCENES.filter(s=>s.suite===suite.value)){
      choice.add(new Option('#'+s.code+' · '+s.tag,s.code));
    }
    choice.selectedIndex=idx;
    const before=model.value||'bayes';
    model.replaceChildren();
    const options=records.get(choice.value).models;
    for(const [key,text] of Object.entries(names))if(options[key])model.add(new Option(text,key));
    if(options[before])model.value=before;
    draw();
  }
  function draw(){
    const scene=records.get(choice.value),pred=scene.models[model.value],label=names[model.value];
    const reveal=$('reveal').checked;
    $('found').textContent=pred.p.length;
    $('known').textContent=reveal?scene.truth.length:'?';
    $('hits').textContent=reveal?pred.pairs.length:'?';
    $('note').textContent=(notes[suite.value]||notes.mix18)+' '+tr('Observations ','Наблюдений ')+scene.xy.length+
      (reveal?' · OSPA '+Math.round(pred.loss)+m:'');
    $('positions').replaceChildren();
    for(const [name,points] of [[tr('Predictions','Прогнозы'),pred.p],[tr('Known','Цели'),reveal?scene.truth:[]]]){
      if(!points.length)continue;
      const div=document.createElement('div');
      div.textContent=name+' · '+tr('east / north','восток / север')+'\n'+points.map(p=>p.map(v=>Math.round(v)+m).join(' / ')).join('\n');
      $('positions').append(div);
    }
    plot.setAttribute('aria-label',choice.selectedOptions[0].text+' · '+label+' · '+$('found').textContent+' / '+$('known').textContent);
    const w=plot.clientWidth,h=Math.round(Math.max(300,w*.5)),k=2;
    plot.width=w*k;plot.height=h*k;plot.style.height=h+'px';
    const ctx=plot.getContext('2d');
    ctx.scale(k,k);ctx.fillStyle='#fbfaf5';ctx.fillRect(0,0,w,h);
    const xs=[0],ys=[0];
    for(const p of [...scene.xy,...pred.p]){xs.push(p[0]);ys.push(p[1])}
    if(reveal)for(const [x,y] of scene.truth){xs.push(x-100,x+100);ys.push(y-100,y+100)}
    const left=Math.min(...xs),right=Math.max(...xs),top=Math.max(...ys),bottom=Math.min(...ys);
    const scale=Math.min((w-52)/Math.max(200,right-left),(h-84)/Math.max(200,top-bottom));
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

    if(reveal){
      for(const [x,y] of scene.truth)dot(X(x),Y(y),scale*100,'#45856915','#7a9c86');
    }
    for(const [x,y] of scene.xy)dot(X(x),Y(y),w<500?2.6:3.8,scene.xy.length>80?'#a9744d72':'#a9744da6');
    if(reveal){
      for(const [i,j] of pred.pairs){
        const [a,b]=scene.truth[i], [c,d]=pred.p[j];
        rule(X(a),Y(b),X(c),Y(d),'#443d30',1.5,[4,3]);
      }
      for(const [x,y] of scene.truth){
        const a=X(x),b=Y(y);
        dot(a,b,7,'#fbfaf5','#155844',2);
        rule(a-4,b,a+4,b,'#155844',2);rule(a,b-4,a,b+4,'#155844',2);
      }
    }
    for(const [x,y] of pred.p){
      ctx.save();ctx.translate(X(x),Y(y));ctx.rotate(Math.PI/4);
      ctx.fillStyle='#b4431a';ctx.strokeStyle='#fff';ctx.lineWidth=1.5;
      ctx.fillRect(-6,-6,12,12);ctx.strokeRect(-6,-6,12,12);ctx.restore()
    }
    ctx.fillStyle='#262620';ctx.beginPath();
    for(let j=0;j<6;j++)ctx.lineTo(X(0)+8*Math.cos(j*Math.PI/3),Y(0)+8*Math.sin(j*Math.PI/3));
    ctx.closePath();ctx.fill();
    ctx.font='500 13px sans-serif';ctx.fillText('#'+scene.code+'   /   '+label,14,22);
    ctx.fillText('N ↑',w-36,22);ctx.fillText(step+m,24+grid,h-14);
    rule(15,h-18,15+grid,h-18,'#24241c',2);
    ctx.textAlign='right';ctx.fillStyle='#964126';ctx.fillText('waggle2map',w-14,h-14);
  }
  $('save').onclick=()=>{
    const a=document.createElement('a');
    a.href=plot.toDataURL();a.download='waggle2map-'+choice.value+'-'+model.value+'.png';a.click();
  };
  suite.onchange=select;
  choice.onchange=model.onchange=$('reveal').onchange=draw;
  window.addEventListener('resize',draw);
  select();
})();
