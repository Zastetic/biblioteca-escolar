# Jacoteca — briefing para o Codex

Dados do projeto para outra sessão/agente trabalhar em cima. PT-BR no código e nos commits.

## O que é

Site de biblioteca escolar: catálogo com capas, empréstimos, área do aluno e painel admin separado.
Login único por **RA + senha validados na SED SP** (`LoginCompletoToken`) — sem cadastro; turma/série vem da
API `DeclaracaoMatricula`. Marca provisória na interface: **Jacoteca** (biblioteca + Jacônias, o nome da escola).

## Onde fica

- `~/biblioteca_escolar` → symlink para `/mnt/d/projetos_wsl/biblioteca_escolar` (disco D do Windows; `chmod` é no-op, tudo 777).
- `mvp/` é o app: `server/` (FastAPI), `web/` (front sem framework), `tests/`, `tools/`, `run.sh`, `.env` (gitignored), `biblioteca.db`.
- `DOCUMENTACAO.md` (~36 KB) = doc de projeto, decisões e histórico datado. `README.md` = porta de entrada com capturas. `prototipos/` = mockups antigos.

Arquivos-chave:
`server/main.py` (967 linhas, rotas + dashboard), `server/auth.py` (146, sessão/lockout), `server/db.py` (297, schema + seed),
`server/sed_client.py` (260, SED), `server/book_catalog.py` (365, ISBN/Open Library),
`web/app.js` (1640), `web/estilo.css` (934), `web/index.html` (43), `tests/test_api.py` (233).

## Rodar

```bash
cd mvp && ./run.sh     # http://127.0.0.1:8123 — cria venv, instala deps e carrega o .env
```

`run.sh` é a fonte única de config (carrega `mvp/.env`); não exporte `SED_ENABLED`/`SED_SUBSCRIPTION_KEY` por fora.

Produção no WSL via systemd user (sobem no boot, `Linger=yes`):

```bash
export XDG_RUNTIME_DIR=/run/user/1000
systemctl --user status|restart biblioteca-server.service   # FastAPI :8123
systemctl --user status biblioteca-tunnel.service           # tunnel Cloudflare 'library'
journalctl --user -u biblioteca-server --no-pager | tail
```

Público: **https://library.autoava.us** — Cloudflare → `HTTP 127.0.0.1:8123` (HTTPS na origem dá 502).

## Config

`.env` (gitignored, 781 bytes) tem: `SED_SUBSCRIPTION_KEY`, `SED_ENABLED`, `PORTA`, `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY`.
Estado atual: `SED_ENABLED=true`, `PORTA=8123`, Turnstile ativo. Referência sem valores: `.env.example`. Nunca imprimir valores.

**Regra que não pode ser violada:** `SED_ENABLED=false` = mock, e `123456789/admin123` entra como ADMIN de verdade.
Em hostname público isso é bloqueante de deploy. Antes de publicar: `SED_ENABLED=true` + restart da unit.

Mock (só dev offline ou instância paralela): `123456789 / admin123` = admin; `987654321` e `555666777 / aluno123` = alunos.

## Dados (SQLite `mvp/biblioteca.db`, 69 KB)

- `alunos(ra PK, nome, email, cpf, turma, ...)` — espelho criado/atualizado no 1º login na SED (não existe busca por CPF/e-mail: o admin só acha quem já logou).
- `admins(ra PK)`, `sessoes(ra, token)`, `configuracoes(chave, valor)`.
- `livros(id, titulo, autor, genero, ano, editora, isbn, cor, capa_url, total, disponiveis, nota_media, nota_qtd, nota_fonte)`.
- `emprestimos(id, livro_id, aluno_ra, status, datas)` — FK `aluno_ra` RESTRICT contra `alunos`.
- Fluxo: `solicitado → pronto → ativo → devolvido` (+ `cancelada`).
- Chave canônica de RA (`sed_client.chave_aluno`): sem pontos/traços/zeros à esquerda, minúscula, com `sp` → `1099851476sp`. É o que vai para `alunos.ra`, `sessoes.ra`, `admins.ra`.

Estado em 28/10/2026: **37 livros** (36 com capa local em `web/capas/`, 34 com nota externa), **20 empréstimos**
(4 ativo, 3 solicitado, 10 devolvido, 3 cancelada), 9 alunos, 2 admins.

## API (`server/main.py`)

- Auth: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `GET /api/publico` (sitekey do Turnstile).
- Catálogo: `GET /api/livros`, `GET /api/catalogo` (prateleiras + grade paginada de 24), `GET /api/livros/{id}`, `GET /api/livros/buscar-isbn`, `POST /api/livros/ler-capa` (OCR de capa), `POST|PUT|DELETE /api/livros` (admin).
- Empréstimos: `POST /api/emprestimos`, `/preparar`, `/retirar`, `/cancelar`, `/devolver`; `GET /api/emprestimos/meus`, `GET /api/emprestimos`.
- Admin: `GET /api/admin/dashboard`, `GET /api/admin/relatorio` (CSV), `GET|PUT /api/admin/config`, `GET /api/admin/alunos/{ra}`, `GET|POST|DELETE /api/admin/admins`.

