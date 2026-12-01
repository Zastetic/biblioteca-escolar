# Verificação de LGPD — Jacoteca (01/12/2026)

Auditoria feita no código, no banco vivo e no site público. Cada item abaixo tem o comando ou o
arquivo que o comprova; nada foi concluído "de cabeça".

- Base auditada: `~/biblioteca_escolar/mvp` (FastAPI + HTML/CSS/JS), banco `mvp/biblioteca.db`.
- Site no ar: `https://jacoteca.jaconias.uk` (`library.autoava.us` ainda responde).
- Documento para o público derivado daqui: `mvp/web/privacidade.html` (rota `/privacidade`).

---

## 1. Inventário: o que o sistema guarda de dado pessoal

| Onde | Campo | Finalidade real no produto | Verificação |
|---|---|---|---|
| `alunos` | `ra` (chave canônica `<ra>sp`) | login, empréstimo, histórico | usado em `auth.py`, `main.py` |
| `alunos` | `nome` | identificar o leitor no balcão e nas listas | `_emprestimo_dict`, admin |
| `alunos` | `turma` | agrupar por turma/turno, etiqueta de série | `serieBadge()` no front |
| `alunos` | `cpf`, `email`, `nascimento` | **nenhuma** — a SED devolve, o site não usa | `grep -rn "cpf\|email\|nascimento" server/ web/` só achava a escrita |
| `alunos` | `senha_hash` | **nenhuma** — modo mock antigo | só `sed_client._validar_mock` lia |
| `emprestimos` | livro, datas, status, renovação, `feedback` | controle do acervo e recado do bibliotecário | `_emprestimo_dict` |
| `avaliacoes` | nota 1–5 + comentário | prateleira de livros avaliados | `POST /api/livros/{id}/avaliacao` |
| `sessoes` | `token_hash` (SHA-256), RA, expiração | manter o login 24 h entre abas | `auth.gerar_token` — token cru nunca é gravado |
| `configuracoes` | prazos e limites | regra de empréstimo | `get_config` |
| log do servidor | RA + código HTTP na recusa de login | separar "SED recusou" de "site quebrou" | `sed_client.py` (`log.warning`, nunca a senha) |

Não existe tabela de cadastro, senha, endereço, telefone, foto, geolocalização, dado de saúde nem
perfil público. Não há busca por CPF/e-mail em nenhuma rota.

## 2. Superfície de exposição (site público)

```
/biblioteca.db     404      /server/db.py   404      /.env   404
/backups/          200 → é o index.html do SPA, não listagem de diretório
/api/admin/*       401 (sem sessão)     /api/catalogo  401     /api/livros  401
```

- `git ls-files` e `git rev-list --all --objects` filtrando `.db`, `.env`, `.log`, `backups/`:
  **0 ocorrências** — o repositório público não carrega base nem segredo.

## 3. Terceiros que recebem algo

| Serviço | Recebe | Momento | Observação |
|---|---|---|---|
| SED-SP (`sedintegracoes.educacao.sp.gov.br`) | RA + senha, IP | login | validação obrigatória; sem ela não existe login |
| Cloudflare (túnel + Turnstile) | IP, headers, resposta do desafio | toda visita / login | HTTPS e anti-bot; IP de aluno aparece no `CF-Connecting-IP` |
| Open Library / Google Books | título/ISBN buscado | busca de capa/nota | nunca dado de aluno |
| Google Fonts (**até hoje**) | IP de todo visitante | carregamento da página | **removido nesta auditoria** |
| Cloudflare Web Analytics | beacon injetado pela borda | toda visita | **bloqueado pelo CSP** (erro de console); decisão em aberto |

## 4. Achados e o que foi feito

| # | Achado | Risco | Ação em 01/12/2026 |
|---|---|---|---|
| 1 | `alunos.senha_hash`: hash PBKDF2 com **sal fixo** (`biblio-salt-mvp`) no banco, que é copiado para backup e pendrive | Alto (senha reusada em outros sites) | **Eliminado.** O modo mock confere a senha contra `db.SENHAS_MOCK` (memória). `db.purgar_senhas()` roda no start; 3 linhas foram zeradas |
| 2 | `cpf` gravado em 9 alunos, `email` em 8 — sem nenhuma finalidade no produto | Alto (CPF = fraude/identidade) | **Parou de ser gravado** (`sed_client._validar_sed`) e os valores existentes foram apagados por `tools/lgpd_minimizar.py --aplicar` (backup antes: `mvp/backups/biblioteca-20261201-093037-antes-lgpd.db`) |
| 3 | Nenhuma política de privacidade nem termos; o site não dizia o que guarda | Alto (art. 9º/18) | Página `/privacidade` (10 seções, PT-BR), link no cartão de login, no rodapé de todas as telas e `/termos` → `#termos` |
| 4 | Google Fonts: IP de cada visitante para o Google, transferência internacional sem base declarada | Médio | Fontes self-hosted (`web/fontes/`, `web/fontes.css`), CSP sem `fonts.googleapis.com`/`fonts.gstatic.com`. Provado: 0 requisição externa ao abrir login/privacidade |
| 5 | Links `/acesso` e `/privacidade` no front eram capturados pelo roteador do SPA e voltavam para o login | Médio (link morto) | `data-recarga` no handler de clique do `app.js` |
| 6 | `alunos` do seed (`123456789/admin123`) existiam na base de produção com senha em banco | Médio | Senha fora do banco; a linha continua existindo só como nome/turma |

