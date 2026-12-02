"""Testes de fumaça do MVP — roda contra o servidor (default http://127.0.0.1:8123).

Fluxo testado: solicitação → preparo → retirada → devolução (+ cancelamento e expiração).
Uso: TEST_BASE=http://127.0.0.1:PORT ./venv/bin/python tests/test_api.py
Atenção: a suíte mexe no banco — rode com banco descartável (BIBLIO_DB).
"""
import os
import re
import sqlite3
import sys

import requests

BASE = os.environ.get("TEST_BASE", "http://127.0.0.1:8123")
DB = os.environ.get("BIBLIO_DB", "")
ok = 0
falhas = []


def check(nome, cond, extra=""):
    global ok
    if cond:
        ok += 1
        print(f"  PASS  {nome}")
    else:
        falhas.append(nome)
        print(f"  FAIL  {nome} {extra}")


def login(ra, senha):
    r = requests.post(f"{BASE}/api/auth/login", json={"ra": ra, "senha": senha})
    return r.status_code, r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text


def auth(token):
    return {"Authorization": f"Bearer {token}"}


print("== 0. Formulário de foto e CSP ==")
r = requests.get(f"{BASE}/", timeout=10)
check("página pública carrega (200)", r.status_code == 200)
html = r.text if r.status_code == 200 else ""
app_version = re.search(r'app\.js\?v=([^\" ]+)', html)
css_version = re.search(r'estilo\.css\?v=([^\" ]+)', html)
check("assets do formulário têm cache-buster", app_version is not None and css_version is not None)
app_js = requests.get(f"{BASE}/app.js?v={app_version.group(1)}", timeout=10).text if app_version else ""
css = requests.get(f"{BASE}/estilo.css?v={css_version.group(1)}", timeout=10).text if css_version else ""
check("botão explícito de preenchimento presente", 'id="btnCapaPreencher"' in app_js and "Preencher automaticamente" in app_js)
check("foto e capa de catálogo têm previews separados", 'id="fCapaPreviewFigure"' in app_js and 'id="fCapaCatalogPreviewFigure"' in app_js)
img_src = next((part for part in r.headers.get("Content-Security-Policy", "").split(";") if part.strip().startswith("img-src")), "")
check("CSP permite preview local por blob:", "blob:" in img_src)


print("== 1. Autenticação ==")
st, j = login("987654321", "aluno123")
check("login aluno ok (200)", st == 200 and j["token"] and not j["usuario"]["is_admin"])
aluno = j["token"]

st, j = login("123456789", "admin123")
check("login admin ok (200, is_admin)", st == 200 and j["usuario"]["is_admin"])
admin = j["token"]

# Professor: a SED identifica servidor pelo RG (usuário `rg<RG>sp`); o mesmo campo aceita
# o RG com prefixo, com pontos ou só os números.
st, j = login("rg112233445", "prof123")
check("login professor por RG (200, tipo professor)", st == 200 and j["usuario"]["tipo"] == "professor")
professor = j["token"] if st == 200 else ""
st, j = login("RG 112.233.445", "prof123")
check("RG com pontos e prefixo maiúsculo entra", st == 200 and j["usuario"]["ra"] == "rg112233445sp")
st, j = login("112233445", "prof123")
check("professor digitando só os números do RG entra", st == 200 and j["usuario"]["tipo"] == "professor")
check("professor não tem turma", st == 200 and j["usuario"]["turma"] == "")
if professor:
    r = requests.get(f"{BASE}/api/admin/dashboard", headers=auth(professor))
    check("professor não é admin (403)", r.status_code == 403)

st, j = login("987654321", "senha_errada")
check("login senha errada (401)", st == 401)

r = requests.get(f"{BASE}/api/livros")
check("livros sem token (401)", r.status_code == 401)

print("== 2. Perfis ==")
r = requests.post(f"{BASE}/api/livros", headers=auth(aluno), json={"titulo": "X", "total_exemplares": 1})
check("aluno cria livro (403)", r.status_code == 403)
r = requests.get(f"{BASE}/api/admin/dashboard", headers=auth(aluno))
check("aluno acessa dashboard admin (403)", r.status_code == 403)
r = requests.get(f"{BASE}/api/admin/dashboard", headers=auth(admin))
check("admin acessa dashboard (200)", r.status_code == 200)

