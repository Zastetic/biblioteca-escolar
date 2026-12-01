# AGENTS.md — Jacoteca (biblioteca escolar)

Briefing para agente (Codex) trabalhando neste repositório. PT-BR. Sempre em português no código e nos commits.

## O que é

Site de biblioteca escolar com catálogo de livros, empréstimos, área do aluno e painel administrativo.
Login único por **RA + senha validados na SED SP** (API `LoginCompletoToken`) — não existe cadastro; a turma/série
vem da API `DeclaracaoMatricula`. Marca provisória aplicada na interface: **Jacoteca** (biblioteca + Jacônias, nome da escola).

## Onde fica

- App: `mvp/` neste repositório (`~/biblioteca_escolar` = symlink para `/mnt/d/projetos_wsl/biblioteca_escolar`, disco D do Windows — `chmod` é no-op, tudo aparece 777).
- `mvp/server/` — FastAPI: `main.py` (rotas, 967 linhas), `auth.py` (sessão/lockout), `db.py` (schema + seed), `sed_client.py` (SED), `book_catalog.py` (ISBN/Open Library).
- `mvp/web/` — front sem framework: `index.html` (43), `app.js` (1640), `api.js`, `tema.js`, `estilo.css` (934), `capas/` (36 JPEGs locais).
- `mvp/tests/` — suíte de fumaça HTTP (`test_api.py`), `test_book_catalog.py`, `test_persistent_auth.py`.
- `mvp/tools/` — `testar_login_sed.py`, `monitor_sed.py`, `migrar_ra_canonico.py`, `capas_acervo.py`, `notas_acervo.py`, `demo_apresentacao.py`.
- `DOCUMENTACAO.md` (~36 KB) — doc de projeto, decisões e histórico por data. `README.md` — porta de entrada (com capturas).
- `prototipos/` — mockups antigos aprovados.

## Rodar

```bash
cd mvp && ./run.sh              # http://127.0.0.1:8123  (cria venv, instala deps, carrega .env)
```

`run.sh` é a fonte única de config: ele carrega `mvp/.env` — não passe `SED_ENABLED`/`SED_SUBSCRIPTION_KEY` por fora.

Produção (WSL, systemd user, sobem no boot por `Linger=yes`):

```bash
export XDG_RUNTIME_DIR=/run/user/1000
systemctl --user status|restart biblioteca-server.service   # FastAPI :8123
systemctl --user status biblioteca-tunnel.service           # tunnel Cloudflare 'library'
journalctl --user -u biblioteca-server --no-pager | tail
```

Público: **https://library.autoava.us** (Cloudflare → `HTTP 127.0.0.1:8123`; HTTPS na origem dá 502).

## Config (`.env`, gitignored — nunca imprimir valores)

Chaves: `SED_SUBSCRIPTION_KEY`, `SED_ENABLED`, `PORTA`, `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`.
Estado atual: `SED_ENABLED=true`, `PORTA=8123`, Turnstile ativo. Referência em `.env.example`.

**Regra que não pode ser violada:** `SED_ENABLED=false` é modo mock — `123456789/admin123` vira ADMIN de verdade.
Em hostname público isso é bloqueante de deploy. Ao publicar: `SED_ENABLED=true` + restart da unit.

Mock (só dev offline / instância paralela):
`123456789 / admin123` = admin · `987654321` e `555666777 / aluno123` = alunos.

## Modelo de dados (SQLite `mvp/biblioteca.db`)

- `alunos(ra PK, nome, email, cpf, turma, ...)` — espelho criado/atualizado no 1º login na SED.
- `admins(ra PK, ...)` — FK CASCADE para alunos/sessões.
- `livros(id, titulo, autor, genero, ano, editora, isbn, cor, capa_url, total, disponiveis, nota_media, nota_qtd, nota_fonte, ...)`.
- `emprestimos(id, livro_id, aluno_ra, status, datas...)` — `aluno_ra` FK RESTRICT contra alunos.
- `sessoes(ra, token, criado_em)`, `configuracoes(chave, valor)`.
- Status de empréstimo: `solicitado` → `pronto` → `ativo` → `devolvido` (e `cancelada`).
- Chave canônica do RA (`sed_client.chave_aluno`): sem pontos/traços/zeros à esquerda, minúscula, com `sp`
  (`1099851476sp`). É o que vai para `alunos.ra`, `sessoes.ra`, `admins.ra`.

Estado atual (28/10/2026): 37 livros, 36 com capa local, 34 com nota externa, 20 empréstimos
(4 ativo, 3 solicitado, 10 devolvido, 3 cancelada), 9 alunos, 2 admins.

## API (todas em `mvp/server/main.py`)

