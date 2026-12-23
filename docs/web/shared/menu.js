// Public URLs stay at the site root so old links, GitHub Pages and file:// share one layout.
(() => {
  const page = location.pathname.split('/').pop() || 'index.html';
  const ru = new URLSearchParams(location.search).get('lang') === 'ru';
  const text = (en, russian) => ru ? russian : en;
  const href = file => file + (ru ? '?lang=ru' : '');
  const tools = ['map.html', 'satellite.html'];
  const app = tools.includes(page);
  if (!app) document.documentElement.lang = text('en','ru');

  const items = [
    ['index.html', 'Overview', 'Обзор'],
    ['demo.html', 'Live demo', 'Демо'],
    ['research-01.html', 'Flowering fields', 'Цветущие поля'],
    ['research-02.html', 'Distance calibration', 'Калибровка расстояния'],
    ['research-03.html', 'Field surveys', 'Полевые наблюдения'],
    ['research-04.html', 'Feeder accuracy', 'Точность прогноза'],
    ['research-05.html', 'Counting feeders', 'Поиск нескольких кормушек'],
    ['research-06.html', 'History and satellite imagery', 'История танцев и спутник'],
    ['research-07.html', 'Individual bees', 'Почерк пчелы'],
    ['methods.html', 'Methods', 'Методика'],
    ['map.html', 'Map', 'Карта'],
    ['satellite.html', 'Satellite', 'Спутник']
  ];
  const isStudy = ([file]) => file.startsWith('research-');
  const studies = items.filter(isStudy);
  const link = ([file, en, rus]) => {
    const no = file.match(/^research-(\d+)\.html$/)?.[1];
    const title = !ru && tools.includes(file) ? ' title="Viewer in Russian"' : '';
    return `<a href="${href(file)}"${title} ${file===page?'aria-current="page"':''}>${no?`<span>${no}</span>`:''}${text(en,rus)}</a>`;
  };
  const menu = `<details class="studies">
    <summary>${text('Research','Исследования')}<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="m2 5 5 5 5-5" stroke="currentColor" fill="none" stroke-width="1.5"/></svg></summary>
    <div>${studies.map(link).join('')}</div>
  </details>`;
  const bar = document.createElement('div');
  bar.className = 'mast';
  bar.lang = text('en','ru');
  bar.innerHTML = `<div class="mast-row">
    <a class="wordmark" href="${href('index.html')}">waggle<span>2</span>map</a>
    <div role="navigation" aria-label="${text('Project','Разделы проекта')}" id="sections">
      ${items.map(item=>!isStudy(item)?link(item):item===studies[0]?menu:'').join('')}
    </div>
    <div class="edition" aria-label="${text('Language','Язык')}">
      <a lang="en" href="${page}" ${ru?'':'aria-current="true"'}>EN</a>
      <a lang="ru" href="${page}?lang=ru" ${ru?'aria-current="true"':''}>RU</a>
    </div>
    <a class="source" href="https://github.com/astifer/waggle2map">GitHub<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></a>
    <button class="open-menu" type="button" aria-controls="sections" aria-expanded="false" aria-label="${text('Menu','Меню')}"><span></span><span></span></button>
  </div>`;
  if (app) bar.querySelector('.edition').remove();
  document.body.prepend(bar);
  const toggle = bar.querySelector('.open-menu');
  const group = bar.querySelector('.studies');
  function expand(open) {
    group.open=false;
    toggle.setAttribute('aria-expanded',String(open));
    bar.classList.toggle('expanded',open);
  }
  toggle.onclick=()=>{
    const opening=!bar.classList.contains('expanded');
    expand(opening);
    if(opening) bar.querySelector('#sections a').focus({preventScroll:true});
  };
  document.addEventListener('keydown',event=>{
    if(event.key!=='Escape') return;
    if(group.open) {
      group.open=false;
      group.querySelector('summary').focus();
    } else if(bar.classList.contains('expanded')){
      expand(false);
      toggle.focus();
    }
  });
  function closeOutside(event){
    if(!bar.contains(event.target)) expand(false);
    else if(!group.contains(event.target)) group.open=false;
  }
  document.addEventListener('focusin',closeOutside);
  document.addEventListener('click',closeOutside);
  document.addEventListener('DOMContentLoaded',()=>{
    const title=document.querySelector('title');
    if(ru && title?.dataset.ru) document.title=title.dataset.ru;
    const pages=new Set(items.map(([name])=>name));
    for(const a of document.querySelectorAll('a[href]')){
      const file=a.getAttribute('href');
      if(pages.has(file)&&!bar.contains(a)) a.href=href(file);
    }
    if(!app){
      const foot=document.createElement('footer');
      foot.className='end';
      foot.innerHTML=`<a href="${href('index.html')}">waggle2map</a>
        <a href="${href('methods.html')}">${text('Data and methods','Данные и методика')}</a>
        <a href="https://github.com/astifer/waggle2map">GitHub</a>`;
      document.body.append(foot);
    }
  });
})();