print("== 3. Livros ==")
r = requests.get(f"{BASE}/api/livros", headers=auth(aluno))
check("lista livros (200, >=12)", r.status_code == 200 and len(r.json()) >= 12)
r = requests.post(f"{BASE}/api/livros", headers=auth(admin), json={
    "titulo": "Teste de Criação", "autor": "QA", "genero": "Ficção",
    "ano": 2026, "isbn": "000", "sinopse": "livro de teste", "total_exemplares": 2})
check("admin cria livro (201)", r.status_code == 201)
livro_id = r.json()["id"]
r = requests.put(f"{BASE}/api/livros/{livro_id}", headers=auth(admin), json={
    "titulo": "Teste de Criação (editado)", "autor": "QA", "genero": "Ficção",
    "ano": 2026, "isbn": "000", "sinopse": "editado", "total_exemplares": 2})
check("admin edita livro (200)", r.status_code == 200)

print("== 4. Solicitação (aluno) ==")
r = requests.get(f"{BASE}/api/livros?q=Dom Casmurro", headers=auth(aluno))
dom_id = r.json()[0]["id"]
dom_disp = r.json()[0]["disponiveis"]

# Bruno tem 2 ativos no seed (1984 atrasado + O Cortiço). Limites: 2 pendentes / 3 ativos.
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": dom_id})
check("aluno solicita Dom Casmurro (201, solicitado)", r.status_code == 201 and r.json()["status"] == "solicitado")
dom_emp = r.json()["id"]

r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": dom_id})
check("mesmo livro de novo (400)", r.status_code == 400 and "já tem" in r.json()["detail"])

r = requests.get(f"{BASE}/api/livros/{dom_id}", headers=auth(aluno))
check("exemplar reservado (disp -1)", r.status_code == 200 and r.json()["disponiveis"] == dom_disp - 1)

r = requests.get(f"{BASE}/api/livros?q=1984", headers=auth(aluno))
q84 = r.json()[0]
check("1984 esgotado no seed", q84["disponiveis"] == 0)
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": q84["id"]})
check("pegar livro esgotado (400)", r.status_code == 400)

r = requests.get(f"{BASE}/api/livros?q=O Pequeno Príncipe", headers=auth(aluno))
pp_id = r.json()[0]["id"]
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": pp_id})
check("2ª solicitação ok (201)", r.status_code == 201)
pp_emp = r.json()["id"]

r = requests.get(f"{BASE}/api/livros?q=Grande Sertão", headers=auth(aluno))
gs_id = r.json()[0]["id"]
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": gs_id})
check("3ª pendente bloqueada (400, limite 2)", r.status_code == 400 and "aguardando retirada" in r.json()["detail"])

print("== 5. Cancelamento ==")
r = requests.post(f"{BASE}/api/emprestimos/cancelar", headers=auth(aluno), json={"emprestimo_id": pp_emp})
check("aluno cancela a própria solicitação (200)", r.status_code == 200)
r = requests.get(f"{BASE}/api/livros/{pp_id}", headers=auth(aluno))
check("exemplar volta ao acervo (disp +1)", r.status_code == 200 and r.json()["disponiveis"] > 0)
# empréstimo já retirado (1984 do Bruno, ativo no seed) não pode ser cancelado
r = requests.get(f"{BASE}/api/emprestimos/meus", headers=auth(aluno))
ativo_seed = [e for e in r.json() if e["status"] == "ativo"][0]
r = requests.post(f"{BASE}/api/emprestimos/cancelar", headers=auth(aluno), json={"emprestimo_id": ativo_seed["id"]})
check("cancelar empréstimo já retirado (400)", r.status_code == 400)

# Carla (sem nada) solicita; Bruno tenta cancelar o dela
st_c, j_c = login("555666777", "aluno123")
carla = j_c["token"]
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(carla), json={"livro_id": pp_id})
check("Carla solicita Pequeno Príncipe (201)", r.status_code == 201)
pp_carla = r.json()["id"]
r = requests.post(f"{BASE}/api/emprestimos/cancelar", headers=auth(aluno), json={"emprestimo_id": pp_carla})
check("aluno não cancela solicitação alheia (403)", r.status_code == 403)

