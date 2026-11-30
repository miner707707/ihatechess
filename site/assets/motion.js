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
  // The rail figure's plates lift apart as the page scrolls (8B .rail-fig scrub; desktop only).
  const plates = $$('.rail-fig .fig-plate'), guides = $$('.rail-fig .fig-guide'), STEP = 22;
  const base = plates.map((g) => +(/translate\(0 (-?[\d.]+)\)/.exec(g.getAttribute('transform')) || [0, 0])[1]);
  const gy = guides.map((l) => +l.getAttribute('y1'));
  let ticking = false;
  const lift = () => {
    ticking = false;
    const max = document.documentElement.scrollHeight - innerHeight;
    const p = matchMedia('(min-width: 1024px)').matches && max > 0 ? Math.min(1, scrollY / max) : 0;
    plates.forEach((g, i) => g.setAttribute('transform', `translate(0 ${(base[i] - p * (i + 1) * STEP).toFixed(1)})`));
    guides.forEach((l, i) => l.setAttribute('y1', (gy[i] - p * plates.length * STEP).toFixed(1)));
  };
  if (plates.length) {
    addEventListener('scroll', () => { if (!ticking) { ticking = true; requestAnimationFrame(lift); } }, { passive: true });
    addEventListener('resize', lift);
    lift();
  }
  root.dataset.motion = 'ready';
})();
