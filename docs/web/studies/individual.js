(() => {
  const $ = id => document.getElementById(id);
  const ru = document.documentElement.lang === 'ru';
  const t = (en, rus) => ru ? rus : en;
  const metres = n => n.toFixed(1).replace('.', t('.', ',')) + t(' m', ' м');
  const tag = $('bee'), base = $('base'), model = $('model'), slider = $('row');
  const bees = Object.keys(BEES7).sort((a,b) => a.localeCompare(b,'en',{numeric:true}));
  for (const code of bees) tag.add(new Option(code+' · '+BEES7[code][0].hive, code));
  base.add(new Option(t('Hive history','История улья'),'history'));
  base.add(new Option(t('One dance','Один танец'),'single'));
  model.add(new Option(t('Dances alone','Только танцы'),'peer'));
  model.add(new Option(t('Past feeders','Прошлые кормушки'),'personal'));

  function plot(a,b,goal) {
    const svg = $('plot'), points = [[0,0],a,b,goal];
    const x = points.map(p=>p[0]), y = points.map(p=>p[1]);
    const x0 = Math.min(...x), x1 = Math.max(...x);
    const y0 = Math.min(...y), y1 = Math.max(...y);
    const scale = Math.min(630/Math.max(200,x1-x0),190/Math.max(80,y1-y0));
    const px = p => 374+(p[0]-(x0+x1)/2)*scale;
    const py = p => 140-(p[1]-(y0+y1)/2)*scale;
    const at = p => 'translate('+px(p)+' '+py(p)+')';
    const line = (p,q) => 'M'+px(p)+' '+py(p)+'L'+px(q)+' '+py(q);
    const origin = [0,0], unit = scale < 1.7 ? 100 : 50;
    svg.setAttribute('aria-label', t('Prediction error before and after correction, ','Промах до и после поправки, ')+metres(a[2])+' / '+metres(b[2]));
    svg.innerHTML = `
      <defs><pattern id="grid7" x="${px(origin)}" y="${py(origin)}" width="${unit*scale}" height="${unit*scale}" patternUnits="userSpaceOnUse">
        <path d="M0 0H${unit*scale}M0 0V${unit*scale}" stroke="#d8d6ca" stroke-width="1.4"/>
      </pattern></defs>
      <rect width="780" height="290" fill="url(#grid7)"/>
      <path d="${line(origin,a)}" fill="none" stroke="#949085" stroke-width="1.7"/>
      <path d="${line(origin,b)}" fill="none" stroke="#bb542f" stroke-width="2.3"/>
      <path d="${line(a,goal)}" stroke="#5b5145" stroke-width="2" stroke-dasharray="4 5"/>
      <path d="${line(b,goal)}" stroke="#b14a26" stroke-width="2" stroke-dasharray="4 5"/>
      <path transform="${at(origin)}" d="M-14 0 -7 -12 7 -12 14 0 7 12 -7 12Z" fill="#24231f"/>
      <circle transform="${at(a)}" r="13" stroke="#403a35" stroke-width="3" fill="none"/>
      <path transform="${at(b)}" d="M-11 0 0 -11 11 0 0 11Z" fill="#bf5028" stroke="#fff" stroke-width="2"/>
      <g transform="${at(goal)}"><circle r="12" fill="#226953" stroke="#fff" stroke-width="2"/>
        <path d="M-7 0H7M0 -7V7" stroke="white" stroke-width="2.3"/></g>
      <path d="M736 58l8-26 8 26-8-5Z" fill="#262520"/>
      <text x="744" y="83" class="north" text-anchor="middle">N</text>
      <path d="M24 257v7h${unit*scale}v-7" stroke="#262520" stroke-width="2" fill="none"/>
      <text x="${35+unit*scale}" y="270">${unit+t(' m',' м')}</text>`;
    svg.dataset.rendered = 'true';
  }

  function update() {
    const rows = BEES7[tag.value], item = rows[Number(slider.value)];
    const history = base.value === 'history';
    const a = item[base.value], b = item[model.value + (history ? '_history' : '')];
    const gain = a[2]-b[2];
    $('before').textContent = metres(a[2]);
    $('after').textContent = metres(b[2]);
    $('gain').textContent = (gain >= .05 ? '+' : '')+metres(Math.abs(gain)<.05?0:gain);
    $('gain').className = gain > 0 ? 'positive' : gain < 0 ? 'negative' : '';
    $('record').textContent = '#'+item.id+' · '+item.time;
    $('miss').textContent = (Number(slider.value)+1)+' / '+rows.length;
    const date = new Date(item.day+'T12:00:00').toLocaleDateString(t('en-GB','ru'),{day:'numeric',month:'long'});
    const count = model.value==='peer' ? item.n : item.labels;
    $('note').textContent = date+t(' · Feeder ',' · Кормушка № ')+item.site+
      t(' · Prior records for ',' · Прошлых танцев для поправки у ')+tag.value+' — '+count+'. '+
      (history ? t('Each dance in the window uses its own profile.','В окне у каждой пчелы своя поправка. ') : '')+
      (!count ? t(' No individual adjustment for this dance.',' Для этого танца личной поправки пока нет.') : '');
    plot(a,b,item.target);
  }
  function select(first=false) {
    const rows = BEES7[tag.value];
    slider.max = rows.length-1;
    slider.disabled = rows.length===1;
    slider.value = first ? rows.findIndex(r=>r.id===720) : rows.length-1;
    update();
  }
  tag.value = 'g27';
  tag.onchange = () => select();
  slider.oninput = base.onchange = model.onchange = update;
  select(true);

  const all = Object.values(BEES7).flat();
  for (const [key,label] of [
    ['single',t('One dance','Один танец')],
    ['peer',t('One dance + profile','Один танец + почерк')],
    ['history',t('Hive history','История улья')],
    ['peer_history',t('History + profile from dances','История + почерк по танцам')],
    ['personal_history',t('History + profile from feeders','История + почерк по кормушкам')]
  ]) {
    const errors = all.map(r=>r[key][2]).sort((a,b)=>a-b);
    const tr = $('scores').insertRow();
    for (const text of [label,metres(errors[Math.floor(errors.length/2)]),errors.filter(e=>e<=100).length])
      tr.insertCell().textContent = text;
  }
})();
