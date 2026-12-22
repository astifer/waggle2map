// Language belongs to the link, so sharing a page preserves the chosen edition.
(() => {
  const page = location.pathname.split('/').pop() || 'index.html';
  const ru = new URLSearchParams(location.search).get('lang') === 'ru';
  const lang = ru ? 'ru' : 'en';
  const text = (en, russian) => ru ? russian : en;
  const href = file => file + (ru ? '?lang=ru' : '');
  const app = ['map.html', 'satellite.html'].includes(page);
  if (!app) document.documentElement.lang = lang;
  const items = [
    ['index.html', 'Overview', 'Обзор'],
    ['demo.html', 'Live demo', 'Демо'],
    ['research-01.html', 'Research 01', 'Исследование 01'],
    ['research-02.html', 'Research 02', 'Исследование 02'],
    ['research-03.html', 'Research 03', 'Исследование 03'],
    ['research-04.html', 'Research 04', 'Исследование 04'],
    ['research-05.html', 'Research 05', 'Исследование 05'],
    ['research-06.html', 'Research 06', 'Исследование 06'],
    ['methods.html', 'Methods', 'Методика'],
    ['map.html', 'Map', 'Карта'],
    ['satellite.html', 'Satellite', 'Спутник']
  ];
  const link = ([file, en, rus]) =>
    `<a href="${href(file)}" ${file === page ? 'aria-current="page"' : ''}>${text(en,rus)}</a>`;
  const bar = document.createElement('div');
  bar.className = 'mast';
  bar.lang = lang;
  bar.innerHTML = `<div class="mast-row">
    <a class="wordmark" href="${href('index.html')}">waggle<span>2</span>map</a>
    <div role="navigation" aria-label="${text('Project','Разделы проекта')}" id="sections">${items.map(link).join('')}</div>
    <div class="edition" aria-label="${text('Language','Язык')}">
      <a lang="en" href="${page}" ${ru ? '' : 'aria-current="true"'}>EN</a>
      <a lang="ru" href="${page}?lang=ru" ${ru ? 'aria-current="true"' : ''}>RU</a>
    </div>
    <a class="source" aria-label="GitHub" href="https://github.com/astifer/waggle2map">GitHub<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></a>
    <button class="open-menu" type="button" aria-controls="sections" aria-expanded="false" aria-label="${text('Menu','Меню')}"><span></span><span></span></button>
  </div>`;
  if (app) {
    // The two original interactive tools are currently only available in Russian.
    bar.querySelector('.edition').remove();
  }
  document.body.prepend(bar);
  const toggle = bar.querySelector('button');
  function expand(open) {
    toggle.setAttribute('aria-expanded', String(open));
    bar.classList.toggle('expanded', open);
  }
  toggle.onclick = () => {
    const opening = !bar.classList.contains('expanded');
    expand(opening);
    if (opening) bar.querySelector('#sections a').focus({preventScroll: true});
  };
  bar.addEventListener('focusout', event => {
    if (!bar.contains(event.relatedTarget)) expand(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && bar.classList.contains('expanded')) {
      expand(false);
      toggle.focus();
    }
  });
  document.addEventListener('click', e => { if (!bar.contains(e.target)) expand(false); });
  document.addEventListener('DOMContentLoaded', () => {
    if (ru && document.title && document.querySelector('title').dataset.ru) {
      document.title = document.querySelector('title').dataset.ru;
    }
    for (const a of document.querySelectorAll('a[href]')) {
      const file = a.getAttribute('href');
      if (items.some(([name]) => name === file) && !bar.contains(a)) a.href = href(file);
    }
    if (!ru) {
      for (const a of bar.querySelectorAll('#sections a[href="map.html"], #sections a[href="satellite.html"]')) {
        a.title = 'Viewer in Russian';
      }
    }
    if (!app) {
      const foot = document.createElement('footer');
      foot.className = 'end';
      foot.innerHTML = `<a href="${href('index.html')}">waggle2map</a>
        <a href="${href('methods.html')}">${text('Data and methods','Данные и методика')}</a>
        <a href="https://github.com/astifer/waggle2map">GitHub</a>`;
      document.body.append(foot);
    }
  });
})();
