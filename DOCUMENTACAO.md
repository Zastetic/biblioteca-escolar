# Biblioteca Escolar — Documentação de Projeto

> Status: **em documentação** (antes de qualquer código)
> Data: 11/08/2026

---

## 1. Visão geral

Site web para a biblioteca de uma escola. A biblioteca empresta livros (vários títulos e gêneros) para os alunos.

- **Login sem cadastro**: RA + senha, validado pela API da Secretaria Digital (SED). Não existe tela de cadastro — quem tem RA da escola entra.
- **Catálogo** de livros com capas, busca e filtros.
- **Duas áreas separadas**: área do usuário (aluno) e área administrativa (bibliotecário/admin).
- **Empréstimos**: registrar aluguel, devolução, controle de atraso e disponibilidade de exemplares.

---

## 2. Autenticação (SED)

> Sistema: **SED SP** (sed.educacao.sp.gov.br). Código de referência já existente em `~/automateava/Server/`:
> - `get_course.py` → `_authenticate_async` (API JSON, validação em ~2s)
> - `get_user_data.py` → `make_login` + `get_user_info` (fluxo antigo com Playwright)

### Fluxo proposto
1. Usuário informa **RA + senha** na tela de login.
2. Backend envia as credenciais para a verificação via script/API da SED.
3. SED responde: válido/inválido + dados do aluno (nome, turma, etc.).
4. Se válido: backend cria sessão própria da aplicação (token) e o aluno entra.
5. Se inválido: mensagem de erro, sem cadastro possível.

### Verificação de credenciais (API JSON — validada com RA real em 11/08/2026)
```
POST https://sedintegracoes.educacao.sp.gov.br/saladofuturobffapi/credenciais/api/LoginCompletoToken
Content-Type: application/json
Ocp-Apim-Subscription-Key: <SED_SUBSCRIPTION_KEY>   ← vem do ambiente (mvp/.env); nunca no frontend nem no repositório

Body: { "user": "<RA>sp", "senha": "<senha>" }
```
- RA precisa do sufixo `sp` (função `normalize_ra`)
- **HTTP 200** → `token` (JWT de sessão, expira em 24h) + `tokenResumo` (claims: LOGIN, NAME, CPF, NICKNAME) + `DadosUsuario`:
  - `NAME` (nome completo, em maiúsculas), `NR_CPF`, `EMAIL`, `PERFIS` (CD_PERFIL 6 = Aluno), `A[0].DT_NASC` (nascimento), `A[0].NR_TELEFONE`
  - **Turma NÃO vem nesse endpoint** → espelho guarda nome/CPF/email/nascimento; turma fica vazia (preencher futuramente via página ConsultaAluno ou outra API)
- **HTTP 401** → `{"statusCode":401,"statusRetorno":"Usuário ou senha incorretos!"}` (não distingue RA de senha — bom pra segurança)
- **HTTP 403** → `{"statusCode":403,"statusRetorno":"Usuário não pertence a rede estadual!"}` = **a SED aceitou a
  credencial e recusou a conta**. Verificado em 08/10/2026: aconteceu com TODAS as contas testadas ao mesmo
  tempo (9 RAs) e voltou a 200 sem qualquer mudança de código — é janela do lado da SED, não senha errada e
  não bug do site. `sed_client.mensagem_de_recusa()` mostra esse motivo ao usuário em vez de "RA ou senha
  incorretos"; o log da aplicação registra `SED recusou o login: HTTP <code> statusRetorno=... <ra>` (nunca a
  senha). Também foi medido que não adianta reforçar cliente/cabeçalhos: `requests` puro e
  `curl_cffi impersonate="chrome120"` recebem o mesmo 403, e Origin/Referer do app oficial não desbloqueiam.
- Sucesso cria/atualiza o **espelho do aluno** no banco local (nome normalizado: "MARIA DA SILVA SOUZA" → "Maria da Silva Souza")
- Usa `requests` com User-Agent de Chrome + timeout de 8s (mensagem amigável se a SED cair)

### Puxamento de dados do aluno (método atual: scraping)
- Login via POST `https://sed.educacao.sp.gov.br/Logon/Logon/` (form: `usuario`, `senha`, `tipo='A'`, `__RequestVerificationToken`)
- Resposta com "invalid" no texto → credenciais erradas
- Com os cookies da sessão, abre `https://sed.educacao.sp.gov.br/MinhasTurmas/ConsultaAluno` via Playwright headless e extrai por XPath: **CPF, nome, sexo, data de nascimento**
- Turma: a página ConsultaAluno deve ter o campo — confirmar na implementação

> **Pendência**: verificar se existe endpoint de API JSON que retorne nome/turma direto (evita Playwright). Se não existir, mantemos o scraping só no login (custo único por sessão).

### Regras
- Validação SED **isolada em um único módulo** (`sed_client.py`) — se a SED mudar, só esse arquivo muda.
- Senha nunca é logada nem guardada em banco. Sessão da app usa token próprio após validação.
- Subscription key e token anti-CSRF ficam **no backend** (nunca no frontend).

### Riscos da SED
- **Migração para gov.br**: a SED SP anunciou que o acesso passará a ser exclusivamente via gov.br (artigo SED-08356 do portal de atendimento) — o endpoint `LoginCompletoToken` pode ser descontinuado. Monitorar; quando migrar, o login vai precisar do fluxo gov.br (ou o site fica só para quem já tem espelho)
- `__RequestVerificationToken` hardcoded (fluxo antigo) pode expirar — por isso usamos o `LoginCompletoToken`, que não usa token anti-CSRF
- Chave de assinatura (`Ocp-Apim-Subscription-Key`) pode ser rotacionada pela SED
- SED fora do ar: timeout curto + mensagem clara ("serviço indisponível, tente de novo")
- Scraping Playwright é frágil (mudança de HTML quebra) — manter isolado

### Como alguém vira admin?
**Em aberto.** Opções:
- a) Tabela `admins` (só o RA) — admin define quem é admin no painel;
- b) Login admin separado.
> Recomendação: (a) — simples e controlável. Aluno que tentar área admin leva "acesso negado".

#### Implementado (a), com uma condição que confunde: o aluno precisa ter logado antes

`POST /api/admin/admins` e `GET /api/admin/alunos/{ra}` **não aceitam RA arbitrário**: procuram o aluno na
tabela `alunos` (o espelho do 1º login). Sem linha, a resposta é *"Aluno não encontrado. Ele precisa ter
feito login ao menos uma vez."* — é requisito do desenho, não bug.

**Chave canônica (08/10/2026).** O espelho era gravado com o RA **cru digitado**, então a mesma pessoa
virava duas linhas (`123456789sp` e `000123456789sp`) e o painel, que casa string exata, errava a busca.
Agora tudo passa por `sed_client.chave_aluno()` — sem pontos/traços/espaços, minúscula, sem zeros à
esquerda, com `sp` — e os endpoints de admin aceitam qualquer grafia (`123456789`, `123456789sp`,
`000123456789sp` caem na mesma pessoa). Bases antigas se corrigem com
`mvp/tools/migrar_ra_canonico.py --aplicar` (faz backup antes e MOVE empréstimos/sessões/admins para a
linha canônica antes de apagar as duplicatas).

---

## 3. Papéis e permissões

| Ação | Aluno | Admin |
|---|---|---|
| Ver catálogo e capas | ✅ | ✅ |
| Buscar/filtrar livros | ✅ | ✅ |
| Alugar livro | ✅ | — |
| Ver meus empréstimos | ✅ | — |
| Devolver livro | ❌ (só admin) | ✅ |
| Cadastrar/editar/remover livros | ❌ | ✅ |
| Ver todos os empréstimos (quem pegou o quê) | ❌ | ✅ |
| Registrar devolução de qualquer aluno | ❌ | ✅ |
| Ver dashboard (atrasados, mais alugados) | ❌ | ✅ |

---

## 4. Modelagem de dados (rascunho)

> **O banco é de LIVROS**: catálogo, exemplares, empréstimos e configurações.
> **Usuário não é cadastrado no banco** — autenticação é 100% SED, sem credenciais guardadas.
> Único resquício de aluno é um espelho mínimo (RA + nome + turma) gravado na 1ª vez que loga, só pra exibir histórico de empréstimos sem depender da SED a cada tela.

```
livros
  id, titulo, autor, genero, isbn, capa_url,
  sinopse, ano_publicacao, total_exemplares, disponiveis

alunos (espelho MÍNIMO da SED — sem senha, sem cadastro)
  ra (PK), nome, turma
  → criado automaticamente no primeiro login válido

emprestimos
  id, livro_id (FK), aluno_ra (FK),
  data_emprestimo, data_prevista_devolucao,
  data_devolucao_real (NULL até devolver),
  status: ativo | devolvido | atrasado

reservas (opcional — ver decisões em aberto)
  id, livro_id, aluno_ra, data_reserva

configuracoes (chave-valor, editável pelo admin)
  prazo_emprestimo_dias = 14   (configurável)
  limite_livros_por_aluno = 3  (configurável)
```

**Regra de ouro**: `disponiveis` só muda dentro de transação ao alugar/devolver — evita dois alunos alugarem o último exemplar ao mesmo tempo.

---

## 5. Telas

### Área do usuário (`/`)
- **Login** — RA + senha (única porta de entrada)
- **Catálogo** — grid de capas; busca por título/autor; filtro por gênero
- **Detalhe do livro** — capa grande, sinopse, disponibilidade ("X disponíveis"), botão alugar
- **Meus empréstimos** — livros que pegou, status (ativo/atrasado), data prevista de devolução

### Área administrativa (`/admin`) — **separada da do usuário**
- **Dashboard** — livros emprestados agora, atrasados, ranking dos mais alugados
- **Livros** — CRUD completo: cadastrar com capa (upload ou URL), editar, remover, ajustar exemplares
- **Empréstimos** — listar ativos/atrasados, registrar devolução, histórico
- **Alunos** — consultar por RA (dados puxados da SED no login)
- **Admins** — gerenciar quem tem acesso admin (se opção "a" da seção 2)

---

## 6. Arquitetura

```
[Aluno/Admin] → [React + Vite] → [API Python] → [SQLite (MVP)]
                                    │
                                    └→ [API SED] (só no login)
```

- **Frontend**: React + Vite (padrão dos projetos atuais, ex: automateava)
- **Backend**: Python (FastAPI ou Flask) — rotas separadas `/api/user/*` e `/api/admin/*`
- **Banco**: SQLite para MVP (arquivo único, zero setup); migra pra Postgres se crescer
- **Capas**: Google Books API por ISBN (grátis, sem chave em uso básico) — cadastrou ISBN, capa vem sozinha; fallback: capa genérica
- **Deploy**: Cloudflare Tunnel → porta local (padrão automateava)

---

## 7. Fluxos principais