print("== 6. Preparo e retirada (admin) ==")
r = requests.post(f"{BASE}/api/emprestimos/preparar", headers=auth(aluno), json={"emprestimo_id": dom_emp})
check("aluno tenta preparar (403)", r.status_code == 403)
r = requests.post(f"{BASE}/api/emprestimos/retirar", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("retirar antes de preparar (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/emprestimos/preparar", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("admin prepara (200, pronto)", r.status_code == 200)
r = requests.post(f"{BASE}/api/emprestimos/preparar", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("preparar de novo (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/emprestimos/retirar", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("admin registra retirada (200, ativo + prevista)", r.status_code == 200
      and r.json().get("data_prevista"))

print("== 7. Devolução ==")
r = requests.post(f"{BASE}/api/emprestimos/devolver", headers=auth(aluno), json={"emprestimo_id": dom_emp})
check("aluno tenta devolver (403)", r.status_code == 403)
r = requests.post(f"{BASE}/api/emprestimos/devolver", headers=auth(admin), json={"emprestimo_id": pp_carla})
check("devolver solicitação ainda não retirada (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/emprestimos/devolver", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("admin devolve (200)", r.status_code == 200)
r = requests.post(f"{BASE}/api/emprestimos/devolver", headers=auth(admin), json={"emprestimo_id": dom_emp})
check("devolver duas vezes (400)", r.status_code == 400)

print("== 8. Expiração automática (prazo de preparação) ==")
if DB and os.path.exists(DB):
    conn = sqlite3.connect(DB)
    try:
        conn.execute("UPDATE emprestimos SET status='solicitado', data_solicitacao=date('now','-5 days'),"
                     " data_preparado=NULL, data_emprestimo=NULL, data_prevista=NULL"
                     " WHERE id=?", (pp_carla,))
        conn.execute("UPDATE livros SET disponiveis = disponiveis - 1 WHERE id=?", (pp_id,))
        conn.commit()
    finally:
        conn.close()
    r = requests.get(f"{BASE}/api/emprestimos/meus", headers=auth(carla))
    meus = r.json()
    expirado = [e for e in meus if e["id"] == pp_carla]
    check("solicitação vencida vira expirada", bool(expirado) and expirado[0]["status"] == "expirada")
    r = requests.get(f"{BASE}/api/livros/{pp_id}", headers=auth(aluno))
    check("exemplar liberado após expirar (disp +1)", r.status_code == 200 and r.json()["disponiveis"] > 0)
else:
    print("  SKIP  expiração (BIBLIO_DB não informado)")

print("== 9. Busca de devolução (nome + livro) ==")
r = requests.get(f"{BASE}/api/emprestimos?busca=bruno 1984&somente_ativos=true", headers=auth(admin))
check("busca nome+livro acha 1984 do Bruno", r.status_code == 200 and len(r.json()) >= 1
      and r.json()[0]["titulo"] == "1984")
r = requests.get(f"{BASE}/api/emprestimos?status=solicitado", headers=auth(admin))
check("filtro por status funcionando", r.status_code == 200)

print("== 10. Logout revoga token ==")
r = requests.post(f"{BASE}/api/auth/logout", headers=auth(aluno))
check("logout (200)", r.status_code == 200)
r = requests.get(f"{BASE}/api/livros", headers=auth(aluno))
check("token revogado falha (401)", r.status_code == 401)

print("== 11. Rate limit / lockout ==")
# O limite é configurável (LOGIN_MAX_TENTATIVAS, default 8): o teste acompanha o valor do servidor.
LIMITE = int(os.environ.get("LOGIN_MAX_TENTATIVAS", "8"))
codigos = []
for i in range(LIMITE + 1):
    r = requests.post(f"{BASE}/api/auth/login", json={"ra": "999999999", "senha": "errada"})
    codigos.append(r.status_code)
check(f"{LIMITE} falhas -> 429 na seguinte", codigos[-1] == 429, str(codigos))
check("falhas antes do limite não bloqueiam", all(c in (401, 400) for c in codigos[:-1]), str(codigos))

print("== 12. Config e admins ==")
r = requests.put(f"{BASE}/api/admin/config", headers=auth(admin), json={
    "prazo_emprestimo_dias": 21, "limite_livros_por_aluno": 4,
    "prazo_preparacao_dias": 3, "limite_solicitacoes_pendentes": 1})
check("config atualizada (200)", r.status_code == 200
      and r.json()["prazo_emprestimo_dias"] == 21 and r.json()["prazo_preparacao_dias"] == 3)
r = requests.put(f"{BASE}/api/admin/config", headers=auth(admin), json={
    "prazo_emprestimo_dias": 14, "limite_livros_por_aluno": 3,
    "prazo_preparacao_dias": 2, "limite_solicitacoes_pendentes": 2})
check("config restaurada", r.status_code == 200)
r = requests.delete(f"{BASE}/api/admin/admins/123456789", headers=auth(admin))
check("admin nao remove a si mesmo (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/admin/admins", headers=auth(admin), json={"ra": "555666777"})
check("adiciona admin (201)", r.status_code == 201)
r = requests.delete(f"{BASE}/api/admin/admins/555666777", headers=auth(admin))
check("remove admin (200)", r.status_code == 200)

print("== 14. Renovação ==")
st, j = login("987654321", "aluno123")          # o token do aluno foi revogado no logout (seção 10)
aluno = j["token"]
r = requests.get(f"{BASE}/api/emprestimos/meus", headers=auth(aluno))
meus = r.json()
ativo_ok = next((e for e in meus if e["status"] == "ativo"), None)
atrasado = next((e for e in meus if e["status"] == "atrasado"), None)
check("aluno tem empréstimo ativo no seed", ativo_ok is not None)
if atrasado:
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(aluno), json={"emprestimo_id": atrasado["id"]})
    check("livro atrasado não renova (400)", r.status_code == 400 and "atraso" in r.json()["detail"])
if ativo_ok:
    prevista_antes = ativo_ok["data_prevista"]
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(aluno), json={"emprestimo_id": ativo_ok["id"]})
    ok_renovou = r.status_code == 200 and r.json().get("nova_prevista")
    check("renova o próprio empréstimo (200, nova data)", ok_renovou,
          "" if r.status_code == 200 else r.text[:120])
    if ok_renovou:
        check("nova data é depois da anterior", r.json()["nova_prevista"] > prevista_antes)
        check("contador de renovação = 1", r.json()["renovacoes"] == 1)
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(aluno), json={"emprestimo_id": ativo_ok["id"]})
    check("segunda renovação bloqueada (400)", r.status_code == 400 and "renova" in r.json()["detail"])
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(carla), json={"emprestimo_id": ativo_ok["id"]})
    check("renovar empréstimo alheio (403)", r.status_code == 403)
    # admin pode renovar mesmo no limite
    r = requests.put(f"{BASE}/api/admin/config", headers=auth(admin), json={"max_renovacoes": 2})
    check("config de renovações atualizada (200)", r.status_code == 200 and r.json()["max_renovacoes"] == 2)
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(admin), json={"emprestimo_id": ativo_ok["id"]})
    check("admin renova no balcão (200)", r.status_code == 200 and r.json()["renovacoes"] == 2)
    requests.put(f"{BASE}/api/admin/config", headers=auth(admin), json={"max_renovacoes": 1})