## Segurança já implementada

- Senha nunca é gravada; sessão em `sessionStorage` (por aba), revalidada com `GET /api/auth/me` no boot.
- Lockout por RA + IP real: `auth._chave_login` prefere `CF-Connecting-IP` (no túnel `request.client.host` é sempre 127.0.0.1). Defaults 8 falhas / 10 min.
- Turnstile validado ANTES do rate limit. `/api/publico` só devolve sitekey quando secret E sitekey existem; sem token o login dá `400 Verificação anti-robô obrigatória`. CSP libera `challenges.cloudflare.com` em `script-src`, `connect-src` e `frame-src`.
- Front: botão de entrar nasce desabilitado ("Aguardando verificação…"), habilita só no callback com RA+senha preenchidos, e volta a travar em `expired-callback`. Uma função (`atualizarBotao()`) decide o estado.

## Testes — sempre em instância descartável

A suíte altera o banco (cria/devolve empréstimos, muda config, testa lockout). Nunca contra a instância viva, e comece de banco **vazio** (o seed do `db.py` é pré-requisito):

```bash
rm -f /tmp/biblio_test.db
BIBLIO_DB=/tmp/biblio_test.db PORTA=8124 ./venv/bin/python server/main.py &
TEST_BASE=http://127.0.0.1:8124 BIBLIO_DB=/tmp/biblio_test.db ./venv/bin/python tests/test_api.py
ss -ltnp | grep :8124   # matar pelo PID do uvicorn
```

Suba **sem `TURNSTILE_*`** no ambiente: com a secret ligada, todo login da suíte volta 400 e a parede de falhas não tem
relação com a mudança. Chame `server/main.py` direto, não `run.sh` (que carrega o `.env` de produção).

Instância demo em mock com cópia do banco: `BIBLIO_DB=/tmp/biblio_demo.db SED_ENABLED=false PORTA=8124 ./venv/bin/python server/main.py` (alcançável do Windows por `http://localhost:8124/`).

## Pitfalls que já custaram caro

- **Toda query que alimenta `_emprestimo_dict` precisa trazer TODAS as colunas do livro** (`l.titulo`, `l.autor`, `l.cor`, `l.capa_url`, `a.nome AS aluno_nome`) e o dict expor cada uma. Faltando `capa_url`, a capa sintética aparece sem erro visível. Ao acrescentar coluna, ajuste as 8 queries + o dict na mesma passada; renderize capa sempre via `coverHtml()`.
- `sed_client.mensagem_de_recusa()`: 401 = credencial; **403 = SED recusou a conta** (ex.: "Usuário não pertence a rede estadual" — é janela da SED, já voltou sozinho); 429/outros = indisponível. Não traduza tudo para "senha errada".
- DeclaracaoMatricula: exige cookie `sf_sid` devolvido pelo `LoginCompletoToken` (use `requests.Session`); `codigoAluno` = `CD_USUARIO` **sem o último dígito**; resposta tem BOM UTF-8 (parser `_json_bom`).
- `?v=` novo não basta se o HTML ficar em cache: mantenha `Cache-Control: no-cache` em `/` e confirme no DOM (`script[src*=app.js]`). A Cloudflare pode servir JS/CSS antigos por até 4 h.
- Nunca use `var(--ink)` como cor de borda — no escuro vira wireframe. Use `--line`/`--line-soft`.
- Busca por ISBN é **server-side** (`GET /api/livros/buscar-isbn` → `book_catalog.search_catalogs`) e o CSP já inclui `https://www.googleapis.com`. Não volte a chamar Google Books direto do navegador.
- Backup sqlite: `conn.backup()` trava se a conexão de origem já tem transação de escrita aberta — faça o backup antes, com conexão limpa.
- `tools/migrar_ra_canonico.py` MOVE `emprestimos`/`sessoes`/`admins` para a linha canônica antes de apagar; apagar direto leva os registros junto. Simula por padrão, grava com `--aplicar`.

## Nunca versionar

`biblioteca.db`, `backups/`, `.env`, `tools/*.log` — têm nome, CPF, e-mail e RA de alunos reais.
O repo `Zastetic/biblioteca-escolar` é **público** e carrega só código, protótipos e `web/capas/`.

## Estado do repositório

`main`, HEAD `d128f76` (28/10/2026) "Scrollbars no estilo da página e prateleiras sem barra visível", working tree limpo.
Deploy no ar: `https://library.autoava.us/` → HTTP 200, `/api/publico` devolvendo a sitekey.
Identidade visual atual: "Campus Pop" (azul cobalto, coral, verde-limão, creme; Space Grotesk + DM Sans) — não restaurar o "Catálogo Clássico" sem pedido.

## Pendências / decisões abertas (não decidir sozinho)

- Multa por atraso; reserva de livro indisponível; avaliação dos próprios alunos (estrelas + comentário, média local).
- Marca: "Jacoteca" amarra o produto a uma escola — definir se o produto terá nome neutro antes de renomear README/repo.
