/* /privacidade — mostra o que está salvo no navegador e permite apagar (LGPD art. 18).
   Não lê nem mostra o token: só diz se existe sessão. */
(function(){
  var toggle = document.getElementById("themeToggle");
  if (toggle) toggle.addEventListener("click", function(){ window.biblioToggleTema(); });

  var elTema = document.getElementById("defTema");
  var elSessao = document.getElementById("defSessao");
  var elCookie = document.getElementById("defCookie");
  var btn = document.getElementById("btnLimpar");
  var status = document.getElementById("defStatus");

  function tema() {
    var t = null;
    try { t = localStorage.getItem("biblio_tema"); } catch (e) {}
    var atual = document.documentElement.getAttribute("data-theme");
    if (!t) return (atual === "dark" ? "Escuro" : "Claro") + " (padrão do sistema)";
    return t === "dark" ? "Escuro" : "Claro";
  }

  function sessaoAba() {
    try { return sessionStorage.getItem("biblio_token") ? "logado nesta aba" : "nenhuma"; }
    catch (e) { return "indisponível"; }
  }

  function pintar() {
    if (elTema) elTema.textContent = tema();
    if (elSessao) elSessao.textContent = sessaoAba();
  }

  /* O cookie de sessão é HttpOnly: o JavaScript NÃO consegue lê-lo (é o que protege a
     sessão de XSS). Para saber se existe, perguntamos ao servidor. */
  function conferirServidor() {
    if (!elCookie) return;
    elCookie.textContent = "verificando…";
    fetch("/api/auth/me", { credentials: "same-origin" })
      .then(function(r){ return r.ok ? r.json() : null; })
      .then(function(d){
        var u = d && d.usuario;
        elCookie.textContent = u ? "ativo (" + (u.nome || "logado") + ")" : "nenhum";
      })
      .catch(function(){ elCookie.textContent = "sem conexão"; });
  }

  if (btn) {
    btn.addEventListener("click", function(){
      btn.disabled = true;
      if (status) status.textContent = "apagando…";
      // revoga a sessão no servidor (se houver) antes de limpar o navegador
      fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" })
        .catch(function(){})
        .then(function(){
          try { localStorage.clear(); } catch (e) {}
          try { sessionStorage.clear(); } catch (e) {}
          document.documentElement.setAttribute("data-theme",
            (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) ? "dark" : "light");
          pintar();
          if (window.biblioTema) window.biblioTema();
          conferirServidor();
          if (status) status.textContent = "definições apagadas.";
          btn.disabled = false;
        });
    });
  }

  pintar();
  conferirServidor();
})();