# solicitação (ainda não retirada) não renova
r = requests.get(f"{BASE}/api/livros?q=Grande Sertão", headers=auth(aluno))
gs = r.json()[0]
r = requests.post(f"{BASE}/api/emprestimos", headers=auth(aluno), json={"livro_id": gs["id"]})
pedido = r.json()["id"] if r.status_code == 201 else None
if pedido:
    r = requests.post(f"{BASE}/api/emprestimos/renovar", headers=auth(aluno), json={"emprestimo_id": pedido})
    check("solicitação não retirada não renova (400)", r.status_code == 400 and "retirado" in r.json()["detail"])
    requests.post(f"{BASE}/api/emprestimos/cancelar", headers=auth(aluno), json={"emprestimo_id": pedido})

print("== 15. Feedback do bibliotecário ==")
if ativo_ok:
    r = requests.put(f"{BASE}/api/emprestimos/feedback", headers=auth(admin),
                     json={"emprestimo_id": ativo_ok["id"], "texto": "Devolva até sexta, por favor."})
    check("admin escreve recado (200)", r.status_code == 200)
    r = requests.get(f"{BASE}/api/emprestimos/meus", headers=auth(aluno))
    meu = next((e for e in r.json() if e["id"] == ativo_ok["id"]), {})
    check("aluno vê o recado", meu.get("feedback") == "Devolva até sexta, por favor." and meu.get("feedback_em"))
    r = requests.put(f"{BASE}/api/emprestimos/feedback", headers=auth(aluno),
                     json={"emprestimo_id": ativo_ok["id"], "texto": "quero mudar"})
    check("aluno não escreve recado (403)", r.status_code == 403)
    r = requests.put(f"{BASE}/api/emprestimos/feedback", headers=auth(admin),
                     json={"emprestimo_id": ativo_ok["id"], "texto": "   "})
    check("recado vazio apaga (200)", r.status_code == 200)
    r = requests.get(f"{BASE}/api/emprestimos/meus", headers=auth(aluno))
    meu = next((e for e in r.json() if e["id"] == ativo_ok["id"]), {})
    check("recado sumiu da tela do aluno", not meu.get("feedback"))

