for (const panel of document.querySelectorAll('.calc')) {
  const input = panel.querySelector('input');
  const outputs = panel.querySelectorAll('output');
  const bars = panel.querySelectorAll('.track div');
  const ru = input.id === 'time-ru';
  const locale = ru ? 'ru-RU' : 'en-GB';
  function measure() {
    const t = input.valueAsNumber;
    const values = [170 + 1380 * t, 1000 * (t - 0.17) / 1.38];
    outputs[0].value = t.toLocaleString(locale, {minimumFractionDigits: 2}) + (ru ? ' с' : ' s');
    input.setAttribute('aria-valuetext', outputs[0].value);
    values.forEach((v, i) => {
      outputs[i+1].value = Math.round(v).toLocaleString(locale) + (ru ? ' м' : ' m');
      bars[i].style.width = (100 * v / 4310) + '%';
    });
  }
  input.addEventListener('input', measure);
  measure();
}
