(() => {
  const $ = id => document.getElementById(id);
  const ru = document.documentElement.lang === 'ru';
  const t = (en, rus) => ru ? rus : en;
  const unit = t(' m', ' м');
  const metres = value => Math.round(value) + unit;
  const modes = document.querySelectorAll('.modes a');
  function switchMode() {
    const fields = location.hash === '#fields';
    $('guess').hidden = fields;
    $('fields').hidden = !fields;
    modes.forEach(a => {
      const active = a.hash === (fields ? '#fields' : '#guess');
      if (active) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    for (const a of document.querySelectorAll('.edition a')) a.hash = fields ? '#fields' : '#guess';
  }
  window.addEventListener('hashchange',switchMode);
  for (const a of modes) a.onclick = event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    history.pushState(null,'',a.hash);
    switchMode();
  };
  switchMode();
  const board = $('board');
  const check = $('check');
  if (typeof FIELD6 === 'undefined') {
    $('guess').hidden = true;
    $('fields').hidden = false;
    modes[0].hidden = true;
    return;
  }

  // Fixed crop across all trials. A source pixel spans 10 m and six SVG units.
  const position = ([x,y]) => [6*(x-114),6*(y-76)];
  const distance = (a,b) => Math.hypot(a[0]-b[0],a[1]-b[1])*10/6;
  const place = (id,[x,y]) => $(id).setAttribute('transform',`translate(${x} ${y})`);
  function line(id, a, b) {
    [a,b].forEach(([x,y],i) => {
      $(id).setAttribute('x'+(i+1),x);
      $(id).setAttribute('y'+(i+1),y);
    });
  }
  const labels = {
    single:t('One dance','Один танец'),
    history:t('With hive history','С историей улья'),
    combined:t('History + satellite','История и спутник')
  };
  const trials = Object.entries(FIELD6.groups).flatMap(([day,g])=>
    g.rows.map(row=>({day, layer:g.layer, row})));
  // A repeatable first example. Shuffle the rest without replacement per session.
  let deck = [];
  function shuffle() {
    deck = [...trials];
    for (let i=deck.length-1;i>0;i--) {
      const j=Math.floor(Math.random()*(i+1));
      [deck[i],deck[j]]=[deck[j],deck[i]];
    }
  }
  shuffle();
  const first = deck.findIndex(item=>item.row.id==='682');
  if (first>=0) deck.push(deck.splice(first,1)[0]);
  let trial, guess, origin, estimate, ended, animation;
  const renderLocation = p => {
    const x=Math.min(684,Math.max(0,p[0])), y=Math.min(516,Math.max(0,p[1]));
    guess=[x,y];
    // Keep the pin inside the image, even for guesses near a corner.
    const tilt = x < 16 ? 45 : x > 668 ? -45 : 0;
    const angle = y < 40 ? 180 - tilt : tilt;
    $('pick').setAttribute('transform',`translate(${x} ${y}) rotate(${angle})`);
    $('pick').setAttribute('visibility','visible');
    check.disabled=false;
    $('live').textContent=t('East ','Восток ')+metres((x-origin[0])*10/6)+t(', north ',', север ')+metres((origin[1]-y)*10/6);
  };
  function flight(){
    const dx=estimate[0]-origin[0], dy=estimate[1]-origin[1];
    const heading=(Math.atan2(dx,-dy)*180/Math.PI+360)%360;
    const r=Math.min(42,Math.hypot(dx,dy)*.6), rad=heading*Math.PI/180;
    const [a,b]=origin;
    line('ray',origin,estimate);
    $('arc').setAttribute('d',`M${a} ${b-r}A${r} ${r} 0 ${heading>180?1:0} 1 ${a+r*Math.sin(rad)} ${b-r*Math.cos(rad)}`);
    $('prediction').textContent=t('Dance estimate','По танцу')+'   '+metres(distance(origin,estimate))+' · '+Math.round(heading)+'°';
    cancelAnimationFrame(animation);
    const start=performance.now();
    const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
    const draw=now=>{
      const u=still?1:Math.min(1,Math.max(0,(now-start)/1150));
      const f=.86*(1-(1-u)**3);
      $('bee').setAttribute('transform',`translate(${a+dx*f} ${b+dy*f}) rotate(${heading-90})`);
      if (u<1) animation=requestAnimationFrame(draw);
    };
    draw(start);
  }
  function next(){
    if (!deck.length) shuffle();
    trial=deck.pop();
    const {day,row,layer}=trial;
    ended=false;
    guess=null;
    board.classList.remove('done');
    origin=position(row.hiveXY);
    estimate=position(row.pred.single);
    const date=new Date(day.slice(0,4)+'-'+day.slice(4,6)+'-'+day.slice(6)+'T12:00:00');
    $('session').textContent=t('Virginia','Виргиния')+' · '+date.toLocaleDateString(t('en-GB','ru-RU'),{day:'numeric',month:'short',year:'numeric'});
    $('dance').textContent=t('Hive ','Улей ')+row.hive+' · #'+row.id;
    $('aerial').setAttribute('href',FIELD6.layers[layer].rgb);
    place('hive',origin);
    place('signal',estimate);
    for(const id of ['answer','pick']) $(id).setAttribute('visibility','hidden');
    $('hint').textContent=t('Orange dot · dance estimate','Оранжевая точка — прогноз по танцу');
    $('outcome').replaceChildren();
    $('live').textContent='';
    check.disabled=true;
    check.textContent=t('Check my guess','Проверить');
    $('skip').textContent=t('Show answer','Показать ответ');
    $('keyboard').textContent=t('On the map, move with the arrow keys and press Enter to check.','На карте можно выбрать точку стрелками и проверить клавишей Enter.');
    flight();
  }
  function reveal(){
    if(ended) return;
    ended=true;
    board.classList.add('done');
    const {row}=trial;
    const goal=position(row.target);
    place('goal',goal);
    line('error-line',guess||estimate,goal);
    $('answer').setAttribute('visibility','visible');
    $('hint').textContent=t('Green target · known feeder','Зелёная мишень — кормушка');
    const heading=document.createElement('p');
    heading.textContent=guess?t('Your miss was ','Ваш промах — ')+metres(distance(guess,goal)):t('Feeder ','Кормушка ')+row.site;
    const list=document.createElement('dl');
    for(const [key,label] of Object.entries(labels)){
      const group=document.createElement('div');
      const term=document.createElement('dt'),value=document.createElement('dd');
      term.textContent=label;
      value.textContent=metres(row.pred[key][2]);
      group.append(term,value);
      list.append(group);
    }
    $('outcome').replaceChildren(heading,list);
    $('keyboard').textContent=t('Distance from each estimate to the feeder.','Расстояние от каждого прогноза до кормушки.');
    $('skip').hidden=true;
    check.disabled=false;
    check.textContent=t('Next dance','Следующий танец');
    check.focus({preventScroll:true});
  }
  board.addEventListener('click',event=>{
    if(ended) return;
    const p=new DOMPoint(event.clientX,event.clientY).matrixTransform(board.getScreenCTM().inverse());
    renderLocation([p.x,p.y]);
  });
  board.addEventListener('keydown',event=>{
    if(ended) return;
    if(event.key==='Enter' && guess) { event.preventDefault();reveal();return; }
    const step={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
    if(!step) return;
    event.preventDefault();
    renderLocation((guess||estimate).map((v,i)=>v+step[i]*(event.shiftKey?30:6)));
  });
  $('skip').onclick=reveal;
  check.onclick=()=>{
    if(!ended) return reveal();
    $('skip').hidden=false;
    next();
    board.focus({preventScroll:true});
  };
  $('board-title').textContent=t('Mark a spot on the map','Отметьте точку на карте');
  $('scale').textContent=metres(200);
  next();
})();