print("== 16. Avaliação dos alunos ==")
r = requests.post(f"{BASE}/api/livros/{dom_id}/avaliacao", headers=auth(carla), json={"nota": 5})
check("quem não pegou o livro não avalia (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/livros/{dom_id}/avaliacao", headers=auth(aluno),
                  json={"nota": 5, "comentario": "Capitu traiu? Vale reler."})
check("aluno avalia livro que pegou (200)", r.status_code == 200 and r.json()["avaliacoes_alunos"] == 1)
r = requests.get(f"{BASE}/api/livros/{dom_id}", headers=auth(aluno))
d = r.json()
check("ficha mostra a nota dos alunos", r.status_code == 200 and d["nota_alunos"] == 5.0 and d["avaliacoes_alunos"] == 1)
check("ficha mostra minha avaliação e que posso avaliar", (d["minha_avaliacao"] or {}).get("nota") == 5 and d["pode_avaliar"] is True)
r = requests.post(f"{BASE}/api/livros/{dom_id}/avaliacao", headers=auth(aluno), json={"nota": 3, "comentario": "mudei de ideia"})
r = requests.get(f"{BASE}/api/livros/{dom_id}", headers=auth(aluno))
d = r.json()
check("reavaliar substitui (1 avaliação, nota 3)", d["avaliacoes_alunos"] == 1 and d["nota_alunos"] == 3.0)
r = requests.post(f"{BASE}/api/livros/{dom_id}/avaliacao", headers=auth(aluno), json={"nota": 6})
check("nota fora de 1-5 recusada (422)", r.status_code == 422)
r = requests.get(f"{BASE}/api/livros/{gs['id']}", headers=auth(aluno))
check("livro nunca pego não pede avaliação", r.json().get("pode_avaliar") is False)

print("== 17. Quantidade de empréstimo (limites visíveis) ==")
r = requests.get(f"{BASE}/api/limites", headers=auth(aluno))
check("aluno lê os próprios limites (200)", r.status_code == 200
      and r.json().get("limite_livros_por_aluno") == 3 and r.json().get("max_renovacoes") == 1)
r = requests.get(f"{BASE}/api/limites")
check("limites exigem login (401)", r.status_code == 401)
r = requests.get(f"{BASE}/api/emprestimos?somente_ativos=true", headers=auth(admin))
linhas = r.json()
check("painel mostra quantos livros o aluno tem", r.status_code == 200 and all("aluno_ativos" in x for x in linhas))

print("== 18. Capa enviada pelo administrador ==")
import base64
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
r = requests.post(f"{BASE}/api/livros/{livro_id}/capa", headers=auth(admin),
                  files={"file": ("capa.png", PNG_1X1, "image/png")})
d = r.json() if r.status_code == 200 else {}
check("admin troca a capa (200 + capa_url nova)", r.status_code == 200 and d.get("capa_url", "").startswith("capas/"))
check("capa salva em disco", os.path.exists(os.path.join(os.path.dirname(__file__), "..", "web", d.get("capa_url", "capas/nao-existe"))))
r = requests.post(f"{BASE}/api/livros/{livro_id}/capa", headers=auth(aluno),
                  files={"file": ("capa.png", PNG_1X1, "image/png")})
check("aluno não troca capa (403)", r.status_code == 403)
r = requests.post(f"{BASE}/api/livros/{livro_id}/capa", headers=auth(admin),
                  files={"file": ("capa.txt", b"nao sou imagem", "text/plain")})
check("tipo inválido recusado (400)", r.status_code == 400)
r = requests.post(f"{BASE}/api/livros/999999/capa", headers=auth(admin),
                  files={"file": ("capa.png", PNG_1X1, "image/png")})
check("livro inexistente dá 404", r.status_code == 404)

print("== 19. Layout de celular ==")
check("viewport mobile definido", 'name="viewport"' in html and "width=device-width" in html)
check("camada mobile no CSS", "@media (max-width:700px)" in css and "grid-template-columns:repeat(2" in css)
check("ação da ficha fica fixa no rodapé no celular", "position:sticky;bottom:0" in css.replace(" ", ""))
check("tabela de livros do admin tem id para o layout enxuto", 'id="tabelaLivros"' in app_js)

