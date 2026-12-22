(() => {
'use strict';
const byId = id => document.getElementById(id);
const spring = byId('april'), summer = byId('june'), mask = byId('mask');
const photo = byId('photo'), overlay = byId('overlay'), statusText = byId('status');
const russian = document.documentElement.lang === 'ru';
const tr = (en, ru) => russian ? ru : en;
if (russian) {
  spring.textContent = '19 апреля';
  summer.textContent = '18 июня';
  mask.parentNode.lastChild.textContent = 'Возможное цветение в апреле';
  document.querySelector('.switch').setAttribute('aria-label','Дата снимка');
  byId('mapTitle').textContent = 'Четыре точки к югу от улья BEL';
  byId('mapDesc').textContent = 'На обоих снимках показаны апрельские направления. Оранжевые точки примерно в километре от улья.';
  byId('fields').querySelector('svg text').textContent = '500 м';
  byId('fields').querySelector('figcaption small').textContent = 'Изменённые данные Copernicus Sentinel (2017) · 20 м на пиксель';
}
const caption = tr(statusText.textContent, 'Оранжевые точки показывают четыре оценки по апрельским танцам. Белые линии идут от улья.');
const fallback = () => {
  statusText.innerHTML = russian ? 'Снимок недоступен. <a href="figures/map-ru.png">Сравнить обе даты.</a>' : 'Image unavailable. <a href="figures/map.png">View both dates side by side.</a>';
};
function render(june) {
  spring.setAttribute('aria-pressed', String(!june));
  summer.setAttribute('aria-pressed', String(june));
  photo.setAttribute('href', june ? 'data/satellite/BEL-june.jpg' : 'data/satellite/BEL.jpg');
  // Selecting a spring-only overlay always restores the corresponding image.
  if (june) mask.checked = false;
  overlay.setAttribute('visibility', mask.checked ? 'visible' : 'hidden');
  statusText.textContent = russian ? (june ? 'Точки те же, что и в апреле. Посмотрите, как изменился цвет полей вокруг них.' :
    mask.checked ? 'Жёлтым выделены участки возможного цветения, серым — облака и пропуски. Оранжевые точки показывают оценки.' : caption) :
    june ? 'The orange dots still show the April estimates. Look at the change in colour around them two months later.' :
    mask.checked ? 'Yellow marks possible flowering in April. Grey marks areas excluded for clouds or other gaps. Orange dots show the four estimates.' : caption;
}
spring.onclick = () => render(false);
summer.onclick = () => render(true);
mask.onchange = () => render(false);
photo.onerror = overlay.onerror = fallback;
function mark(tag, attrs, text = '') {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  node.textContent = text;
  byId('markers').append(node);
}
if (typeof SATELLITE !== 'undefined') {
  const site = SATELLITE.sites.find(s => s.site === 'BEL');
  const [cx, cy] = site.origin;
  const dots = site.models.feeder.filter(d => d.status === 'hit' || d.status === 'miss');
  for (const {x,y} of dots) mark('line', {x1:cx, y1:cy, x2:x, y2:y, stroke:'#fffbed', 'stroke-width':0.45});
  for (const {x,y} of dots) mark('circle', {cx:x, cy:y, r:1.26, fill:'#ec7341', stroke:'#fff', 'stroke-width':0.4});
  mark('circle', {cx, cy, r:1.65, fill:'#272721', stroke:'#fff', 'stroke-width':0.5});
  mark('text', {x:cx+3, y:cy+1}, tr('Hive BEL','Улей BEL'));
  render(false);
} else {
  spring.disabled = summer.disabled = mask.disabled = true;
  fallback();
}
})();
