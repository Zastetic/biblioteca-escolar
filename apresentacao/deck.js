/* Navegação das duas apresentações.
   → / espaço / PageDown: próximo · ← / PageUp: anterior · Home/End: pontas
   f: tela cheia · p: imprimir/PDF · ?n: ir direto ao slide N (#5 também funciona) */
(function () {
  const slides = Array.from(document.querySelectorAll('.slide'));
  const bar = document.querySelector('.bar');
  const contador = document.querySelector('#contador');
  let i = 0;

  function ir(n) {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, k) => s.classList.toggle('ativo', k === i));
    if (bar) bar.style.width = ((i + 1) / slides.length * 100) + '%';
    if (contador) contador.textContent = String(i + 1).padStart(2, '0') + ' / ' + String(slides.length).padStart(2, '0');
    history.replaceState(null, '', '#' + (i + 1));
  }

  document.addEventListener('keydown', (e) => {
    if (lightbox && e.key !== 'Escape') { e.preventDefault(); return; }   // foto aberta: setas não trocam de slide
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown' || e.key === ' ' || e.key === 'PageDown') { ir(i + 1); e.preventDefault(); }
    else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp' || e.key === 'PageUp') { ir(i - 1); e.preventDefault(); }
    else if (e.key === 'Home') { ir(0); e.preventDefault(); }
    else if (e.key === 'End') { ir(slides.length - 1); e.preventDefault(); }
    else if (e.key === 'f' || e.key === 'F') { document.documentElement.requestFullscreen?.(); }
    else if (e.key === 'Escape') { if (lightbox) fecharLightbox(); else document.exitFullscreen?.(); }
    else if (e.key === 'p' || e.key === 'P') { window.print(); }
  });

  // ---------- ampliar foto ----------
  let lightbox = null;

  function fecharLightbox() {
    if (!lightbox) return;
    lightbox.classList.remove('on');
    const caixa = lightbox;
    lightbox = null;
    setTimeout(() => caixa.remove(), 170);
  }

  function abrirLightbox(img) {
    fecharLightbox();
    const figura = img.closest('figure');
    const legenda = figura ? (figura.querySelector('figcaption')?.textContent || '') : '';
    lightbox = document.createElement('div');
    lightbox.className = 'lightbox';
    lightbox.innerHTML = `<div class="fechar">clique fora ou Esc para fechar</div>
      <img src="${img.src}" alt="${img.alt || ''}">
      ${legenda ? `<figcaption>${legenda}</figcaption>` : ''}`;
    document.body.appendChild(lightbox);
    requestAnimationFrame(() => lightbox.classList.add('on'));
    lightbox.addEventListener('click', fecharLightbox);
  }

  document.addEventListener('click', (e) => {
    if (lightbox) {                                        // qualquer clique fecha a foto e NÃO troca de slide
      e.preventDefault(); e.stopPropagation(); fecharLightbox(); return;
    }
    const img = e.target.closest('figure img, .printbox img, img.shot, img.capa-img');
    if (img) { e.preventDefault(); e.stopPropagation(); abrirLightbox(img); return; }
  }, true);

  // clique/toque nas laterais também avança
  document.addEventListener('click', (e) => {
    if (lightbox) return;
    if (e.target.closest('a,button,pre,img')) return;
    ir(e.clientX < window.innerWidth * 0.28 ? i - 1 : i + 1);
  });

  window.addEventListener('hashchange', () => {
    const n = parseInt((location.hash || '#1').replace('#', ''), 10);
    if (!isNaN(n) && n - 1 !== i) ir(n - 1);
  });

  const inicial = parseInt((location.hash || '#1').replace('#', ''), 10);
  ir(isNaN(inicial) ? 0 : inicial - 1);
  window.irPara = ir;
})();
