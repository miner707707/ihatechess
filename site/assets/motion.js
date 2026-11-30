// Motion: marks elements for the reveal effects in motion.css and shows each one once it scrolls into
// view (IntersectionObserver; no libraries). Does nothing unless <html> has the class "motion".
(() => {
  const root = document.documentElement;
  if (!root.classList.contains('motion') || !('IntersectionObserver' in window)) {
    root.classList.remove('motion');
    return;
  }
  const $$ = (sel) => [...document.querySelectorAll(sel)];
  const mark = (sel, cls) => $$(sel).forEach((el) => {
    el.classList.add(cls);
    el.style.setProperty('--i', [...el.parentElement.children].filter((c) => c.classList.contains(cls)).indexOf(el));
  });
  mark('.hero-pills, .hero-foot, .sec-head, .layer-note, .case, .notice, .prose > :not(h1), .steps-list li, .photo-band, .meme, .foot-top > *', 'rv');
  mark('main h1, .layers-text > h2', 'rise');
  mark('.shot-fig, .hero-ph', 'unveil');
  $$('.plans .plan').forEach((p, i) => p.style.setProperty('--i', i));
  $$('.foot .mark').forEach((m) => {  // one span per letter; the wordmark is aria-hidden
    const letters = [...m.textContent].map((c, i) => Object.assign(document.createElement('span'), { className: 'ch', textContent: c }));
    letters.forEach((s, i) => s.style.setProperty('--i', i));
    m.replaceChildren(...letters);
  });
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.add('is-in');
    io.unobserve(e.target);
  }), { rootMargin: '0px 0px -8% 0px' });
  $$('.rv, .rise, .unveil, .plans, .foot .mark').forEach((el) => io.observe(el));
  root.dataset.motion = 'ready';
})();