print("== 20. Sessão em cookie (vale entre abas) ==")
s = requests.Session()
r = s.post(f"{BASE}/api/auth/login", json={"ra": "987654321", "senha": "aluno123"})
setc = (r.headers.get("set-cookie") or "").lower()
check("login grava cookie de sessão", r.status_code == 200 and bool(s.cookies.get("biblio_sessao")))
check("cookie é HttpOnly + SameSite=Lax", "httponly" in setc and "samesite=lax" in setc)
check("cookie é de sessão (sem Expires/Max-Age)", "expires" not in setc and "max-age" not in setc)
r = s.get(f"{BASE}/api/auth/me")  # sem header Authorization: só o cookie
check("cookie sozinho autentica (aba nova)", r.status_code == 200 and r.json()["usuario"]["ra"].startswith("987654321"))
r = s.post(f"{BASE}/api/auth/logout")
check("logout apaga o cookie", not s.cookies.get("biblio_sessao"))
r = s.get(f"{BASE}/api/auth/me")
check("depois do logout o cookie não vale (401)", r.status_code == 401)

print("== 21. PWA (manifest + service worker) ==")
r = requests.get(f"{BASE}/manifest.webmanifest")
man = r.json() if r.status_code == 200 else {}
check("manifest responde com tipo de manifest",
      r.status_code == 200 and "manifest+json" in (r.headers.get("content-type") or ""))
check("manifest tem nome, start_url e display standalone",
      man.get("name") and man.get("start_url") == "/login" and man.get("display") == "standalone")
tamanhos = {i.get("sizes") for i in man.get("icons", [])}
check("manifest tem ícones 192 e 512 + maskable",
      {"192x192", "512x512"} <= tamanhos and any(i.get("purpose") == "maskable" for i in man.get("icons", [])))
r = requests.get(f"{BASE}/service-worker")
sw = r.text if r.status_code == 200 else ""
check("service worker servido no escopo raiz", r.status_code == 200 and r.headers.get("service-worker-allowed") == "/")
check("service worker não fica em cache", (r.headers.get("cache-control") or "") == "no-cache")
check("service worker nunca cacheia /api", 'startsWith("/api/")' in sw)
check("service worker tem tela de sem conexão", '"/offline.html"' in sw)
check("index.html aponta o manifest e registra o sw",
      'rel="manifest"' in html and "/pwa.js" in html)
r = requests.get(f"{BASE}/offline.html")
check("offline.html existe", r.status_code == 200 and "Sem conexão" in r.text)
csp = requests.get(f"{BASE}/").headers.get("Content-Security-Policy", "")
check("CSP libera worker e manifest da própria origem", "worker-src 'self'" in csp and "manifest-src 'self'" in csp)

print("== 22. App Android (APK + assetlinks) ==")
r = requests.get(f"{BASE}/.well-known/assetlinks.json")
al = r.json() if r.status_code == 200 else []
alvo = al[0]["target"] if al else {}
check("assetlinks servido como JSON",
      r.status_code == 200 and (r.headers.get("content-type") or "").startswith("application/json"))
check("assetlinks aponta o pacote do app",
      alvo.get("package_name") == "uk.jaconias.jacoteca.twa" and bool(alvo.get("sha256_cert_fingerprints")))
check("assetlinks usa a relação de TWA",
      al and al[0].get("relation") == ["delegate_permission/common.handle_all_urls"])
r = requests.get(f"{BASE}/download/jacoteca.apk", stream=True)
check("APK disponível para download (200 + tipo certo)",
      r.status_code == 200 and "android.package-archive" in (r.headers.get("content-type") or ""))
check("APK vem como anexo com nome", "attachment" in (r.headers.get("content-disposition") or ""))
check("APK tem conteúdo (> 500 KB)", int(r.headers.get("content-length") or 0) > 500_000)
r.close()
check("app.js linka o download do APK na tela logada", "/download/jacoteca.apk" in app_js)
check("tela de login mostra o convite do APK", "login-app" in app_js and "/download/jacoteca.apk" in app_js)

print("== 13. Limpeza ==")
r = requests.delete(f"{BASE}/api/livros/{livro_id}", headers=auth(admin))
check("remove livro de teste (200)", r.status_code == 200)

print(f"\n{ok} passaram, {len(falhas)} falharam")
if falhas:
    print("Falhas:", falhas)
    raise SystemExit(1)
