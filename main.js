(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nav = document.getElementById('nav');
  // reveal on scroll
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: .15 });
  document.querySelectorAll('.rv').forEach(el => io.observe(el));
  if (reduce) return;
  // hero 3D parallax with mouse
  const hero = document.querySelector('.hero'), media = document.getElementById('heroMedia');
  const floats = [...document.querySelectorAll('.par')];
  let mx = 0, my = 0;
  addEventListener('mousemove', e => { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; });
  // drag Frank (mouse or finger) with spring back
  const cur = { rx: 0, ry: 0, x: 0, y: 0 }, drag = { on: false, x: 0, y: 0, sx: 0, sy: 0 };
  const lim = v => Math.max(-90, Math.min(90, v));
  if (hero) {
    hero.addEventListener('pointerdown', e => {
      if (e.target.closest('a,button')) return;
      drag.on = true; drag.sx = e.clientX - drag.x; drag.sy = e.clientY - drag.y;
      hero.classList.add('dragging');
    });
    addEventListener('pointermove', e => {
      if (e.pointerType !== 'mouse') { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; }
      if (!drag.on) return;
      drag.x = lim(e.clientX - drag.sx); drag.y = lim(e.clientY - drag.sy);
    });
    const end = () => { drag.on = false; hero.classList.remove('dragging'); };
    addEventListener('pointerup', end); addEventListener('pointercancel', end);
  }
  // 3D book follows mouse/scroll
  const book = document.getElementById('book');
  function frame() {
    const y = scrollY;
    if (nav) nav.classList.toggle('solid', y > 40);
    if (media && y < innerHeight * 1.2) {
      // target: follow pointer, plus drag offset
      const tRy = mx * 16 + drag.x * .12, tRx = -my * 8 - drag.y * .06;
      cur.ry += (tRy - cur.ry) * .12; cur.rx += (tRx - cur.rx) * .12;
      cur.x += (drag.x - cur.x) * .15; cur.y += (drag.y - cur.y) * .15;
      if (!drag.on) { drag.x *= .9; drag.y *= .9; }
      media.style.transform = `translate3d(${cur.x}px, ${cur.y * .5 + y * .25}px, 0) rotateY(${cur.ry}deg) rotateX(${cur.rx}deg) scale(${1.12 + y / 6000})`;
      floats.forEach(f => { const d = +f.dataset.depth; f.style.transform = `translate(${mx * d}px, ${my * d - y * d / 60}px)`; });
    }
    if (book) {
      const r = book.getBoundingClientRect();
      const p = Math.max(-.5, Math.min(.5, (r.top + r.height / 2) / innerHeight - .5));
      book.style.transform = `rotateY(${-28 + p * -30 + mx * 14}deg) rotateX(${6 + my * -8}deg)`;
    }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  // tilt cards
  document.querySelectorAll('.tilt').forEach(c => {
    c.addEventListener('mousemove', e => {
      const r = c.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
      c.style.transform = `perspective(900px) rotateY(${x * 14}deg) rotateX(${-y * 14}deg) translateY(-6px)`;
    });
    c.addEventListener('mouseleave', () => { c.style.transform = ''; });
  });
})();