1. **Login**: RA+senha → valida na SED → cria sessão → redireciona (admin vai pra `/admin`, aluno pra `/`)
2. **Alugar**: aluno abre livro → tem `disponiveis > 0`? → registra empréstimo + decrementa (atômico) → "alugado com sucesso"
3. **Devolver** (só admin): busca o empréstimo ativo por **nome do aluno + livro** → registra devolução → incrementa `disponiveis` → status vira `devolvido`
4. **Atraso**: todo login/abertura do painel compara `data_prevista_devolucao < hoje` em empréstimos ativos → marca `atrasado`

---

## 8. Decisões

| # | Questão | Decisão |
|---|---|---|
| 1 | Prazo padrão de empréstimo | **Configurável** no painel admin (default 14 dias) |
| 2 | Limite de livros por aluno | **Configurável** no painel admin (default 3) |
| 3 | Multa por atraso | Em aberto (ou só bloqueio de novos empréstimos) |
| 4 | Quem registra devolução | **Só admin**. Identificação do empréstimo por **nome do aluno + livro** |
| 5 | Reserva de livro indisponível | Em aberto (estrutura já prevista) |
| 6 | Nome do site/biblioteca | Em aberto (pra logo e título) |

---

## 9. Riscos / pontos de atenção

- **SED fora do ar**: login precisa de timeout curto + mensagem clara ("serviço indisponível, tente de novo"). Não cachear senha.
- **Mudanças na SED**: mitigado pelo módulo isolado (`sed_client.py`).
- **Capa inexistente no Google Books**: fallback visual obrigatório.
- **Corrida no último exemplar**: transação no ato do empréstimo.
- **RA de ex-aluno**: se a SED invalidar, o acesso morre junto — comportamento correto, documentar.

---

## 10. Checklist antes de codar

- [x] Script de credenciais SED localizado (autoava: `get_course.py` + `get_user_data.py`) e documentado na seção 2
- [x] Direção visual escolhida (seção 11)
- [ ] Confirmar se existe API JSON p/ nome/turma do aluno (ou manter scraping no login)
- [ ] Fechar decisões em aberto da seção 8
- [ ] Confirmar stack (React+Vite + Python + SQLite)
- [ ] Definir nome do projeto/pasta

---

## 11. Identidade visual

**Decisão (11/08/2026): estilo "Catálogo Clássico" + modo escuro.**

