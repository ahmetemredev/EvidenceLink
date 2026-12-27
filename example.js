(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const views = ['source', 'excerpts'];
  const choices = Array.from(document.querySelectorAll('[data-view]'));
  const status = get('announce');
  const current = () => get('excerpts').hidden ? 'source' : 'excerpts';
  function switchView(id) {
    if (!views.includes(id) || id === current()) return;
    for (const view of views) {
      const region = get(view);
      region.hidden = view !== id;
      if (!region.hidden) region.scrollTop = 0;
    }
    for (const button of choices) button.setAttribute('aria-pressed', String(button.dataset.view === id));
    status.textContent = id === 'source'
      ? 'Both full files. Blue marks selected lines. Green marks the fee.'
      : 'Selected lines from both files. Green marks the fee.';
  }
  for (const button of choices) button.addEventListener('click', () => switchView(button.dataset.view));
  document.querySelector('.switch').hidden = false;
  const trace = document.querySelector('.trace');
  trace.hidden = false;
  trace.addEventListener('click', () => {
    const row = get(current()).querySelector('.pin');
    row.focus({ preventScroll: true });
    row.scrollIntoView({ block: 'center', inline: 'nearest' });
    status.textContent = 'rates.py, line 3. REMOTE_FEE equals 250.';
  });
  const select = get('counter');
  select.disabled = false;
  function update() {
    const { before, after } = select.selectedOptions[0].dataset;
    get('reduction').textContent = (100 * (before - after) / before).toFixed(1) + '%';
    get('before').textContent = before;
    get('after').textContent = after;
    for (const [j, n] of [before, after].entries()) {
      const meter = get('m' + j);
      meter.max = Number(before);
      meter.value = Number(n);
      meter.textContent = n;
    }
  }
  select.addEventListener('change', update);
  update();
})();
