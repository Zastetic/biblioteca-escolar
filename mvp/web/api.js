/* Cliente da API — bearer token no header, tratamento de erros uniforme. */
const API = (() => {
  const SESSION_TOKEN = "biblio_token";
  const SESSION_USER = "biblio_usuario";

  function token() { return sessionStorage.getItem(SESSION_TOKEN); }
  function usuario() {
    try { return JSON.parse(sessionStorage.getItem(SESSION_USER) || "null"); }
    catch (e) { return null; }
  }
  function salvarSessao(token, usuario) {
    if (token) sessionStorage.setItem(SESSION_TOKEN, token);
    sessionStorage.setItem(SESSION_USER, JSON.stringify(usuario));
  }
  function limparSessao() {
    sessionStorage.removeItem(SESSION_TOKEN);
    sessionStorage.removeItem(SESSION_USER);
  }

  /* Aba nova (link do QR, favorito, atalho) nasce sem sessionStorage, mas o servidor
     reconhece o cookie de sessão. Aqui o usuário é recuperado e regravado na aba. */
  async function restaurar() {
    if (token()) return usuario();
    try {
      const resp = await fetch("/api/auth/me", { credentials: "same-origin" });
      if (!resp.ok) return null;
      const data = await resp.json();
      if (!data || !data.usuario) return null;
      sessionStorage.setItem(SESSION_USER, JSON.stringify(data.usuario));
      return data.usuario;
    } catch (e) {
      return null;
    }
  }

  async function request(path, opts = {}) {
    const headers = Object.assign({}, opts.headers || {});
    const t = token();
    if (t) headers["Authorization"] = "Bearer " + t;
    if (opts.body && typeof opts.body === "object" && !(opts.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const resp = await fetch(path, Object.assign({}, opts, { headers }));
    if (resp.status === 401 && path !== "/api/auth/login") {
      limparSessao();
      if (location.pathname !== "/login") {
        history.replaceState(null, "", "/login");
        if (window.App && App.router) App.router();
        App.toast("Sessão expirada. Faça login novamente.", "err");
      }
      throw new Error("Não autenticado");
    }
    let data = null;
    try { data = await resp.json(); } catch (e) { /* sem corpo */ }
    if (!resp.ok) {
      const msg = (data && data.detail) ? data.detail : ("Erro " + resp.status);
      throw new Error(msg);
    }
    return data;
  }

  return {
    token, usuario, salvarSessao, limparSessao, restaurar,
    get: (p) => request(p),
    post: (p, body) => request(p, { method: "POST", body }),
    postForm: (p, formData) => request(p, { method: "POST", body: formData }),
    put: (p, body) => request(p, { method: "PUT", body }),
    del: (p) => request(p, { method: "DELETE" }),
  };
})();
