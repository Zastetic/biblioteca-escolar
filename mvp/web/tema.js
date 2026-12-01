/* Tema compartilhado: aplica a preferência salva (mesma chave em todas as páginas)
   e liga o toggle. Default: segue o sistema. */
(function(){
  var root = document.documentElement;
  var saved = null;
  try { saved = localStorage.getItem("biblio_tema"); } catch(e) {}
  var preferDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  var theme = saved || (preferDark ? "dark" : "light");
  root.setAttribute("data-theme", theme);

  /* Rodando DENTRO do app instalado (TWA/PWA em tela cheia)? Marca o <html> para a UI
     esconder o convite de baixar o APK — quem está ali já instalou. */
  try {
    var instalado = (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches)
      || window.navigator.standalone === true;
    if (instalado) root.classList.add("app-instalado");
  } catch (e) { /* nada */ }

  /* Cor da barra do sistema = cor do elemento que está no limite de cima da tela.
     No login é a faixa superior (cobalto no claro, limão no escuro); rolando a página,
     passa a ser o que estiver ali naquele momento (fundo do cabeçalho/conteúdo). */
  function rgbParaHex(rgb){
    var m = /rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,\s]+([\d.]+))?\s*\)/.exec(rgb || "");
    if (!m) return rgb;
    return "#" + [m[1], m[2], m[3]].map(function(n){
      return ("0" + parseInt(n, 10).toString(16)).slice(-2);
    }).join("");
  }
  function corNoTopo(){
    var alvo = null;
    try { alvo = document.elementFromPoint(Math.floor(window.innerWidth / 2), 1); } catch (e) {}
    while (alvo && alvo !== document.documentElement) {
      var bg = window.getComputedStyle(alvo).backgroundColor;
      if (bg && bg !== "rgba(0, 0, 0, 0)" && bg !== "transparent") return rgbParaHex(bg);
      alvo = alvo.parentElement;
    }
    return root.getAttribute("data-theme") === "dark" ? "#151a29" : "#f5f2e9";
  }
  var ultimaCor = "";
  function pintarBarraSistema(){
    var cor = corNoTopo();
    if (cor === ultimaCor) return;
    ultimaCor = cor;
    var meta = document.querySelector('meta[name="theme-color"]');
    if (!meta) {
      meta = document.createElement("meta");
      meta.setAttribute("name", "theme-color");
      document.head.appendChild(meta);
    }
    meta.setAttribute("content", cor);
  }
  var agendado = false;
  function repintarDepois(){
    if (agendado) return;
    agendado = true;
    var raf = window.requestAnimationFrame || function(f){ return setTimeout(f, 60); };
    raf(function(){ agendado = false; pintarBarraSistema(); });
  }
  pintarBarraSistema();
  window.addEventListener("load", pintarBarraSistema);
  window.addEventListener("resize", repintarDepois, { passive: true });
  window.addEventListener("scroll", repintarDepois, { passive: true });
  window.addEventListener("orientationchange", repintarDepois, { passive: true });
  document.addEventListener("DOMContentLoaded", pintarBarraSistema);

  window.biblioTema = function(){
    var icon = document.getElementById("themeIcon");
    var label = document.getElementById("themeLabel");
    var t = root.getAttribute("data-theme");
    if (t === "dark") { if(icon) icon.textContent = "☀"; if(label) label.textContent = "Claro"; }
    else { if(icon) icon.textContent = "☾"; if(label) label.textContent = "Escuro"; }
    return t;
  };
  window.biblioToggleTema = function(){
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    try { localStorage.setItem("biblio_tema", next); } catch(e) {}
    root.setAttribute("data-theme", next);
    ultimaCor = "";
    pintarBarraSistema();
    window.biblioTema();
  };
  window.addEventListener("DOMContentLoaded", window.biblioTema);
})();