Auth: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/publico` (sitekey do Turnstile só quando o captcha está ligado).
Catálogo: `GET /api/livros`, `GET /api/catalogo` (prateleiras + grade), `GET /api/livros/{id}`,
`GET /api/livros/buscar-isbn`, `POST /api/livros/ler-capa`; CRUD admin `POST|PUT|DELETE /api/livros`.
Empréstimos: `POST /api/emprestimos`, `/preparar`, `/retirar`, `/cancelar`, `/devolver`; `GET /api/emprestimos/meus`, `GET /api/emprestimos`.
Admin: `GET /api/admin/dashboard`, `/relatorio` (CSV), `GET|PUT /api/admin/config`, `GET /api/admin/alunos/{ra}`, `GET|POST|DELETE /api/admin/admins`.
`GET /` serve `web/index.html` com `Cache-Control: no-cache`.

## Segurança já implementada

- Senha nunca é gravada; sessão em `sessionStorage` (por aba), revalidada por `GET /api/auth/me` no boot.
- Lockout por RA + IP real: `auth._chave_login` usa `CF-Connecting-IP` (no túnel `request.client.host` é sempre 127.0.0.1).
  Defaults `LOGIN_MAX_TENTATIVAS=8` / `LOGIN_JANELA_SEG=600`.
- Turnstile validado ANTES do rate limit. `GET /api/publico` só devolve sitekey se secret E sitekey existem.
  Sem token, login responde `400 Verificação anti-robô obrigatória`. CSP precisa liberar `challenges.cloudflare.com`
  em `script-src`, `connect-src` e `frame-src`.
- CSP própria pode bloquear scripts injetados pela Cloudflare (`script-src 'self'`).

## Testes — sempre em instância descartável

A suíte ALTERA o banco (cria/devolve empréstimos, muda config, testa lockout). Nunca rode contra a instância viva,
e comece de banco VAZIO (o seed do `db.py` é pré-requisito):

```bash
rm -f /tmp/biblio_test.db
BIBLIO_DB=/tmp/biblio_test.db PORTA=8124 ./venv/bin/python server/main.py &
TEST_BASE=http://127.0.0.1:8124 BIBLIO_DB=/tmp/biblio_test.db ./venv/bin/python tests/test_api.py
ss -ltnp | grep :8124     # matar pelo PID do uvicorn
```

Suba SEM `TURNSTILE_*` no ambiente: com a secret ligada, todo login da suíte devolve 400 e a parede de falhas não
tem relação com a mudança. Chame `server/main.py` direto (não `run.sh`, que carrega o `.env` de produção).

Instância demo (mock, cópia do banco, para o dono testar login): `BIBLIO_DB=/tmp/biblio_demo.db SED_ENABLED=false PORTA=8124 ./venv/bin/python server/main.py`.

## Pitfalls que já custaram caro

- **Toda query que alimenta `_emprestimo_dict` precisa trazer TODAS as colunas do livro** (`l.titulo`, `l.autor`, `l.cor`, `l.capa_url`, `a.nome AS aluno_nome`) e o dict expor cada uma. Faltar `capa_url` desenha capa sintética sem erro visível. Ao acrescentar coluna, ajuste as 8 queries + o dict na mesma passada, e renderize capa sempre via `coverHtml()`.
- `sed_client.mensagem_de_recusa()`: 401 = credencial errada; **403 = SED recusou a conta** (ex.: "Usuário não pertence a rede estadual", janela da SED — já voltou sozinho); 429 = local/indisponível. Não traduza tudo para "senha errada".
- DeclaracaoMatricula: exige cookie `sf_sid` do `LoginCompletoToken` (use `requests.Session`); `codigoAluno` = `CD_USUARIO` **sem o último dígito**; resposta com BOM UTF-8 (use o parser `_json_bom`).
- `?v=` novo no `index.html` não basta se o HTML ficar em cache — o middleware precisa manter `no-cache` em `/`; confirme no DOM (`script[src*=app.js]`). Cloudflare pode servir JS/CSS antigos por até 4 h.
- Nunca use `var(--ink)` como cor de borda: no tema escuro vira wireframe. Use `--line` / `--line-soft`.
- `Buscar por ISBN` está quebrado pelo CSP: falta `https://www.googleapis.com` no `connect-src`.
- Backup sqlite: `conn.backup()` trava se a conexão de origem já tem transação de escrita aberta.
- Fatorar RA: `tools/migrar_ra_canonico.py` move `emprestimos`/`sessoes`/`admins` para a linha canônica antes de apagar (apagar direto leva dados junto).

## Nunca versionar

`biblioteca.db`, `backups/`, `.env`, `tools/*.log` — contêm nome, CPF, e-mail e RA de alunos reais.
O repo `Zastetic/biblioteca-escolar` é **público** e carrega só código, protótipos e `web/capas/`.

## Estado do repositório

Branch `main`, HEAD `d128f76` (28/10/2026) — "Scrollbars no estilo da página e prateleiras sem barra visível".
Working tree limpo no momento em que este arquivo foi escrito. Deploy no ar (`https://library.autoava.us` → 200).

## Pendências / decisões abertas (não inventar por conta própria)

- Multa por atraso; reserva de livro indisponível; avaliação dos próprios alunos (estrelas + comentário, média local).
- Marca: "Jacoteca" amarra o produto a uma escola — decidir se o produto terá nome neutro antes de renomear README/repo.
- Identidade visual "Campus Pop" (azul cobalto, coral, verde-limão, creme; Space Grotesk + DM Sans) — não restaurar o "Catálogo Clássico" sem pedido.