Prova dos itens 1 e 2:

```
$ ./venv/bin/python tools/lgpd_minimizar.py
  cpf 9 · email 8 · nascimento 0 · senha_hash 3
$ ./venv/bin/python tools/lgpd_minimizar.py --aplicar
  depois: cpf 0 · email 0 · nascimento 0 · senha_hash 0
```

## 5. Base legal aplicada

- **Empréstimo** (RA, nome, turma, histórico): art. 7º, V — execução de procedimento do serviço que a
  escola presta. Sem esses três campos não há entrega nem cobrança de devolução.
- **Segurança** (rate limit, log de recusa): art. 7º, IX — legítimo interesse, com dado mínimo (RA +
  código HTTP, sem senha, sem corpo de requisição).
- **Prestação de contas à SED**: art. 7º, II.
- **Menor de idade**: art. 14 — uso escolar, sem cadastro aberto, sem perfil público, sem publicidade;
  a página explica que o pedido pode ser feito pelo responsável.

## 6. Pendências (dependem de decisão do Okai / da escola)

1. **Canal do encarregado (DPO)**: a política hoje manda o titular ao balcão da biblioteca. Falta um
   e-mail institucional real (MX + entrega testada) para publicar. Não publicar endereço que não recebe.
2. **Termos com identificação do fornecedor** (CNPJ/CPF e endereço, CDC art. 33) e **contrato/termo de
   uso com a escola** definindo quem é controlador: hoje o site é operado por você, mas o dado é da
   escola. Isso é conversa institucional, não código.
3. **Cloudflare Web Analytics / Rocket Loader**: o beacon `static.cloudflareinsights.com` é injetado
   pela borda e **bloqueado** pelo CSP (erro no console de todo visitante). Decidir: desligar o Web
   Analytics no painel (recomendado — analytics não é necessário e é terceiro) ou liberar no CSP
   (pior para LGPD). Enquanto está bloqueado, **nenhum dado sai**, só suja o console.
4. **Backups antigos**: os backups diários anteriores a hoje (`mvp/backups/biblioteca-20261129...`,
   `...20261130...`, `...20261201_0515...`) ainda contêm CPF/e-mail. São retenção legítima de backup,
   mas precisam de prazo de descarte escrito (sugestão: 30 dias) — ou apagar os que já passaram.
5. **Kit do pendrive**: `D:\jacoteca_pendrive` teve a base limpa (`dados/biblioteca.db`, backup em
   `dados/backups/`), mas o **código** lá é o snapshot de 25/11 — ainda grava CPF e usa hash de senha.
   Regenerar com o `rsync` do `LEIA-ME.md` §5 quando for atualizar o kit.
6. **Multa por atraso e reserva de livro**: seguem fora de escopo (decisão de produto), mas se
   entrarem, precisam de base legal e transparência na mesma página.
7. **Retenção escrita**: a política diz "enquanto o vínculo durar"; falta a rotina que apaga aluno
   desligado (hoje nada apaga). Sugestão: `tools/lgpd_esquecer_aluno.py --ra ... --aplicar`.

## 7. Mapa rápido LGPD → onde está

| Artigo | Exigência | Onde foi atendida |
|---|---|---|
| art. 6º, III | minimização | campos sem uso não são mais gravados; CPF/e-mail/senha eliminados |
| art. 9º | informação clara | `/privacidade`, seções 02–06 |
| art. 14 | menor de idade | seção 04 da página + uso estritamente escolar |
| art. 18 | direitos do titular | seção 08, com prazo de 15 dias e caminho de reclamação na ANPD |
| art. 46 | segurança | HTTPS, token com hash, cookie HttpOnly/SameSite, rate limit, CSP |
| art. 48 | incidente | seção 09, com prazo da Res. CD/ANPD 15/2024 |

> Este documento é técnico, não é parecer jurídico. Para termos com menor de idade e definição de
> controlador, 1–2 h de consulta em direito digital resolve o que documento nenhum resolve.
