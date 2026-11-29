// Mobile menu: open/close the rail navigation. No libraries.
(() => {
  const rail = document.querySelector('.rail');
  const btn = rail && rail.querySelector('.menu-btn');
  if (!btn) return;
  const set = (open) => {
    rail.classList.toggle('is-open', open);
    btn.setAttribute('aria-expanded', String(open));
    btn.setAttribute('aria-label', open ? btn.dataset.closeLabel : btn.dataset.openLabel);
    document.body.classList.toggle('menu-open', open);
  };
  btn.addEventListener('click', () => set(!rail.classList.contains('is-open')));
  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && rail.classList.contains('is-open')) { set(false); btn.focus(); }  // keep keyboard focus
  });
})();