- Fundo papel envelhecido, tinta marrom escura, serifada (Playfair Display / Source Serif)
- Carimbo circular "Biblioteca Escolar" no header, bordas duplas, ficha de catálogo com número CDD no hover
- Capas são blocos de cor com moldura interna — protótipo usa cores por livro; na versão final, capas reais via Google Books com fallback na cor
- **Modo escuro**: papel marrom-escuro (#201a13), tinta creme, carimbo vermelho vivo; toggle persistente (localStorage, default segue o sistema)
- **Design system compartilhado**: `prototipos/estilo.css` (componentes: capas, fichas, tabelas, badges, tabs, stats, forms) + `prototipos/tema.js` (toggle com a mesma chave `biblio_tema` em todas as páginas)
- Protótipos em `~/biblioteca_escolar/prototipos/`:
  - `01-catalogo-classico.html` — catálogo (escolhido) · `04-login.html` — login
  - `05-detalhe-livro.html` — ficha do livro + solicitar empréstimo
  - `06-meus-emprestimos.html` — empréstimos do aluno (ativo/atrasado/devolvido)
  - `07-admin-dashboard.html` — painel (stats, atrasados, ranking, recentes)
  - `08-admin-livros.html` — CRUD de obras (formulário + tabela)
  - `09-admin-emprestimos.html` — devolução por nome+livro, ativos, histórico
  - `10-admin-alunos.html` — consulta por RA + gestão de admins

---

## 12. MVP funcional (11/08/2026)

**Rodando em `http://localhost:8123`** (FastAPI + SQLite + SPA vanilla com o design system aprovado). Código em `~/biblioteca_escolar/mvp/` — subir com `./run.sh` (porta: `PORTA=9000 ./run.sh`).

### Credenciais demo (modo mock)
| Perfil | RA | Senha |
|---|---|---|
| Bibliotecário | 123456789 | admin123 |
| Aluno | 987654321 | aluno123 |
| Aluno 2 | 555666777 | aluno123 |

### Autenticação
- Login RA+senha → **bearer token opaco** (32 bytes, salvo com hash SHA-256 no banco, nunca em texto plano)
- **TTL 24h** (`TOKEN_TTL_MIN` para teste) — expirado não passa em nenhuma rota
- **Logout revoga na hora**: marca `revogada_em`; purge automático de sessões velhas a cada login
- Token vai no header `Authorization: Bearer` (guardado em `sessionStorage`)
- Todos os `/api/*` exigem token; rotas admin exigem papel admin (403 para aluno)

### Segurança aplicada
- **Rate limit + lockout** no login: 5 falhas por RA+IP → bloqueio de 15 min (429)
- **Headers**: CSP estrita (sem inline scripts), X-Frame-Options DENY, nosniff, no-referrer, `Cache-Control: no-store` em `/api`, HSTS opcional (`FORCE_HTTPS=true`)
- **Validação**: Pydantic em todas as entradas, limites de tamanho, SQL 100% parametrizado
- **Transação atômica** no empréstimo (BEGIN IMMEDIATE) — dois alunos não pegam o último exemplar
- **Limite de livros** e **prazo** configuráveis no painel admin (tabela `configuracoes`)
- Admin não pode remover a si mesmo; livro com exemplares emprestados não pode ser reduzido/removido
- **Anti-bot Cloudflare (Turnstile)**: hook pronto no login — ativa definindo `TURNSTILE_SECRET_KEY`; sem a secret, fica inerte (o Okai pluga depois)
- Senhas nunca são logadas; tokens não expiram no cliente por inatividade (só TTL + logout)

### SED
- **Integrada e testada com RA real em 11/08/2026** (login 200, espelho com nome/CPF/email/nascimento)
- Modo **mock por padrão** (`SED_ENABLED != true`) — valida contra alunos seed (admin123/aluno123), sistema funciona offline e a suíte de testes roda nesse modo
- `SED_ENABLED=true` → valida na SED real via `LoginCompletoToken` (sedintegracoes); credenciais mock NÃO funcionam nesse modo
- Timeout de 8s com mensagem amigável se a SED cair; 401 vira "RA ou senha incorretos" e **403 mostra o
  motivo da SED** ("conta recusada") em vez de culpar a senha — ver a tabela de status no item 2
- Espelho do aluno criado no primeiro login (nome normalizado, CPF, email, nascimento); turma pendente (não vem do endpoint)

### Testes
`mvp/tests/test_api.py` — 28 asserts cobrindo auth, 401/403, CRUD, empréstimo, devolução, logout/revogação, rate limit, config e admins. **28/28 verdes.** (Atenção: a suíte mexe no banco — rode com banco descartável.)

## 13. Animações e interatividade ("Catálogo vivo") — 12/08/2026

Pacote de micro-interações aplicado em `mvp/web/` (CSS puro + JS vanilla, sem libs):

- **Transição entre views** — fade + slide ao trocar de rota (`.view.leave` → `.view.active`).
- **Skeleton loading** no catálogo — shimmer enquanto o fetch roda.
- **Busca com debounce** — filtra ao digitar (260ms), sem precisar do botão Buscar.
- **Clique nas capas** — agora via delegação de evento (`data-livro` + `gridOut` listener). Antes usava `onclick` inline, **bloqueado pela CSP**.
- **Count-up animado** nos números do dashboard (respeita `prefers-reduced-motion`).
- **Selo "Disponível/Esgotado"** carimba (stampIn) ao abrir o detalhe; capa do detalhe flutua levemente.
- **Hover nas capas** — elevação + "brilho varrendo" (::after animado).
- **Modal de confirmação** customizado no lugar do `confirm()` nativo (remover livro / admin), com Esc e clique fora para cancelar.
- **Toast** com saída animada; **shake** no card de login em erro; **spinner** no botão de login; botões com efeito press.
- `prefers-reduced-motion: reduce` desativa tudo.

### Correção de CSP (importante)
A CSP tinha `style-src 'self'` **sem `'unsafe-inline'`**, o que bloqueia silenciosamente os `style="..."` inline — **todas as capas ficavam na cor padrão (marrom)** e o `onclick` inline não executava. Corrigido em `main.py`:

```
style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;
```

`script-src 'self'` continua estrito (sem inline JS) — qualquer handler novo deve ser registrado via `addEventListener`, nunca `onclick` inline.

## 14. Fluxo de preparação (solicitado → pronto → ativo) — 12/08/2026

Decisão de produto com o Okai: quando o aluno pede um livro pelo site, o **bibliotecário separa** o exemplar e o aluno **busca no balcão durante o recreio**. O empréstimo agora tem ciclo de status:

```
solicitado → pronto → ativo → devolvido
             (expirada / cancelada a qualquer momento antes da retirada)
```

### Regras
- **Limite de solicitações**: cada aluno pode ter no máximo `limite_solicitacoes_pendentes` (default **2**) entre `solicitado` e `pronto`. O limite de `limite_livros_por_aluno` (default 3) continua valendo para livros `ativo` (com o aluno).
- **Prazo de preparação**: o bibliotecário tem `prazo_preparacao_dias` (default **2**) para separar. Solicitações não preparadas no prazo **expirar sozinhas** (`status='expirada'`) e o exemplar volta ao acervo. A expiração roda sob demanda (a cada leitura/escrita de empréstimos), sem cron.
- **Reserva do exemplar**: solicitar já decrementa `livros.disponiveis` (o exemplar fica reservado). Cancelar/expirada devolve; retirada não muda; devolução devolve.
- **Prazo de devolução começa na retirada**: `data_prevista` só é preenchida em `retirar` (hoje + prazo de empréstimo).
- **Duplicidade**: aluno não pode ter duas solicitações/empréstimos do mesmo livro ao mesmo tempo.
- **Cancelamento**: aluno (dono) ou admin pode cancelar `solicitado`/`pronto`; aluno não cancela solicitação alheia (403).

### Endpoints novos
- `POST /api/emprestimos` → cria com `status='solicitado'` (antes já nascia ativo)
- `POST /api/emprestimos/preparar` {emprestimo_id} → `solicitado` → `pronto` (admin)
- `POST /api/emprestimos/retirar` {emprestimo_id} → `pronto` → `ativo` + `data_prevista` (admin)
- `POST /api/emprestimos/cancelar` {emprestimo_id} → `solicitado`/`pronto` → `cancelada` (dono ou admin)
- `GET /api/emprestimos?status=solicitado` → filtro por status (admin)

### Frontend
- Header do admin mostra pill vermelha pulsante **"N solicitações p/ preparar"** (clica e vai para a aba Empréstimos).
- Dashboard: stats **A preparar** e **Pronto p/ retirada** + painéis com ações (Separar livro / Registrar retirada / Cancelar).
- Área do leitor: badges Solicitado / Pronto p/ retirada / Expirada / Cancelada; texto "Pronto para retirada! Passe no balcão no recreio"; botão Cancelar nas pendentes.
- Configurações: `prazo_preparacao_dias` e `limite_solicitacoes_pendentes` editáveis no dashboard.

### Banco
Migração automática em `db.migrar()` (recria a tabela `emprestimos`): registros antigos viram `ativo`/`devolvido` conforme `data_devolucao`. `BIBLIO_DB` (env) permite rodar com banco alternativo (usado nos testes).

### Testes
`mvp/tests/test_api.py` reescrito para o fluxo completo — **44 asserts verdes** (solicitação, reserva, limites, cancelamento, preparo, retirada, devolução, expiração, busca, logout, rate limit, config, admins). Rode com banco descartável:
`BIBLIO_DB=/tmp/x.db PORTA=8124 ./venv/bin/python server/main.py` + `TEST_BASE=http://127.0.0.1:8124 ./venv/bin/python tests/test_api.py`

## 15. Leitura de capa por IA (preenchimento automático) — 12/08/2026

No formulário "Novo registro" (admin), o botão **📷 Foto da capa** envia a imagem para
`POST /api/livros/ler-capa`, que usa o **chat multimodal GRÁTIS da Zoice** (`~/zoice_api/zoice_chat.py` —
Gemini 2.5, 0 créditos) para extrair título, autor, gênero, ano, ISBN e sinopse e preencher o form.

- **Isolamento**: o `ZoiceChat` é importado de forma lazy dentro da rota (nunca no boot). Se a Zoice cair,
  a rota responde 502 com mensagem amigável e o resto do sistema funciona normalmente.
- **Prompt calibrado** pede JSON estrito; o parser (`_extrair_json_ia`) tolera fences markdown e texto solto.
- Gênero é validado contra a lista do sistema (fora da lista → campo não preenchido). Ano validado 1000-2100.
- Upload: JPG/PNG/WebP, máx 8MB (`MAX_BODY` subiu para 10MB para caber o multipart).
- **Dependência nova**: `python-multipart` (requerido pelo `UploadFile` do FastAPI).
- **Pitfall ativo (12/08/2026)**: a Zoice está devolvendo **429 em TODAS as contas e modelos** — quota FREE
  do Google AI Studio upstream zerada (compartilhada entre todas as contas; trocar conta NÃO resolve).
  Enquanto isso, a funcionalidade fica indisponível com erro amigável — sem mudança de código quando voltar.

## 16. Melhorias de operação (13/08/2026)

### Backup automático do banco
- `mvp/backup.sh` copia `biblioteca.db` para `mvp/backups/biblioteca_<data>.db` e mantém os 14 mais recentes
  (com `PRAGMA quick_check` de integridade). Cron diário às 22h via Hermes (`biblio_backup.sh`, silencioso em sucesso).

### Capa real por ISBN (Google Books)
- Campo `capa_url` em `livros` (migração automática) — o catálogo e o detalhe mostram a **imagem real da capa**
  quando preenchido (o texto desenhado fica como fallback).
- Botão **"Buscar capa"** no formulário (admin): consulta o Google Books API pelo ISBN (sem chave) e preenche
  título, autor, ano, sinopse e a capa (`fCapaUrl` oculto enviado no POST/PUT).
- CSP: `img-src` liberado para `books.google.com` e `upload.wikimedia.org` (capas). **Pitfall**: a quota do
  Google Books sem chave é por IP/dia — em IPs de datacenter costuma estar esgotada; em IP residencial funciona.

### Relatório CSV para a secretaria
- `GET /api/admin/relatorio?tipo=emprestimos|ativos|atrasados|devolvidos` → CSV separado por `;` com BOM
  (Excel abre acentos corretamente) + `Content-Disposition` para download.
- Botão **"Exportar CSV"** no dashboard (fetch + blob + download).

### Turnstile (adiado de propósito)
As chaves do autoava são vinculadas ao domínio autoava.us — Turnstile rejeita sitekey em outro domínio.
Ativar só quando o site tiver domínio próprio (deploy real). O código do backend já aceita o token.

## 17. Preparação para a apresentação de MVP (27/10/2026)

Objetivo: o site precisava parecer uma biblioteca em uso na frente da banca, não um seed de agosto.

### Acervo com capas reais hospedadas no próprio site
- `mvp/tools/capas_acervo.py` baixa a capa de cada obra do Open Library para `mvp/web/capas/<id>-<slug>.jpg`
  e grava o caminho relativo em `livros.capa_url` (`capas/...`, servido por `img-src 'self'`). Assim a
  apresentação **não depende de internet de terceiros** — só do servidor.
- Busca em duas etapas: `q=` com `language=por` (pega a edição brasileira) e, se falhar, a edição em inglês
  via mapa `ALIASES`. Entre os candidatos, escolhe o JPEG de maior resolução (mínimo desejado 280 px de largura).
- Acervo subiu de 12 para **36 obras** (`--semear`, títulos em `ACERVO_EXTRA` com sinopse escrita em PT-BR;
  a sinopse automática do Open Library vem em inglês e não serve para o público da escola).
- Rodar de novo: `./venv/bin/python tools/capas_acervo.py --semear --aplicar` (simula sem `--aplicar`).

### Estado de demonstração coerente com a data
- `mvp/tools/demo_apresentacao.py` reescreve os empréstimos em datas relativas a hoje: 3 ativos (um atrasado
  em 6 dias), 1 pronto p/ retirada, 1 solicitação pendente e 10 devoluções no histórico — e recalcula
  `livros.disponiveis`. Antes, todo empréstimo ativo aparecia como "atrasado há 70 dias".

### Correções de interface encontradas nesta rodada
- **Capas reais não apareciam nas listas de empréstimos**: `_emprestimo_dict` não expunha `capa_url` e as
  queries não selecionavam `l.capa_url`, então aluno, painel e dashboard desenhavam a capa sintética. Todas
  as 8 queries que alimentam o dicionário foram ajustadas, e as listas passaram a usar `coverHtml()`.
- `coverHtml()` marca a capa com `tem-capa` — com imagem real, o título/autor desenhados somem.
- Selo "Disponível/Esgotado" ficava **atrás** da capa (`.selo` sem `z-index`); agora `z-index:3`.
- Ficha do livro rotulava o ISBN como "Classificação".
- Rotas inexistentes mostravam "Página não encontrada"; agora `#/admin` e similares redirecionam para a tela
  inicial do perfil (e visitante vai para o login).
- KPI "1 ATRASADOS" virou singular quando o número é 1.
- "Empréstimos recentes" do dashboard ordenava por `id` (ordem de inserção); agora por `data_solicitacao`.
- **Cache**: `index.html` passou a responder `Cache-Control: no-cache`. Sem isso o navegador segurava o HTML
  antigo e continuava rodando o `app.js?v=` velho depois de publicar (aconteceu nesta rodada, no Chrome do
  Okai). O `?v=` do `index.html` deve ser bumpado a cada mudança de front.

### Antes de abrir o repositório ao público (27/10/2026)
- `mvp/tools/sed_monitor.log` saiu do versionamento **e do histórico** (`git filter-branch`):
  o arquivo tinha RAs de alunos. Logs em `mvp/tools/*.log` agora estão no `.gitignore`.
- Os exemplos que citavam RA de aluno de verdade (DOCUMENTACAO, `sed_client.py`, `main.py`,
  `demo_apresentacao.py`) passaram a usar os RAs fictícios do seed (123456789 / 555666777 / 987654321).
- O script de demonstração agora usa só os alunos fictícios do seed; a base local deixou de amarrar
  empréstimos em nome de aluno real.
- `biblioteca.db`, `backups/` e `.env` continuam fora do repositório (`.gitignore`) — conferido no
  histórico inteiro com `git rev-list --all --objects`.

### Pendências conhecidas (não mexidas aqui)
- **Solicitação "pronta" nunca expira**: `db.expirar_solicitacoes` só trata `status='solicitado'`; um livro
  separado e não retirado fica reservado para sempre. Exigiria regra nova (prazo de retirada) — decisão do Okai.
- **ISBNs do seed são fictícios** (`978-85-01-0000X-Y`); as 24 obras novas ficaram sem ISBN.
- Turma do aluno continua vazia (não vem do `LoginCompletoToken`).
- Login de demonstração depende da SED real (`SED_ENABLED=true`); em modo mock o `admin123` do seed entra
  como ADMIN e por isso nunca deve ser usado no hostname público.

## 18. Anti-bot (Cloudflare Turnstile) no login — 28/10/2026

Motivo: o bloqueio local de tentativas (`auth.py`) engasgava o próprio dono. Atrás do túnel o
`request.client.host` é sempre `127.0.0.1`, então a chave do rate limit era "RA + IP da Cloudflare" e
qualquer erro de outra pessoa travava a conta para todo mundo. Com captcha, o bloqueio deixa de ser a
única defesa.

- **Backend**: `_validar_turnstile` já existia e ficava inerte sem `TURNSTILE_SECRET_KEY`. Agora valida
  com `remoteip` do visitante real (`CF-Connecting-IP`). Ativo só quando a secret existe; sem ela o login
  funciona como antes.
- **Chave pública**: `GET /api/publico` devolve `turnstile_sitekey` (sem autenticação) — o front só monta o
  widget quando recebe uma chave, então ligar/desligar é só mexer no `.env` e reiniciar.
- **Rate limit**: chave por `CF-Connecting-IP` (não mais o IP do túnel) e defaults `8` falhas / `10 min`
  (`LOGIN_MAX_TENTATIVAS`, `LOGIN_JANELA_SEG`).
- **Front**: widget explícito no cartão de login (`#cfTurnstile`), token enviado como `cf_turnstile_token`,
  reset em erro de login e re-render ao trocar de tema.
- **CSP**: `challenges.cloudflare.com` liberado em `script-src`, `connect-src` e `frame-src` — sem os três
  o widget não carrega (os iframes internos da Cloudflare ainda usam subdomínios próprios, bloqueados pelo
  CSP *deles*, sem quebrar o login).
- **Chaves**: as mesmas do projeto autoava (`~/automateava/Server/.env.local`). O widget aceitou
  `library.autoava.us` por ser subdomínio do domínio já configurado — não foi preciso criar widget novo.
  Ao editar o `.env` por script, cuidado com o BOM do `.env.local`: copiar o valor errado deixou a sitekey
  vazia e o widget não montava (sintoma: `/api/publico` devolvendo `""`).

- **Estado do botão de entrar**: ele só fica clicável com RA **e** senha preenchidos e, quando o anti-bot
  está ativo, com o token do captcha já resolvido (o endpoint devolve 400 sem token, então clique antecipado
  só geraria erro). Enquanto o widget resolve, o rótulo é "Aguardando verificação…"; se o captcha falha,
  "Verificação falhou" e o botão continua travado.

Prova medida no domínio público: token real do widget (730 chars) → login com senha errada devolveu
**401 da SED** (captcha aceito); sem token → **400 anti-bot**.

## 19. Modo escuro com tratamento próprio — 28/10/2026

O escuro era o claro invertido: toda borda `var(--ink)` virava um traço creme quase branco, e o
resultado parecia wireframe. Agora a linha estrutural tem token próprio:

- `--line` (light `#1d2234`, dark `rgba(221,219,199,.26)`) e `--line-soft` (dark `.13`) — 20 regras de
  borda passaram a usá-los; no claro nada muda porque `--line` é a própria tinta.
- Superfícies no escuro não têm contorno duro: ganham gradiente sutil + brilho interno no topo
  (`inset 0 1px 0`) e sombra quente. O cartão de login mantém o deslocamento verde-limão da identidade,
  em opacidade .22.
- Fundo: três glows (azul no topo, limão à direita, coral embaixo) + textura de pontos em 4 px + gradiente
  vertical, para o escuro ter profundidade em vez de ser um retângulo chapado.
- Detalhes de identidade no escuro: aba ativa e links em verde-limão, `btn.primary` limão com texto escuro,
  foco de input com halo limão, hover de tabela esverdeado.

O modo claro foi conferido depois da troca (mesmos valores visuais de antes).

## 20. Catálogo com prateleiras + notas externas — 28/10/2026

Decisão de produto: **híbrido**, não "Netflix puro". Carrossel resolve descoberta; aluno de biblioteca
normalmente já sabe o que procura, então grade + filtro continuam sendo o caminho principal.

- `GET /api/catalogo` (autenticado) devolve `mais_alugados` (contagem real de empréstimos),
  `melhores_avaliados` e `novidades` (últimas catalogadas).
- **Notas**: `livros.nota_media/nota_qtd/nota_fonte`, preenchidas por `tools/notas_acervo.py`.
  Fonte primária é o Open Library (`search.json` com `ratings_average`/`ratings_count`; também existe
  `works/<id>/ratings.json` por obra). O Google Books tem `averageRating`/`ratingsCount` no `volumeInfo`
  (é o campo que aparece no preenchimento automático), mas a API sem chave responde **429** neste IP — o
  script tenta Google por ISBN e cai para o Open Library. Cobertura medida: **34 de 36 obras**.
- Títulos brasileiros quase nunca têm nota na edição nacional; o script usa mapa `ALIASES` (título em
  inglês) e fica com o candidato de **maior número de avaliações**, então "A Revolução dos Bichos" pega a
  nota de *Animal Farm* (604 avaliações) em vez de 2 avaliações da edição PT.
- Ranking usa nota ponderada `(media*qtd + 4*25)/(qtd+25)` — sem isso um livro com 5 avaliações de 5,0
  passaria na frente de um com 405 de 4,3.
- Front: três prateleiras com deslize horizontal (setas no desktop, swipe no celular, ocultas abaixo de
  760 px) + grade paginada de 24 por página (6×4). Busca ou filtro de gênero escondem as prateleiras —
  é o modo "quero achar este livro".
- **Sem nota inventada**: a prateleira diz que a nota é do catálogo externo. Avaliação dos próprios alunos
  (estrelas + comentário) exigiria tabela nova e ficou fora deste escopo.

## 21. Turma/série do aluno — agora automática (28/10/2026)

Primeiro tentei o caminho do HTML (`sed.educacao.sp.gov.br/GradeAulaAluno/Index`) e ele **não serve**:
o JWT do `LoginCompletoToken` não é sessão do site (a página devolve 200 com a home de login), o
`POST /Logon/Logon/` com usuário/senha voltou 200 com 0 bytes e sem o cookie `SED=`, e o `DadosUsuario`
não tem campo de série.

O caminho que **funciona** é a API de declaração de matrícula do mesmo BFF:

```
GET https://sedintegracoes.educacao.sp.gov.br/saladofuturobffapi/ncaapi/api/DeclaracaoMatriculaSF/Matriculas
     ?anoLetivo=2026&codigoAluno=<codigo>
     Ocp-Apim-Subscription-Key: <a mesma chave do login>
```

Devolve `escola`, `tipoDeEnsino`, `turma` (ex.: `6082 - DESENVOLVIMENTO DE SISTEMAS - 3ª SERIE B MANHA
ANUAL`) e `situacaoAluno`.

Três detalhes que custaram a descoberta:

1. **A sessão vem do próprio login.** O `LoginCompletoToken` responde com `Set-Cookie: sf_sid=<uuid>;
   domain=.educacao...` (+ `ApplicationGatewayAffinity*`). Por isso `sed_client` passou a usar
   `requests.Session()`: sem o cookie `sf_sid` a matrícula responde **401**.
2. **`codigoAluno` não é o `CD_USUARIO`.** Com o `CD_USUARIO` inteiro a resposta é 200 com
   `Matriculas: []`; o código certo é o **CD_USUARIO sem o último dígito** (confirmado em 3 contas).
3. **Precisa de User-Agent de navegador.** Com o UA do `python-requests` o gateway responde **403** com
   ~200 KB de HTML; com UA de Chrome, 200 e o JSON. (A resposta também vem com BOM UTF-8, então
   `resp.json()` estoura — daí o `_json_bom()`.)

Implementação em `sed_client.py`: `_turma_da_matricula()` roda depois do login, tenta o ano corrente e o
anterior, prefere a matrícula com `situacaoAluno = Ativo` e formata para `3ª série B · Manhã`
(`_formatar_turma`). Falha em silêncio: sem turma o login continua funcionando e a UI mostra "—".
O espelho (`alunos.turma`) só é sobrescrito quando vem algo.

### Onde a série aparece na interface

- **Aluno**: pill ao lado do RA no cabeçalho (`3ª série B · Manhã`), para qualquer tela logada. Sessões
  antigas (gravadas antes da extração existir) se atualizam sozinhas: no boot o app chama `/api/auth/me`
  e regrava o usuário quando a turma mudou.
- **Bibliotecário**: coluna **Turma** na tabela de empréstimos, turma ao lado do nome nas listas do
  painel (solicitações, prontos, atrasos) e no card "Separado em … para …", além da consulta de aluno,
  do CSV e — com a permissão de admin — do mesmo pill no cabeçalho.
- `_emprestimo_dict` passou a expor `aluno_turma`; as 7 consultas que o alimentam trazem `a.turma`.

### Série como etiqueta (3B, 1C…) — 28/10/2026

Toda vez que o nome do aluno aparece, vem a etiqueta da série em negrito, no formato `3B`/`1C`:
`serieCurta("3ª série B · Manhã")` → `3B` (aceita "3º ano A", "9º ano Z" e a turma crua da SED).
`serieBadge()` gera `<span class="serie-tag serie-N">` com cor por ano — 1 coral, 2 azul, 3 limão,
9 roxo, demais neutro, com variantes para o tema escuro — e `title` com a turma completa.

Onde aparece: cabeçalho do aluno/admin (versão maior), listas do painel (solicitações, prontos, atrasos),
tabela de empréstimos ativos e histórico, e consulta de aluno. A coluna "Turma" separada saiu: a etiqueta
dentro da célula do nome evita cabeçalho de 7 colunas com 6 células.


## 22. Renovação, recado do bibliotecário, avaliação e quantidade — 25/11/2026

Pedido da orientação do pré-TCC (lista de 4 itens). Decisões tomadas com o Okai antes de codar:
"quantidade de empréstimo" = mostrar ao aluno **quantos livros ele tem e qual o limite** e, no painel,
a contagem por aluno — não é registrar mais de um exemplar por empréstimo.

### Renovação

- `emprestimos.renovacoes INTEGER NOT NULL DEFAULT 0` (migração automática em `db.migrar`).
- Config `max_renovacoes` (padrão **1**, `0` desliga), editável na tela de configurações.
- `POST /api/emprestimos/renovar` com `{emprestimo_id}`: aluno renova o próprio, admin renova qualquer um.
  Nova `data_prevista` = prevista atual + `prazo_emprestimo_dias` (se já venceu, conta de hoje).
- **Regras**: só empréstimo `ativo` já retirado; atrasado **não** renova (devolve no balcão);
  respeita `max_renovacoes`. Quem tem outro livro atrasado *pode* renovar — a regra mais dura foi
  descartada porque não foi pedida e travava o aluno por um livro alheio à renovação.
- Interface: botão **Renovar +Nd** no card do aluno (só quando `pode_renovar`), com contador
  "renovação 1/1" no texto do empréstimo. `_emprestimo_dict` expõe `renovacoes`, `max_renovacoes`,
  `pode_renovar`.

### Recado do bibliotecário (feedback)

- `emprestimos.feedback TEXT` + `feedback_em` (migração automática).
- `PUT /api/emprestimos/feedback` `{emprestimo_id, texto}` — **só admin**; texto vazio apaga.
- Aluno vê o recado no card de "Meus empréstimos" (bloco com borda verde e data); o painel marca a
  linha com 💬 e o botão **Recado** abre o modal `pedirTexto()` já preenchido para editar.

### Avaliação dos alunos

- Tabela `avaliacoes (id, livro_id, aluno_ra, nota 1–5, comentario, criado_em, UNIQUE(livro_id, aluno_ra))`.
- `POST /api/livros/{id}/avaliacao` `{nota, comentario}` — **exige que o aluno já tenha retirado o livro**
  (`emprestimos.data_emprestimo IS NOT NULL`). Reavaliar substitui (`ON CONFLICT … DO UPDATE`).
- `GET /api/livros/{id}` passa a devolver `nota_alunos`, `avaliacoes_alunos`, `minha_avaliacao`,
  `pode_avaliar` e `ultimas_avaliacoes` (5 mais recentes com nome do aluno).
- A nota dos alunos é **separada** da `nota_media` externa (Open Library/Google Livros), que continua
  alimentando a prateleira "melhores avaliados". Não misturar as duas fontes.
- Interface: card "Avaliação dos alunos" na ficha, com estrelas clicáveis, comentário opcional e lista.

### Quantidade de empréstimo visível

- `GET /api/limites` (qualquer usuário logado) devolve prazos e limites. **Corrige um bug antigo**: a tela
  do aluno chamava `/api/admin/config` (403 para aluno) e caía em constantes fixas 2/3 no JS, então um
  limite configurado pela escola não aparecia para o aluno. Agora as duas telas leem `/api/limites`.
- Painel: coluna **Livros** na tabela de ativos com `aluno_ativos/limite` (subquery em
  `GET /api/emprestimos`), mais "ren. N" quando houve renovação.

### Testes

`tests/test_api.py` cresceu de 50 para **75 verificações**: renovações (feliz, atrasado, limite, alheio,
admin, solicitação não retirada), recado (admin escreve, aluno lê, aluno não escreve, vazio apaga),
avaliação (quem não pegou, quem pegou, média, reavaliar, nota 6 → 422) e limites (200/401 e campo
`aluno_ativos` no painel).


## 23. Domínio próprio: jacoteca.jaconias.uk (26/11/2026)

O site passou a ter endereço próprio. Nada de infraestrutura nova: a mesma máquina, o mesmo serviço na
`8123`, o mesmo túnel `library` — só um hostname a mais e uma zona DNS nova.

- Zona `jaconias.uk` já estava na conta Cloudflare e `active` (nameservers `dorthy`/`kanye.ns.cloudflare.com`).
- Ingress do túnel `library` (API `/accounts/{acc}/cfd_tunnel/{tid}/configurations`) agora tem **duas**
  regras, ambas para `http://127.0.0.1:8123`: `jacoteca.jaconias.uk` e `library.autoava.us`, seguidas do
  catch-all `http_status:404`. O catch-all é obrigatório e tem que ser a última regra.
- DNS: `CNAME jacoteca` → `a9183eac-….cfargotunnel.com`, **proxied**. Sem proxy não funciona (o edge
  precisa terminar TLS e rotear pelo túnel).
- **Turnstile é o passo que quebra o login se esquecido**: o widget `LoginWidget`
  (`sitekey 0x4AAAAAADMrAhcJWOcJ0a_Z`) lista domínios explicitamente e subdomínio **não** herda do apex.
  Foi preciso adicionar `jaconias.uk` e `jacoteca.jaconias.uk` via
  `PUT /accounts/{acc}/challenges/widgets/{sitekey}` — a identificação do widget na API é a **sitekey**,
  não um `id` (o `GET` de lista não devolve `id`).
- Prova de ponta a ponta: `GET /` 200 com título `Jacoteca · Biblioteca Escolar`, `/api/publico` devolvendo
  a sitekey, `POST /api/auth/login` sem token do captcha respondendo 400 "Verificação anti-robô
  obrigatória", e o widget renderizando "Verificando…" no navegador real.
- Token de API usado: arquivo em `~/.config/cloudflare/api_token` (600). Permissões necessárias:
  Zone·DNS·Edit, Zone·Zone·Edit, **Account·Cloudflare Tunnel·Edit** e **Account·Turnstile·Edit**, com
  **Account Resources preenchido** — sem isso os endpoints de conta respondem 1001/10000 mesmo o token
  "tendo todas as permissões" marcadas.


## 24. Slides hospedados no mesmo domínio (26/11/2026)

`https://jacoteca.jaconias.uk/apresentacao/` serve a apresentação direto do FastAPI — sem serviço novo,
sem hostname novo, sem DNS novo.

- `main.py` monta `StaticFiles(APRES_DIR, html=True)` em `/apresentacao`, **antes** do mount da raiz
  (`app.mount("/", …)` engole qualquer rota registrada depois dele) e só quando a pasta existe
  (`APRES_DIR = raiz_do_projeto/apresentacao`) — no kit do pendrive, onde a pasta fica em outro lugar,
  o site sobe normalmente sem os slides.
- `/apresentacao` sem barra final dá 404 no StaticFiles; rota explícita devolve **308** para `/apresentacao/`.
- Tudo na apresentação é caminho relativo (`style.css`, `img/`, `fonts/`, `deck.js`), então servir em
  subpasta funciona sem tocar em nada.
- Conferido no ar: `/apresentacao/` 200, `1-plataforma.html` e `2-codigo.html` 200, CSS/JS/JPEG 200,
  fonte Space Grotesk aplicada e imagens carregando (1200 px) no navegador real.
- **Fica público.** Os prints mostram dados do seed (nomes fictícios) e o slide de dívidas técnicas cita
  hash com salt fixo e rate limit em memória. Se quiser fechar, as opções são Cloudflare Access na rota
  ou uma senha simples na aplicação.


## 25. URLs de verdade no lugar de `#/` (26/11/2026)

O endereço virou `https://jacoteca.jaconias.uk/login` (antes `/#/login`). Migração de hash router para
History API, sem framework.

- **Cliente** (`app.js`): rotas agora são caminhos (`/login`, `/catalogo`, `/meus-emprestimos`,
  `/livro/{id}`, `/admin/dashboard|livros|emprestimos|alunos`); `navegar(destino, substituir)` faz
  `pushState`/`replaceState` + render; `popstate` re-renderiza (botão voltar funciona); clique em
  `<a href="/…">` é interceptado e não recarrega. Rota inválida ou sem permissão usa `replaceState`
  para não empilhar lixo no histórico.
- **Link antigo** (`/#/meus-emprestimos` em favorito/QR) é convertido para caminho no boot
  (`history.replaceState`) — nada quebra.
- **Servidor** (`main.py`): o `app.mount("/", StaticFiles…)` saiu; no lugar há um catch-all
  `@app.get("/{caminho:path}")` que devolve o arquivo de `web/` quando existe e o `index.html` no resto
  (é o SPA que roteia). Guardas: `api/*` → 404 JSON; **caminho com extensão que não existe → 404**, senão
  o navegador recebia HTML no lugar de CSS/JS e o erro real aparecia como MIME errado
  (`Refused to execute script … MIME type text/html`). Traversal barrado com `resolve()` + prefixo da raiz.
- **Assets passaram a ser absolutos** no `index.html` (`/estilo.css`, `/app.js`…): com caminho relativo,
  abrir `/livro/8` pedia `/livro/estilo.css`.
- **`capa_url` é relativa no banco** (`capas/x.jpg`): `coverHtml` prefixa `/` quando não é absoluta,
  senão a capa quebrava em qualquer rota funda.
- **Armadilha de JS**: `(cond ? history.replaceState : history.pushState)(…)` estoura
  `TypeError: Illegal invocation` (método perde o `this`). Chamar dentro de `if/else` resolve — e o
  sintoma era "clico e nada acontece", sem erro na tela.
- Conferido no ar: `/login` 200 (URL final `/login`, Turnstile renderizando, CSS/fontes aplicados),
  `/catalogo` e `/livro/8` 200 com 47/47 capas carregando, F5 mantém a tela, voltar funciona,
  `/#/meus-emprestimos` vira `/meus-emprestimos`, `naoexiste.js` 404. Suíte: 75/75.

## 26. Acervo real a partir de fotos de capa (26/11/2026)

### O que entrou

- **76 fotos** de capas (WhatsApp, ~900x1600) importadas de `C:\Users\vh450\Downloads\Nova pasta`.
- **69 livros** cadastrados com a foto como capa, **7 títulos repetidos** viraram exemplar extra
  (Dom Casmurro x4, Helena, Alguma poesia) ou livro novo quando era edição diferente
  (Memórias Póstumas de Brás Cubas em cordel).
- **26 livros de exemplo apagados** (25 sem empréstimo + o livro `teste`). Restaram 10 títulos de
  exemplo que têm empréstimos de demonstração — remoção pendente de decisão do Okai.
- Acervo hoje: **81 títulos, 114 exemplares**.

### Ferramenta: `tools/importar_capas.py`

```
./venv/bin/python tools/importar_capas.py --pasta "<pasta>"            # simula (não grava)
./venv/bin/python tools/importar_capas.py --pasta "<pasta>" --aplicar  # grava
```

- Lê a capa por visão (prompt que proíbe inventar), busca metadados em Open Library/Google Books,
  copia a foto para `web/capas/NNN-slug.jpg` e insere o livro com 1 exemplar.
- **Relatório incremental** em `tools/importacao_capas.jsonl` (uma linha por foto): retomar não
  duplica nada. `--recomecar` refaz.
- Pula título+autor já existentes (`duplicado`) — por isso rodar de novo é seguro.
- `--limite N` processa só as N primeiras.

### Duas armadilhas resolvidas

1. **Visão em 429 derrubava o "ler capa"**: `_identificar_texto_capa` usava só a rota `api`
   (pool de chaves). Quando o pool esgotava, todo mundo tomava 502. Agora tenta `api` e cai para
   `playground` (env `CAPA_VISION_ROTAS` controla a ordem). Antes do conserto, a leitura de capa
   estava **quebrada em produção** — testado depois: `/api/livros/ler-capa` devolve o OCR certo.
2. **Foto deitada no acervo**: 10 das 76 fotos vieram 1600x900 (conteúdo girado 90°), sem EXIF.
   Navegador não gira nada — as capas apareciam deitadas no catálogo. Foram giradas com Pillow
   (`rotate(90, expand=True)`); originais ficam em `web/capas/_originais_deitadas/`.
   Regra: **girar no sentido anti-horário (+90)** corrige as fotos do WhatsApp deste lote.

### Revisão de texto que o OCR errou

- Troca de título/autor (`mário de andrade | pauliceia desvairada`), lixo de cobertura
  (`Machado de Assis / Toni D'Agostinho`, `de Lima Barreto por Edgar Vasques`), tudo em CAIXA ALTA.
- 28 títulos corrigidos por tabela explícita + regra de Caixa Alta. `Enigma` do catálogo era
  `Claro Enigma` (Drummond) — corrigido.
- Sobraram 2 livros sem autor e 66 sem gênero: o card não mostra mais etiqueta vazia
  (`${l.genero ? ... : ""}`), o admin mostra `—`.

### Testes

73 verificações passando (`TEST_BASE=... tests/test_api.py`) com banco limpo.

## 27. Capas digitais no lugar das fotos (26/11/2026)

As fotos de celular davam cara de "foto de livro em cima da mesa". O acervo inteiro passou a usar
**capa tipográfica gerada**: papel creme, faixa de cor, título em Space Grotesk, autor em DM Sans,
letra inicial gigante a 7% de opacidade e o selo "J." no pé.

- Ferramenta: `tools/capas_digitais.py`
  - `--amostra N` gera só N para conferir; `--aplicar` grava em `web/capas/digital-NNN.jpg`
    e atualiza `capa_url`; `--ids 62,68` faz livro por livro.
  - Renderiza HTML com Playwright usando **as fontes do site** (`apresentacao/fonts/*.woff2`),
    600x900, JPEG q88. Fonte de cor: paleta curada de 8 cores, escolhida por hash do título
    (mesma cor para o mesmo livro, sempre).
  - O título encolhe sozinho (58px → 26px) até caber em 5 linhas (`scrollHeight > 560`).
- **Reversível**: `tools/capas_antes_digitais.json` guarda o `capa_url` anterior de cada livro.
  Para voltar: percorrer o JSON e fazer `UPDATE livros SET capa_url = ?`.
- Não precisa reiniciar o serviço: capa é arquivo estático lido por requisição.
- Alternativa descartada: buscar capa oficial em catálogo. Teste em 14 livros deu **6/14** e as
  edições vinham estrangeiras (Duna em inglês) — mistura pior que padronizar.

## 28. Capa editável pelo administrador (26/11/2026)

Antes: o campo da capa era `<input type="hidden" id="fCapaUrl">`. Só a busca por ISBN/catálogo
preenchia — **o bibliotecário não conseguia escolher nem trocar a capa**, e a foto anexada servia
apenas para o OCR identificar o livro.

Agora o formulário de Livros tem o bloco **"Capa do livro"**:

- **Prévia** (124x186) do que está salvo.
- **Campo de endereço**: aceita `https://…` ou caminho relativo `capas/arquivo.jpg`.
- **Enviar imagem do PC**: `POST /api/livros/{id}/capa` (multipart, só admin).
  - Aceita JPG/PNG/WebP, **máx. 8 MB**, confere os bytes de assinatura (não confia no content-type).
  - Grava `web/capas/capa-{id}-{sha1[:10]}.jpg` e atualiza `capa_url`.
  - Em **cadastro novo** a imagem fica pendente na tela e é enviada logo depois do `POST /api/livros`
    (precisa do id), com aviso se o upload falhar.
- **Remover capa**: zera `capa_url`; a obra volta para a capa padrão do sistema.

Regras/limites: aluno recebe **403**; livro inexistente **404**; tipo errado **400**.
Não há Pillow no servidor: a imagem é gravada como veio — pedir ~1200 px de largura para não pesar.
Testes: seção 18 da suíte (+5 verificações, total **78**).

Também corrigido no caminho: `web/api.js` ainda mandava para `#/login` quando a sessão expirava;
agora faz `history.replaceState` + `App.router()`.

## 29. Busca automática de capa real — o que dá hoje (26/11/2026)

`tools/capas_reais.py` (simula por padrão):

```
./venv/bin/python tools/capas_reais.py --baixar            # baixa para conferir
./venv/bin/python tools/capas_reais.py --aplicar           # grava e atualiza capa_url
GOOGLE_BOOKS_KEY=... ./venv/bin/python tools/capas_reais.py --aplicar
```

Resultado da rodada só com Open Library (sem chave): **26 candidatos em 81**, 21 aplicados,
**3 revertidos na revisão** (capa em inglês de "A Hora da Estrela", "Helena" edição Livro do
Professor, "Lira dos Vinte Anos" com etiqueta de biblioteca) — sobraram **18 capas reais**,
63 tipográficas.

Regras de aceitação embutidas: nota = semelhança de título + sobrenome do autor; idioma `por` soma
0,06, **capa `eng` em título brasileiro perde 0,45** (foi o que deixou passar "The Hour of the
Star" antes); nota mínima 0,68; imagem precisa ter ≥240 px de largura e proporção de capa.

Limite real: Google Books responde **429 no projeto anônimo** (cota global do dia) e as 9 chaves
`AIza…` do PC não têm a Books API habilitada (403 ACCESS_DENIED). Com chave própria, a cota é 1.000/dia
e o acervo inteiro é consultado em ~3 minutos.

## 30. UI para celular (26/11/2026)

Camada nova no **fim** de `web/estilo.css` (`@media (max-width:700px)`), para vencer as camadas
antigas por ordem, sem reescrever o resto:

- **Cabeçalho**: faixa numa linha com reticências, selo do "J." em 46 px, e a linha do usuário
  (RA · turma · Sair · tema) alinhada com `justify-content:flex-end` + `margin-right:auto` no
  bloco do usuário. O `<br>` entre usuário e tema é escondido.
- **Tema**: o glifo `☾` não existe em DM Sans (saía como "◄") — no celular o ícone é escondido e
  fica só o texto "Escuro/Claro".
- **Busca**: `.toolbar-cat` vira grid — campo ocupa a linha toda (com borda), gênero + botão embaixo.
  Inputs a **16 px** para o iOS não dar zoom sozinho.
- **Grade**: 2 colunas fixas (`repeat(2,minmax(0,1fr))`); antes `minmax(165px,1fr)` caía para 1 coluna.
- **Prateleiras**: cards a `42vw` (máx. 168 px).
- **Ficha do livro**: capa em `min(58vw,220px)` e a **barra da ação vira sticky no rodapé**
  (`position:sticky;bottom:0`), com o botão em largura total — antes o "Solicitar empréstimo" ficava
  três telas abaixo.
- **Admin**: `#tabelaLivros` ganhou id e no celular esconde capa, gênero e exemplares; sobram
  Título / Autor / Ações, com Editar e Remover empilhados. As outras tabelas continuam com
  `.table-wrap` rolando na horizontal.

Verificação: Playwright em 390x844 (`is_mobile`, DPR 2) nas telas login, catálogo, grade, ficha,
empréstimos, admin e tema escuro; `document.scrollWidth == 390` (sem overflow horizontal).
Testes: seção 19 nova (+4 verificações, total **82**).

## 31. Página de acesso rápido por QR Code (01/12/2026)

Página pública nova em **`/acesso`** (sem login), feita para virar cartaz na parede da biblioteca e
levar o aluno do PC para o celular sem digitar endereço.

- `mvp/web/acesso.html` + `acesso.css` + `acesso.js`: usa os tokens de `estilo.css` (mesma identidade,
  tema claro/escuro vem do `tema.js`), layout em duas colunas no desktop e empilhado no celular.
- **QR gerado no navegador** com `web/vendor/qrcode.min.js` (`qrcode-generator` 1.4.4, MIT, 20 KB
  servido de `/vendor/` — precisa ser `'self'` porque o CSP não libera CDN de script). O SVG é
  escalável, então fica nítido na tela e na impressão; margem de 2 módulos garante a zona de silêncio.
- **Endereço codificado**: `location.origin + "/login"`; em `localhost`/IP privado (instância de
  desenvolvimento) cai no canônico `https://jacoteca.jaconias.uk/login`, senão o QR apontaria para um
  endereço que o celular não alcança.
- **Impressão**: `@media print` esconde cabeçalho/rodapé/passos e centraliza um cartaz A4 com fundo
  branco (o tema escuro não vaza para o papel).
- Rotas em `server/main.py`: `/acesso` (FileResponse) e `/acesso/` → 308, registradas **antes** do
  catch-all do SPA. Link no rodapé do site (`.foot-link` em `estilo.css`, com `?v=` bumpado).

Verificação (01/12/2026): suíte **84 passaram, 0 falharam** em instância descartável (banco vazio,
`:8125`, sem Turnstile); QR decodificado com OpenCV (`cv2.QRCodeDetector`) a partir do screenshot de
`https://jacoteca.jaconias.uk/acesso`, do celular (390 px), do tema escuro e do PDF A4 — todos
devolvendo `https://jacoteca.jaconias.uk/login`; `scrollWidth == viewport` em 1440 e 390.

### 31.1. O QR virou uma aba do login (01/12/2026)

Além da página `/acesso`, o cartão de login ganhou um seletor de forma de acesso: **RA e senha** |
**Acessar por QR**. A aba do QR mostra o mesmo código (SVG gerado no navegador, `/vendor/qrcode.min.js`)
dentro do próprio cartão; a faixa do topo passou a dizer "Acesso do aluno" para não repetir o rótulo da aba.

- O painel da senha não é destruído ao trocar de aba — é só `hidden` — porque o widget do Turnstile já está
  renderizado ali e o `atualizarBotao()` continua dono do estado do botão.
- Voltar para "RA e senha" devolve o foco ao campo do RA.
- Abas com `role="tab"`/`aria-selected` e troca por seta esquerda/direita; o QR é montado na primeira
  abertura da aba (nada de gerar código escondido no boot).
- Mesma regra de endereço da página `/acesso`: host público → `location.origin + "/login"`; localhost/IP
  privado → canônico `jacoteca.jaconias.uk`.
- `index.html` passou a carregar `/vendor/qrcode.min.js` antes do `app.js` (o CSP é `script-src 'self'`).

Verificação: aba troca, login mock continua entrando (`/admin/dashboard`), botão segue travado sem RA+senha,
QR decodificado por OpenCV (desktop, escuro, celular 390 px e site público) → `https://jacoteca.jaconias.uk/login`;
celular sem overflow (`scrollWidth == 390`); suíte **84/0**.

### 31.2. Sessão em cookie: o login passa a valer entre abas (01/12/2026)

Reclamação que motivou: ler o QR com o celular abria o site numa aba nova e pedia login outra vez. Causa
não era o QR — o token vivia em `sessionStorage` (`web/api.js`), que é **por aba**; a aba criada pela câmera
nascia vazia. O token durava 24 h, mas a aba nova não o enxergava.

- `server/auth.py`: `get_usuario` aceita header `Bearer` **ou** o cookie `biblio_sessao`
  (`extrair_token`). `gravar_cookie_sessao` grava `HttpOnly` (JS não lê o token), `SameSite=Lax`
  (corta POST de outro site, sem abrir mão do CSRF já coberto pela ausência de CORS) e `Secure`
  automático — `_cookie_seguro` liga Secure quando a borda é HTTPS (`x-forwarded-proto`/`cf-visitor`,
  porque no túnel a origem enxerga `http://127.0.0.1:8123`).
- **Sem `Max-Age`/`Expires` de propósito**: é cookie de sessão. Vale entre abas do mesmo navegador e morre
  quando o navegador fecha — no PC compartilhado da escola ninguém herda a conta do aluno anterior.
- `POST /api/auth/login` grava o cookie; `POST /api/auth/logout` revoga o token (`request.state.token`
  agora pode vir do cookie) e apaga o cookie — as outras abas caem no próximo request (401).
- `web/api.js`: `restaurar()` chama `/api/auth/me` com o cookie quando não há token local e regrava o
  usuário no `sessionStorage`; `salvarSessao` só grava `biblio_token` quando o token existe (antes,
  `setItem(key, null)` virava a string `"null"`, que `logado()` trataria como sessão válida).
- `web/app.js`: boot virou `async` — tenta `API.restaurar()` antes de rotear — e `logado()` passou a
  aceitar usuário sem token local.

Token no header continua funcionando (a suíte usa `Authorization: Bearer`), então nenhuma rota mudou de
contrato. Verificação: seção 20 nova na suíte — **90 passaram, 0 falharam** (`login grava cookie`,
`HttpOnly`/`SameSite=Lax`, sem `Expires`/`Max-Age`, cookie sozinho autentica, logout apaga e invalida);
Playwright local: login na aba 1 → aba 2 nova em `/catalogo` entra direto com `sessionStorage` vazio;
logout na aba 2 → `/api/auth/me` da aba 1 devolve 401. Público: `/` e `/catalogo` sem sessão continuam
caindo em `/login` sem erro de JS.

### 31.3. QR só no PC (01/12/2026)

Decisão do Okai: no celular o QR não faz sentido — é o próprio aparelho que leria o código.

- `web/app.js`: `matchMedia("(max-width:700px), (pointer: coarse)")` marca o cartão com `.only-senha`,
  esconde o seletor inteiro e, se a aba do QR estiver aberta, volta para "RA e senha". O listener de
  `change` cobre redimensionar/rotacionar sem recarregar.
- `pointer: coarse` é o que pega tablet de toque com tela larga (1024 px) — largura sozinha deixaria o QR
  aparecer onde ele também não serve.
- `.foot-link` ("Acesso por QR Code") some na camada `@media (max-width:700px)`, junto com o resto do
  layout de celular: o link leva ao cartaz, que só se imprime no PC.

Verificação (público): 390x844 com toque → seletor oculto, formulário visível, link do rodapé oculto,
`scrollWidth == 390`; desktop 1440 → seletor visível e QR gerando; encolher 1440→390 com a aba do QR
aberta volta para RA e senha, e reabrir 1440 traz o seletor de volta. Suíte **90/0**.

### 31.4. Campo de busca do catálogo sem caixa interna (01/12/2026)

Pedido do Okai: "tira aqueles quadrados que tem no campo de escrever, tipo o de filtro lá no catálogo
que fica um quadrado preto". Não era ícone nem glifo: a camada de tema escuro dava borda e fundo
`rgba(0,0,0,.28)` a **todo** `input`, inclusive ao `.busca-bar input`, que já estava dentro de uma caixa
com borda própria — daí o quadrado/preto dentro do campo.

- `estilo.css`: a regra escura passou a valer só para `.field input`; `.busca-bar input` fica transparente
  e sem borda, e o foco virou `.busca-bar:focus-within` (o halo de foco agora é da caixa inteira, como no
  tema claro).
- Regra geral para não repetir: **quem desenha a caixa é o contêiner OU o input, nunca os dois**. Antes de
  dar `background`/`border` a `input`, veja se ele está dentro de `.busca-bar`, `.field` ou de um wrapper
  com borda.
- `acesso.html` ainda apontava para `estilo.css?v=20261126-mobile6` (o `?v=` do site tinha sido bumpado
  sozinho) — alinhado em `20261201-ui1`.

Verificação: `getComputedStyle` do input em claro, escuro e celular → `background rgba(0,0,0,0)` e
`border-top-width 0px`; captura do campo em 4x confirmando peça única; suíte **90/0**.

### 31.5. Capa do "Romeu e Julieta" (110) na padronização (01/12/2026)

Sintoma relatado: livro cadastrado pela extração de foto ficou "só um negócio verde" no catálogo.

Causa: o cadastro gravou `capa_url` = **URL externa** do Open Library
(`https://covers.openlibrary.org/b/id/12370915-L.jpg?default=false`). Essa URL responde 302 para
`ia600100.us.archive.org`, que **não está** no `img-src` da CSP — a imagem é bloqueada e o cartão cai no
`coverHtml()` sintético, pintado com `livros.cor` (nesse livro, `#1d5c46`, verde). Não era capa faltando:
era capa externa barrada.

- Corrigido com o gerador do acervo: `./venv/bin/python tools/capas_digitais.py --ids 110 --aplicar`
  → `web/capas/digital-110.jpg` (600x900) e `capa_url = capas/digital-110.jpg`. Backup do banco antes em
  `backups/biblioteca-20261201-090151-antes-capa-110.db`; valor antigo em `tools/capa-110-antes.json`.
- Regra: **capa do acervo é arquivo local** (`capas/…`). URL externa só funciona se o host estiver no
  `img-src` e não redirecionar para fora dele — o Open Library sempre redireciona para o archive.org.
- Conferido: `/livro/110` e o card do catálogo carregam `capas/digital-110.jpg` com `naturalWidth 600`;
  `https://jacoteca.jaconias.uk/capas/digital-110.jpg` responde 200.

Pendência de fluxo (decisão do Okai): o cadastro por foto/ISBN continua aceitando URL externa — para não
repetir, ou o servidor baixa a capa para `web/capas/` no cadastro, ou o cadastro recusa URL externa e pede
upload/geração.

## 32. PWA: o site instalável no celular (01/12/2026)

O site agora é instalável (PWA), o que resolve "aplicativo" sem loja e sem APK: ícone na tela inicial,
abertura em tela cheia e tela própria de "sem conexão".

**Arquivos**
- `web/manifest.webmanifest`: nome "Jacoteca · Biblioteca Escolar", `short_name` "Jacoteca",
  `start_url` `/login`, `scope` `/`, `display` standalone, cores do tema, ícones 192/512 e um **maskable**
  (`icone-maskable-512.png`, gerado a partir do `icone-512.png`: fundo azul cheio + arte a 78%, dentro da
  zona segura de 80%) e atalhos para Catálogo e Meus empréstimos.
- `web/service-worker.js` (servido em **`/service-worker`**, sem extensão — ver armadilha abaixo):
  precache da casca (`offline.html`, tema, manifest, ícones), navegação **rede-primeiro** com queda para
  `offline.html`, assets em **stale-while-revalidate** e **`/api/*` nunca entra no cache** (resposta
  autenticada em cache vaza dado de aluno entre sessões).
- `web/offline.html`: página de "sem conexão" autocontida (CSS inline; `onclick` inline não serve porque o
  CSP é `script-src 'self'`).
- `web/pwa.js`: registra o SW. Arquivo separado pelo mesmo motivo (nada de script inline).
- `server/main.py`: rotas `/manifest.webmanifest` e `/service-worker` com `media_type`, `no-cache` e
  `Service-Worker-Allowed: /`; CSP ganhou `worker-src 'self'` e `manifest-src 'self'`.

**Duas armadilhas que custaram tempo**
1. **Cloudflare ignora o `no-cache` de `.js`**: `/sw.js` saía com `cache-control: max-age=14400` e
   `cf-cache-status: MISS` na borda — app instalado ficaria preso na versão velha até 4 h. Caminho **sem
   extensão** entra como `DYNAMIC` e o `no-cache` da origem chega ao navegador; por isso o worker mora em
   `/service-worker`. (Alternativa seria uma Cache Rule na Cloudflare — desnecessária.)
2. **Rotas do SPA precisam de `no-cache`**: `/catalogo` é o `index.html` servido pelo catch-all. Sem
   `no-cache`, offline o navegador servia a casca do cache HTTP, o service worker nem era chamado e a tela
   de "sem conexão" não aparecia. O middleware agora marca `no-cache` em caminho sem extensão (rotas SPA).

**Verificação** (01/12/2026, público): SW `activated` com escopo `/` em `https://jacoteca.jaconias.uk`;
`Page.getAppManifest` sem erros e `Page.getInstallabilityErrors` **vazio** (o Chrome oferece instalar);
offline em `/catalogo` cai em "Sem conexão · Jacoteca"; voltando a rede, o site abre normal; cache
`jacoteca-v1` com 14 itens e **zero** entradas `/api/`. Suíte: **100 passaram, 0 falharam** (seção 21 nova).

**Como instalar**: Android/Chrome → menu ⋮ → "Instalar aplicativo" (ou o aviso que aparece sozinho).
iPhone → Safari → Compartilhar → "Adicionar à Tela de Início" (o iOS não usa o manifest para ícone, usa o
`apple-touch-icon`). Atualização é automática: o shell vem da rede e os assets trocam pelo `?v=`.

**Se for gerar APK depois**: TWA (Bubblewrap/PWABuilder) em cima deste mesmo PWA, exigindo
`/.well-known/assetlinks.json` com o SHA-256 da chave de assinatura e uma rota no FastAPI para servi-lo.

### 32.1. APK do app Android (TWA) e links de download (01/12/2026)

Okai pediu o APK disponível na tela de login e no site logado. Sem loja: o APK é um **TWA**
(Trusted Web Activity) do mesmo PWA, gerado com **Bubblewrap** (Google).

**Build (fica fora do repositório: `~/jacoteca_twa`)**
- SDK/JDK que o Bubblewrap usa: `/home/vh450/android-sdk` e `/home/vh450/jdk17` (já configurados em
  `~/.bubblewrap/config.json`).
- `bubblewrap init --manifest https://jacoteca.jaconias.uk/manifest.webmanifest` → projeto em `~/jacoteca_twa`.
- Ajustes no `twa-manifest.json`: `enableNotifications:false`, `navigationColor` azul, `minSdkVersion: 24`
  (o `androidbrowserhelper 2.8` recusa 21).
- Keystore: `~/.config/jacoteca/jacoteca.keystore` (alias `jacoteca`, 600); a senha fica em
  `~/.config/jacoteca/keystore-senha.txt` (600). **Sem esse keystore não há atualização do app** — é ele que
  assina.
- Build por linha de comando (o `bubblewrap build` interativo quebra quando se tenta passar senha por pipe):
  ```bash
  cd ~/jacoteca_twa && export ANDROID_HOME=/home/vh450/android-sdk
  ./gradlew assembleRelease -Pandroid.injected.signing.store.file=$HOME/.config/jacoteca/jacoteca.keystore \
    -Pandroid.injected.signing.store.password=... -Pandroid.injected.signing.key.alias=jacoteca \
    -Pandroid.injected.signing.key.password=...
  ```
  Saída: `app/build/outputs/apk/release/app-release.apk` (~1,0 MB). `local.properties` com `sdk.dir` é
  obrigatório.

**Servido pelo próprio site**
- `mvp/downloads/jacoteca-1.0.0.apk` (gitignored) → rota `/download/jacoteca.apk`
  (`application/vnd.android.package-archive`, `Content-Disposition: attachment`, `no-cache`).
- `mvp/android/assetlinks.json` → rota `/.well-known/assetlinks.json` com o SHA-256 da chave de assinatura.
  **Sem esse arquivo o TWA abre com a barra do Chrome em cima.**

**UI**: convite `.login-app` abaixo do cartão de login e link `Baixar app` no cabeçalho (só logado),
os dois apontando para `/download/jacoteca.apk`.

**Identificação do pacote**: `uk.jaconias.jacoteca.twa`, versionName/Code `2`, minSdk 24, target 36,
assinado por `CN=Jacoteca Biblioteca, OU=Biblioteca Escolar, O=Jacoteca, C=BR`
(SHA-256 `B3:4B:17:67:40:AE:74:DC:F8:68:A2:AB:F7:67:A0:55:50:12:E4:C4:3B:B6:CF:A0:71:A7:93:B2:56:D4:9E:A7`).

**Verificação (01/12/2026)**: `apksigner verify` OK; APK público com hash igual ao local
(`60b83691759d…`) e tipo `application/vnd.android.package-archive`; assetlinks com 200 JSON;
a **API de Digital Asset Links do Google** (`statements:list?source.web.site=https://jacoteca.jaconias.uk`)
devolve o pacote e o fingerprint — prova de que o app abre em tela cheia. Suíte: **108/0** (seção 22).

**Ao publicar versão nova**: suba `appVersionCode`/`appVersionName` no `twa-manifest.json`, gere o APK,
troque o arquivo em `mvp/downloads/` (e o nome na constante `APK_ATUAL`) e **mude a URL** ou purgue a
Cloudflare — `.apk` é cacheado por extensão.

### 32.2. Dentro do app não se oferece o APK (01/12/2026)

Sintoma: quem abria o site **de dentro do app instalado** (TWA) continuava vendo "Baixar app" no cabeçalho
e o convite do APK na tela de login — oferta inútil para quem já instalou.

- `web/tema.js` (carregado no `<head>`, antes do body, então sem piscar): detecta
  `matchMedia("(display-mode: standalone)")` ou `navigator.standalone` (iOS antigo) e põe a classe
  `app-instalado` no `<html>`.
- `web/estilo.css`: esconde `.login-app` e `.header-user .app-link` por
  `@media (display-mode: standalone)` **e** por `.app-instalado` — o media query é a via nativa, a classe
  cobre iOS que não responde ao media query e serve de gancho para teste.
- Nada a ver com o APK publicado: o TWA carrega o site ao vivo, então a correção vale para apps já instalados.

Verificação: Playwright com `matchMedia` interceptado (só as consultas de `display-mode` devolvem
`standalone`) → classe presente e os dois elementos invisíveis; em navegador normal, ambos visíveis.
Conferido também no site público. Suíte: **108/0**.

## 33. LGPD: verificação, minimização e página pública (01/12/2026)

Pedido: "faz verificações de LGPD no jacoteca, deixa as definições salvas disponíveis na página de login
e na página home". A auditoria completa (inventário, terceiros, riscos, pendências e mapa por artigo)
está em **`LGPD.md`**, na raiz do projeto. Aqui fica o que mudou no código.

**Dado pessoal: senha nunca mais no banco**
- `alunos.senha_hash` deixou de existir como dado: o seed não grava hash e `db.purgar_senhas()` roda no
  start, zerando qualquer hash antigo (o kit do pendrive trazia 3).
- O modo mock (`SED_ENABLED=false`) confere RA+senha contra `db.SENHAS_MOCK`, em memória, com
  `secrets.compare_digest`. O hash antigo usava **sal fixo** (`biblio-salt-mvp`), inútil contra rainbow
  table.
- `sed_client._validar_sed` (produção) grava só `ra`, `nome`, `turma`: CPF, e-mail e nascimento vinham da
  SED e não eram usados em nenhuma tela — art. 6º, III. `tools/lgpd_minimizar.py` apaga o que já estava
  gravado (simula por padrão; `--aplicar` faz backup `.db` em `backups/` antes).

**Página pública `/privacidade`**
- `web/privacidade.html` + `.css` + `.js`, rota explícita antes do catch-all (como `/acesso`), `/termos`
  → `307 /privacidade#termos`. Dez seções: quem trata, o que guarda (tabela campo × finalidade), o que
  **não** guarda, base legal, definições salvas no navegador (com botão que apaga), terceiros, retenção,
  direitos do art. 18, segurança/incidente e termos de uso.
- Links: nota `.login-privacy` dentro do cartão de entrada e `foot-link foot-lgpd` no rodapé (visível
  também no celular; o `@media` esconde só os outros `.foot-link`).
- **Armadilha**: o handler global de cliques do `app.js` transforma todo `<a href="/...">` em rota do SPA
  (`pushState`). Link para página servida pelo servidor precisa de **`data-recarga`**, senão vira rota
  desconhecida e volta para `/login` — foi o que aconteceu com `/privacidade` e com o `/acesso` do rodapé.

**Fontes sem Google**
- `web/fontes/` + `web/fontes.css` (mesmos woff2 de `apresentacao/fonts/`), `<link>` do Google Fonts
  removido do `index.html` e do `acesso.html`, e a CSP perdeu `fonts.googleapis.com` / `fonts.gstatic.com`
  (`font-src 'self'`). Motivo: carregar fonte de terceiro manda o IP de cada visitante para o Google.
- Prova: Playwright na home e na privacidade públicas → **zero** requisição fora do domínio (fora as do
  Turnstile, que existem por causa do anti-bot).

**Verificação**: suíte em instância descartável **108 passaram, 0 falharam**; no público `/privacidade`
200 (título, 10 seções), link visível no login e no rodapé, 390 px sem overflow, tema claro e escuro.
`/biblioteca.db`, `/server/db.py`, `/.env` → 404; `/api/*` sem sessão → 401.

### 32.3. Barra do sistema e APK 1.1.0 (01/12/2026)

Queixa: no app, a barra de status do Android ficava azul mesmo com o site no tema escuro.

- **Regra certa (definida pelo Okai)**: a barra do sistema segue a cor do **elemento que está no limite
  de cima da tela** — na tela de login é a faixa superior: cobalto `#2d3ce8` no claro e limão `#c9ed58` no
  escuro. Rolando a página, passa a valer o que estiver ali (cabeçalho/papel).
- **APK (1.2.0, versionCode 4)**: `themeColorDark` estava no default `#000000`; foi para `#C9ED58` (faixa do
  escuro) e `themeColor` segue `#2D3CE8`. Conferido no APK: `colorPrimary #ff2d3ce8`, `colorPrimaryDark
  #ffc9ed58`.
- **Site**: `tema.js` calcula a cor com `elementFromPoint(x, 1)`, sobe até achar um `background-color`
  opaco, converte para hex e escreve na `meta theme-color`; repinta em load, toggle, scroll, resize e
  orientationchange (agendado por `requestAnimationFrame`).
- **Download versionado**: `/download/jacoteca.apk` virou **302** para `/download/jacoteca-<versão>.apk`
  (cache `immutable`). O link da UI continua estável e a Cloudflare não serve APK velho por causa da
  extensão (302 sai como `BYPASS`). Rota `/download/{arquivo}` valida extensão `.apk` e impede path
  traversal.
- **Limite conhecido**: o TWA desenha a barra de status a partir da configuração Android/Chrome do app —
  ele não lê a `meta theme-color` em tempo real. Com o APK 1.1.0 a barra escura entra quando o aparelho
  está em modo escuro; se alguém alternar o tema só dentro do site (sistema claro), a barra nativa pode
  continuar clara. Só um app WebView (Capacitor) resolveria isso ao vivo.

Verificação: local e público → `meta theme-color` alterna `#2d3ce8` ⇄ `#151a29`; APK público 302 →
`jacoteca-1.2.0.apk` com `application/vnd.android.package-archive` e sha256 `2f528e23c3c7…` igual ao local;
suíte **108/0**.

## 34. Professores entram com RG (02/12/2026)

Pedido do Okai: "permite a entrada de professores também — na SED a entrada deles é via RG; muda
automaticamente na UI quando detectar RA e RG".

**Como a SED identifica cada um** (Portal de Atendimento, artigo SED-01439): aluno → `"<RA>sp"`;
servidor/professor → `"rg<RG>sp"` (RG 12.345.678-9 → `rg123456789sp`). Medido em 02/12/2026 contra o
`LoginCompletoToken` com credencial falsa: `rg123456789sp`, `RG123456789SP`, `rg12.345.678-9sp` e
`rg123456789` devolvem **401 de credencial** ("Usuário ou senha incorretos"), não recusa de formato —
ou seja, a MESMA rota valida aluno e professor, e é o prefixo `rg` que muda o usuário enviado.

- `sed_client`: `chave_aluno()` preserva o prefixo (`rg112233445sp` é chave distinta de `112233445sp`);
  `_candidatos()` devolve `[<RA>sp, rg<RG>sp]` quando a pessoa digita só números (aluno ou professor sem
  prefixo) e tenta o segundo **apenas em 401** — 403 (conta recusada pela SED) e 429/erro não repetem.
- Professor não tem matrícula: `_validar_sed()` não chama a declaração de matrícula e grava `turma = ""`.
- `alunos.tipo` (`'aluno'` padrão / `'professor'`) nasce na migração; vai para a sessão (`/api/auth/me`),
  para o login e para `aluno_tipo` em todo empréstimo (as 7 consultas que já traziam `aluno_turma`).
- UI: **um campo só**. Ao digitar `rg…` a tela troca sozinha — rótulo "RG do professor", título do cartão
  "Acesso do professor", exemplo e dica mudam; ao apagar, volta para "RA do aluno". Cabeçalho mostra
  `RG 112233445 · Professor` com etiqueta **Prof.** (verde-água, distinta das séries); listas do
  bibliotecário usam a mesma etiqueta; "Consultar aluno" e "Adicionar admin" aceitam RA ou RG.
- Modo mock ganhou um professor de teste: **`rg112233445` / `prof123`** (Helena Prado, `tipo='professor'`).
- LGPD: a página de privacidade diz que o RG entra no lugar do RA e que o vínculo (aluno/professor) é
  guardado — é o único campo novo no banco. Continua sem CPF, e-mail, nascimento e sem senha.
- Prova: suíte **113/0** (5 asserções novas de professor) em banco descartável e, no mock, login com
  `rg112233445`, `RG 112.233.445` e `112233445` caindo todos em `rg112233445sp`; Playwright 1440 e 390 px,
  claro/escuro, sem estouro (`scrollWidth == 390`).
- **Pendência**: falta um login real de professor — nenhuma credencial de servidor foi testada contra a
  SED (só o formato). Se a SED devolver 403 para servidor, a mensagem já mostra o motivo real.

## 35. Revisão de UI e regras de entrada (03/12/2026)

Merge da branch `ajustes-20261202` (copy isolada em `~/jacoteca_ajustes`), convivendo com o
`app-celular.css/js` do outro agente. Resumo (detalhes em `AJUSTES-20261202.md`):

- **Login sem rolagem no PC** e sem esconder nada em 100% de zoom: limite em `vh` (não em `%`) e
  densidade decidida por medição no `app.js` (`dens-1/2/3`), não por media query de altura.
- **Faixa de katakana** com recorte em escadinha por célula (nada de `clip-path` diagonal), presa
  dentro da janela, hover em cada ideograma (pointer-events só na letra).
- **Admin entra no catálogo** e ganha o botão "Painel da biblioteca" com contador da fila.
- **Painel em seções** com atalhos laterais fixos (chips no celular).
- **Cabeçalho com nome + função**; RA/RG e série no tooltip.
- **APK só no celular**; conteúdo até 1440 px.
- **Escola do aluno**: a matrícula passou a ler `escola` e recusa quem não é da Jacônias
  (`ESCOLA_DA_BIBLIOTECA`, hardcoded; fail-open quando a SED não informa).
- **Cloudflare**: `security_level` medium → low e `browser_check` off (o WAF de assinatura, o DDoS e
  o Turnstile continuam); o app ganhou "Tentar de novo" quando o widget não carrega.
- Verificação: suíte **113/0**, Playwright em 1366×768 / 1280×720 / 1440×900 / 390 px, hashes do que
  está no ar iguais aos locais (`app.js?v=20261203-app1`).
