/* ============================================================
   Jacoteca · casca de aplicativo para celular
   ------------------------------------------------------------
   Não reescreve o site: acrescenta o que um aplicativo tem e um
   site não tem — barra fixa no topo, navegação inferior, folha
   de conta, alvos de toque grandes — e deixa o CSS (app-celular
   .css) trocar a pele. Só entra em ação com tela de até 860 px
   ou no app instalado; no desktop nada muda.

   Regras de ouro:
   · zero dependência, zero requisição extra (usa a sessão atual)
   · o login/sair/tema continuam sendo os botões do site: aqui
     só clicamos neles (nenhuma lógica duplicada)
   · se qualquer coisa falhar, o site original continua de pé
   ============================================================ */
(function () {
  "use strict";
  if (window.__jcCasca) return;
  window.__jcCasca = true;

  var MQ_CELULAR = window.matchMedia("(max-width: 860px)");
  var MQ_INSTALADO = window.matchMedia("(display-mode: standalone)");

  var ICONE = {
    inicio: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 10.5 12 3.6l8.5 6.9"/><path d="M5.6 9.6V20h12.8V9.6"/><path d="M9.8 20v-5.4h4.4V20"/></svg>',
    livro: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.2A1.2 1.2 0 0 1 5.2 4H10a2.5 2.5 0 0 1 2 1 2.5 2.5 0 0 1 2-1h4.8A1.2 1.2 0 0 1 20 5.2v13.3a.8.8 0 0 1-1.2.7c-1.6-.9-3.3-1.2-4.8-.6-.6.2-1.4.2-2 0-1.5-.6-3.2-.3-4.8.6a.8.8 0 0 1-1.2-.7Z"/><path d="M12 5.2v13.3"/></svg>',
    conta: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8.4" r="3.6"/><path d="M4.8 20.2c.6-3.6 3.6-5.6 7.2-5.6s6.6 2 7.2 5.6"/></svg>',
    painel: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="3.6" width="7" height="7" rx="1.6"/><rect x="13.4" y="3.6" width="7" height="7" rx="1.6"/><rect x="3.6" y="13.4" width="7" height="7" rx="1.6"/><rect x="13.4" y="13.4" width="7" height="7" rx="1.6"/></svg>',
    emprestimos: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 6.5h6.2c1 0 1.5.6 1.5 1.5v10c0-1-.6-1.5-1.6-1.5H4.5Z"/><path d="M19.5 6.5h-4.2c-1 0-1.5.6-1.5 1.5v10c0-1 .6-1.5 1.6-1.5h4.1Z"/><path d="M7 9.6h2.4M7 12.4h2.4"/></svg>',
    alunos: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="9.4" cy="9" r="3.2"/><path d="M3.4 19.4c.5-3.1 2.9-4.9 6-4.9s5.5 1.8 6 4.9"/><path d="M16.2 6.4a3.2 3.2 0 0 1 0 6.2"/><path d="M17.6 14.6c2 .5 3.3 2.2 3.6 4.4"/></svg>',
    voltar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 5 8 12l6.5 7"/></svg>',
    lua: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.4A8.4 8.4 0 0 1 9.6 4 8.6 8.6 0 1 0 20 14.4Z"/></svg>',
    sol: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4.1"/><path d="M12 2.8v2.1M12 19.1v2.1M2.8 12h2.1M19.1 12h2.1M5.5 5.5l1.5 1.5M17 17l1.5 1.5M18.5 5.5 17 7M7 17l-1.5 1.5"/></svg>',
    app: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="6.4" y="2.8" width="11.2" height="18.4" rx="2.6"/><path d="M10.6 18.4h2.8"/></svg>',
    escudo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.2 5.2 6v6c0 4 2.9 7.4 6.8 8.8 3.9-1.4 6.8-4.8 6.8-8.8V6Z"/><path d="m9.4 12.1 1.9 1.9 3.5-3.6"/></svg>',
    qr: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="3.6" width="6.4" height="6.4" rx="1.4"/><rect x="14" y="3.6" width="6.4" height="6.4" rx="1.4"/><rect x="3.6" y="14" width="6.4" height="6.4" rx="1.4"/><path d="M14 14h2.6v2.6H14ZM20.4 20.4h-2.6V18"/></svg>',
    tema: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.2"/><path d="M12 3.8v16.4" /><path d="M12 3.8a8.2 8.2 0 0 1 0 16.4Z" fill="currentColor" stroke="none"/></svg>',
  };

  var ROTULO = {
    "/login": "Entrar",
    "/catalogo": "Catálogo",
    "/meus-emprestimos": "Meus empréstimos",
    "/admin/dashboard": "Painel",
    "/admin/livros": "Acervo",
    "/admin/emprestimos": "Empréstimos",
    "/admin/alunos": "Alunos",
  };

  var ABAS_ALUNO = [
    { chave: "catalogo", rotulo: "Início", icone: ICONE.inicio, href: "/catalogo" },
    { chave: "emprestimos", rotulo: "Empréstimos", icone: ICONE.emprestimos, href: "/meus-emprestimos", badge: true },
    { chave: "conta", rotulo: "Conta", icone: ICONE.conta, acao: "conta" },
  ];
  var ABAS_ADMIN = [
    { chave: "catalogo", rotulo: "Catálogo", icone: ICONE.inicio, href: "/catalogo" },
    { chave: "admin-dashboard", rotulo: "Painel", icone: ICONE.painel, href: "/admin/dashboard" },
    { chave: "admin-livros", rotulo: "Acervo", icone: ICONE.livro, href: "/admin/livros" },
    { chave: "admin-emprestimos", rotulo: "Empréstimos", icone: ICONE.emprestimos, href: "/admin/emprestimos" },
    { chave: "admin-alunos", rotulo: "Alunos", icone: ICONE.alunos, href: "/admin/alunos" },
  ];

  var ref = {};          // elementos da casca
  var montado = false;
  var ultimoCaminho = "";
  var badgeEmprestimos = 0;
  var badgeBuscado = false;

  /* ---------------- utilidades ---------------- */
  function instalado() {
    return MQ_INSTALADO.matches || window.navigator.standalone === true;
  }
  function modoCelular() {
    return MQ_CELULAR.matches || instalado();
  }
  function usuario() {
    try { return JSON.parse(sessionStorage.getItem("biblio_usuario") || "null"); } catch (e) { return null; }
  }
  function caminho() {
    var p = location.pathname.replace(/\/+$/, "");
    return p === "" ? "/" : p;
  }
  function vibrar(ms) {
    try { if (navigator.vibrate) navigator.vibrate(ms || 8); } catch (e) { /* nada */ }
  }
  function iniciais(nome) {
    var partes = String(nome || "").trim().split(/\s+/).filter(Boolean);
    if (!partes.length) return "J";
    if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
    return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
  }
  function paraElemento(html) {
    var t = document.createElement("template");
    t.innerHTML = html.trim();
    return t.content.firstElementChild;
  }
  function aoClicar(no, fn) {
    no.addEventListener("click", function (ev) { ev.preventDefault(); fn(ev); });
  }
  function clicarOriginal(seletor) {
    var alvo = document.querySelector(seletor);
    if (alvo) { alvo.click(); return true; }
    return false;
  }

  /* ---------------- montagem ---------------- */
  function montar() {
    if (montado || !document.body) return;
    montado = true;

    ref.barra = paraElemento(
      '<div class="jc-bar" id="jcBar" role="banner">' +
        '<button class="jc-bar-btn jc-voltar" id="jcVoltar" type="button" aria-label="Voltar" hidden>' + ICONE.voltar + '</button>' +
        '<div class="jc-bar-titulo">' +
          '<span class="jc-marca"><span class="jc-selo">J</span><b>Jacoteca</b></span>' +
          '<span class="jc-rotulo" id="jcRotulo">Catálogo</span>' +
        '</div>' +
        '<div class="jc-bar-acoes" style="display:flex;align-items:center">' +
          '<button class="jc-bar-btn" id="jcTema" type="button" aria-label="Alternar modo claro e escuro">' + ICONE.lua + '</button>' +
          '<button class="jc-bar-btn jc-avatar" id="jcAvatar" type="button" aria-label="Sua conta">J</button>' +
        '</div>' +
      '</div>'
    );
    ref.abas = document.createElement("nav");
    ref.abas.className = "jc-tabs";
    ref.abas.id = "jcTabs";
    ref.abas.setAttribute("aria-label", "Navegação principal");

    ref.scrim = document.createElement("div");
    ref.scrim.className = "jc-scrim";
    ref.scrim.id = "jcScrim";
    ref.scrim.hidden = true;

    ref.folha = paraElemento(
      '<div class="jc-folha" id="jcFolha" role="dialog" aria-modal="true" aria-label="Sua conta" hidden>' +
        '<div class="jc-puxador" id="jcPuxador"></div>' +
        '<div id="jcFolhaCorpo"></div>' +
      '</div>'
    );

    document.body.appendChild(ref.barra);
    document.body.appendChild(ref.abas);
    document.body.appendChild(ref.scrim);
    document.body.appendChild(ref.folha);

    aoClicar(ref.barra.querySelector("#jcVoltar"), function () {
      vibrar(6);
      if (history.length > 1) history.back();
      else if (window.App && App.router) { history.replaceState(null, "", "/catalogo"); App.router(); }
    });
    aoClicar(ref.barra.querySelector("#jcTema"), function () {
      vibrar(6);
      clicarOriginal("#themeToggle");
      setTimeout(sincronizar, 60);
    });
    aoClicar(ref.barra.querySelector("#jcAvatar"), function () { vibrar(8); abrirConta(); });
    aoClicar(ref.scrim, fecharFolha);
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && ref.folha && !ref.folha.hidden) fecharFolha();
    });
    ligarArraste();
    ligarRolagem();
    ligarHistorico();
  }

  /* ---------------- barra: encolhe ao rolar ---------------- */
  function ligarRolagem() {
    var agendado = false;
    function aplicar() {
      agendado = false;
      var compacta = (window.scrollY || 0) > 42;
      if (ref.barra) ref.barra.classList.toggle("is-compacta", compacta);
    }
    window.addEventListener("scroll", function () {
      if (!agendado) { agendado = true; window.requestAnimationFrame(aplicar); }
    }, { passive: true });
    aplicar();
  }

  /* ---------------- histórico: o app.js troca de tela sem recarregar ---------------- */
  function ligarHistorico() {
    ["pushState", "replaceState"].forEach(function (nome) {
      var original = history[nome];
      if (!original || original.__jc) return;
      var envolvido = function () {
        var r = original.apply(this, arguments);
        agendar();
        return r;
      };
      envolvido.__jc = true;
      history[nome] = envolvido;
    });
    window.addEventListener("popstate", agendar);
    window.addEventListener("focus", agendar);
    if (window.MutationObserver) {
      var alvo = document.getElementById("view");
      if (alvo) {
        var espera = null;
        new MutationObserver(function () {
          if (espera) return;
          espera = setTimeout(function () { espera = null; sincronizar(); }, 70);
        }).observe(alvo, { childList: true, subtree: true });
      }
    }
  }
  var agendadoTimer = null;
  function agendar() {
    if (agendadoTimer) return;
    agendadoTimer = setTimeout(function () { agendadoTimer = null; sincronizar(); }, 40);
    setTimeout(sincronizar, 220);
  }

  /* ---------------- sincronização com a tela atual ---------------- */
  function abasDe(u) {
    return u && u.is_admin ? ABAS_ADMIN : ABAS_ALUNO;
  }

  function desenharAbas(u) {
    var lista = abasDe(u);
    var p = caminho();
    var atual = p.indexOf("/livro/") === 0 ? "livro" : p.replace(/^\/(admin\/)?/, "");
    var html = lista.map(function (aba) {
      var ativo = aba.chave === atual;
      var conteudo =
        aba.icone + '<span class="jc-tab-lbl">' + aba.rotulo + "</span>" +
        (aba.badge && badgeEmprestimos > 0 ? '<span class="jc-tab-badge">' + badgeEmprestimos + "</span>" : "");
      if (aba.href) {
        return '<a class="jc-tab" href="' + aba.href + '"' + (ativo ? ' aria-current="page"' : "") + ">" + conteudo + "</a>";
      }
      return '<button class="jc-tab" type="button" data-acao="' + aba.acao + '"' + (ativo ? ' aria-current="page"' : "") + ">" + conteudo + "</button>";
    }).join("");
    if (ref.abas.innerHTML === html) return;
    ref.abas.innerHTML = html;
    Array.prototype.forEach.call(ref.abas.querySelectorAll("[data-acao]"), function (no) {
      aoClicar(no, function () { vibrar(8); abrirConta(); });
    });
    Array.prototype.forEach.call(ref.abas.querySelectorAll("a.jc-tab"), function (no) {
      no.addEventListener("click", function () {
        vibrar(6);
        if (no.getAttribute("aria-current") === "page") window.scrollTo({ top: 0, behavior: "smooth" });
      });
    });
  }

  function sincronizar() {
    if (!document.body) return;
    var celular = modoCelular();
    document.body.classList.toggle("modo-app", celular);
    if (!celular) {
      document.body.classList.remove("sem-chrome");
      return;
    }
    if (!montado) montar();

    var u = usuario();
    var p = caminho();
    var titulo = p.indexOf("/livro/") === 0 ? "Livro" : (ROTULO[p] || "Jacoteca");
    var semCasca = !u || p === "/login";
    document.body.classList.toggle("sem-chrome", semCasca);
    ref.barra.hidden = semCasca;
    ref.abas.hidden = semCasca;
    if (semCasca) { fecharFolha(); return; }

    ref.barra.querySelector("#jcRotulo").textContent = titulo;
    ref.barra.querySelector("#jcVoltar").hidden = p.indexOf("/livro/") !== 0;

    var av = ref.barra.querySelector("#jcAvatar");
    av.textContent = iniciais(u.nome);
    av.setAttribute("aria-label", "Conta de " + (u.nome || "usuário"));

    var tema = document.documentElement.getAttribute("data-theme") === "dark" ? "sol" : "lua";
    var btnTema = ref.barra.querySelector("#jcTema");
    if (btnTema.dataset.tema !== tema) {
      btnTema.dataset.tema = tema;
      btnTema.innerHTML = ICONE[tema];
      btnTema.setAttribute("aria-label", tema === "sol" ? "Usar modo claro" : "Usar modo escuro");
    }

    desenharAbas(u);
    if (ultimoCaminho !== p) {
      ultimoCaminho = p;
      window.scrollTo(0, 0);
      atualizarBadge(u);
    }
    if (!badgeBuscado && u && !u.is_admin) { badgeBuscado = true; atualizarBadge(u); }
  }

  function atualizarBadge(u) {
    if (!u || u.is_admin || !window.API || !API.get) return;
    API.get("/api/emprestimos/meus").then(function (dados) {
      var lista = (dados && dados.emprestimos) || (Array.isArray(dados) ? dados : []);
      var ativos = lista.filter(function (e) {
        var s = (e.status || "").toLowerCase();
        return s === "ativo" || s === "pronto" || s === "solicitado";
      }).length;
      if (ativos !== badgeEmprestimos) { badgeEmprestimos = ativos; desenharAbas(usuario()); }
    }).catch(function () { /* sem badge é melhor que badge errado */ });
  }

  /* ---------------- folha de conta ---------------- */
  var focoAnterior = null;

  function montarConta(u) {
    var tema = document.documentElement.getAttribute("data-theme") === "dark";
    var admin = !!(u && u.is_admin);
    var papel = admin ? "Bibliotecário" : (u && u.tipo === "professor" ? "Professor" : "Leitor");
    var detalhe = "RA " + (u.ra || "—") + " · " + papel + (u.turma ? " · " + u.turma : "");

    var baixar = "";
    if (!instalado() && !document.documentElement.classList.contains("app-instalado")) {
      var origem = document.querySelector(".app-link") || document.querySelector(".login-app");
      var href = (origem && origem.getAttribute("href")) || "/download/jacoteca.apk";
      baixar = '<a class="jc-linha" href="' + href + '" download>' + ICONE.app +
        "<span>Baixar app Android<small style=\"display:block\">instala direto, sem loja</small></span></a>";
    }

    var comoAluno = admin
      ? '<a class="jc-linha" href="/catalogo">' + ICONE.livro + "<span>Ver como aluno</span></a>"
      : "";

    return (
      '<div class="jc-conta-topo">' +
        '<div class="jc-conta-avatar">' + iniciais(u.nome) + "</div>" +
        "<div><b>" + (u.nome || "Visitante") + '</b><div class="jc-conta-sub">' + detalhe + "</div></div>" +
      "</div>" +
      '<div class="jc-lista">' +
        '<button class="jc-linha" type="button" data-conta="tema">' + ICONE.tema +
          "<span>Aparência</span><small>" + (tema ? "Escuro" : "Claro") + "</small></button>" +
        comoAluno +
        baixar +
        '<a class="jc-linha" href="/acesso" data-recarga>' + ICONE.qr + "<span>Acesso por QR Code</span></a>" +
        '<a class="jc-linha" href="/privacidade" data-recarga>' + ICONE.escudo + "<span>Privacidade e termos (LGPD)</span></a>" +
      "</div>" +
      '<button class="jc-sair" type="button" data-conta="sair">Sair da conta</button>' +
      '<div class="jc-verso">Jacoteca · biblioteca escolar<br>Empréstimo mediante RA ou RG</div>'
    );
  }

  function abrirConta() {
    var u = usuario();
    if (!u) return;
    focoAnterior = document.activeElement;
    var corpo = ref.folha.querySelector("#jcFolhaCorpo");
    corpo.innerHTML = montarConta(u);
    ligarBotoesConta(corpo);
    ref.scrim.hidden = false;
    ref.folha.hidden = false;
    document.body.classList.add("jc-travado");
    window.requestAnimationFrame(function () {
      ref.scrim.classList.add("aberto");
      ref.folha.classList.add("aberta");
    });
    var primeiro = ref.folha.querySelector("button, a");
    if (primeiro) setTimeout(function () { primeiro.focus({ preventScroll: true }); }, 220);
  }

  function ligarBotoesConta(corpo) {
    Array.prototype.forEach.call(corpo.querySelectorAll("[data-conta]"), function (no) {
      aoClicar(no, function () {
        if (no.dataset.conta === "tema") {
          clicarOriginal("#themeToggle");
          setTimeout(function () { corpo.innerHTML = montarConta(usuario()); ligarBotoesConta(corpo); sincronizar(); }, 80);
        } else if (no.dataset.conta === "sair") {
          fecharFolha();
          setTimeout(function () { clicarOriginal("#btnSair"); }, 180);
        }
      });
    });
    Array.prototype.forEach.call(corpo.querySelectorAll('a[data-recarga]'), function (no) {
      no.addEventListener("click", function () { fecharFolha(); });
    });
  }

  function fecharFolha() {
    if (!ref.folha || ref.folha.hidden) return;
    ref.scrim.classList.remove("aberto");
    ref.folha.classList.remove("aberta");
    ref.folha.style.transform = "";
    document.body.classList.remove("jc-travado");
    setTimeout(function () {
      ref.folha.hidden = true;
      ref.scrim.hidden = true;
    }, 300);
    if (focoAnterior && focoAnterior.focus) {
      try { focoAnterior.focus({ preventScroll: true }); } catch (e) { /* nada */ }
    }
  }

  function ligarArraste() {
    var y0 = null, dy = 0;
    ref.folha.addEventListener("pointerdown", function (e) {
      if (ref.folha.scrollTop > 2) return;
      if (!e.target.closest(".jc-puxador, .jc-conta-topo")) return;
      y0 = e.clientY; dy = 0;
      ref.folha.style.transition = "none";
    });
    window.addEventListener("pointermove", function (e) {
      if (y0 === null) return;
      dy = Math.max(0, e.clientY - y0);
      ref.folha.style.transform = "translateY(" + dy + "px)";
    });
    window.addEventListener("pointerup", function () {
      if (y0 === null) return;
      ref.folha.style.transition = "";
      if (dy > 90) fecharFolha();
      else ref.folha.style.transform = "";
      y0 = null;
    });
  }

  /* ---------------- início ---------------- */
  function iniciar() {
    if (!document.body) return;
    if (!modoCelular()) {
      // desktop: garante que nada da casca fique sobrando
      if (montado) {
        ref.barra.hidden = true;
        ref.abas.hidden = true;
        fecharFolha();
      }
      document.body.classList.remove("modo-app", "sem-chrome");
      return;
    }
    montar();
    sincronizar();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", iniciar);
  } else {
    iniciar();
  }
  if (MQ_CELULAR.addEventListener) {
    MQ_CELULAR.addEventListener("change", iniciar);
    MQ_INSTALADO.addEventListener("change", iniciar);
  } else if (MQ_CELULAR.addListener) {
    MQ_CELULAR.addListener(iniciar);
    MQ_INSTALADO.addListener(iniciar);
  }
  // o app.js pode revalidar a sessão (nome/turma) depois do primeiro paint
  setTimeout(sincronizar, 700);
  setTimeout(sincronizar, 2000);
})();
