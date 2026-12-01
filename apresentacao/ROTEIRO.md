# Roteiro da apresentação — Jacoteca

**Público:** 5 pessoas. 3 programam bem, 2 não.
**Formato:** duas partes, dois arquivos. `1-plataforma.html` (13 slides) e `2-codigo.html` (16 slides).
**Tempo alvo:** parte 1 = 8–10 min · parte 2 = 15–18 min · perguntas no fim.

No ar em **https://jacoteca.jaconias.uk/apresentacao/** (ou abre `index.html` local). Escolhe a parte. Navegação: `→` avança, `←` volta, `f` tela cheia, `p` gera PDF.
**Clique numa foto para ampliar** (Esc fecha) — bom para os prints do VSCode e para as telas do site quando a banca pedir detalhe.

---

## Parte 1 — A plataforma (para todos)

**1. Capa**
"Esse é o Jacoteca: a biblioteca da escola, online. São duas partes — primeiro o que ele faz, depois como ele é feito."

**2. O problema**
Quatro dores concretas: fila no recreio, ficha de papel que some, acervo que o aluno não vê, nenhum número no fim do mês.
Frase de fecho: "nada disso é falha de pessoa, é falta de ferramenta".

**3. A ideia em quatro passos**
O caminho em quatro passos. Se alguém perguntar "mas o livro sai da estante sozinho?" — não: o sistema reserva, o balcão entrega.

**4. O login**
Ponto principal: **não existe cadastro**. RA + senha da SED, e a turma vem sozinha da matrícula.
Para os não técnicos: "é a mesma chave do portal do aluno".

**5. Catálogo**
A vitrine. Busca, capa, disponibilidade ao vivo, prateleiras (mais alugados, melhores avaliados, novidades).

**6. Ficha do livro**
O aluno decide com sinopse e quantidade de exemplares na mão. Botão só aparece se tem exemplar.

**7. Os quatro estados do empréstimo**
O slide mais importante da parte 1: solicitado → pronto → ativo → devolvido, com os três cartões de regra (expira sozinho, limites 2/3, cancelar).
Se perguntarem de multa: "não existe por decisão, está na lista do que falta".

**8. Os dois lados**
Aluno e balcão veem o mesmo dado. Isso mata a pergunta repetida no corredor.

**9. As perguntas do dia**
Contadores + fila do dia + mais alugados + relatório. "Deixa de ser 'acho que saiu bastante'."

**10. Cadastro com foto da capa**
Foto da capa ou ISBN, e conferência humana. Nada é salvo sem alguém confirmar.

**11. Celular e tema escuro**
Sem app para instalar. Se alguém perguntar de aplicativo: "site abre em qualquer coisa, app depende de loja e de espaço no celular".

**12. Dados e segurança**
Quatro cartões. A frase que fecha: "o site é portaria, não cofre de senhas".

**13. O que está pronto e o que falta**
Duas colunas: pronto e no ar (com o endereço `jacoteca.jaconias.uk`) vs. o que ainda é decisão da escola.
Renovação, recado do bibliotecário, avaliação com estrelas e o contador "2 de 3" **entraram** nesta rodada — se alguém da banca perguntar pela lista do pré-TCC, esses quatro estão prontos.
Feche pedindo a tarefa de cada um: 3 técnicos olham o código com você; 2 não técnicos dizem se a tela faz sentido.

---

## Parte 2 — Por dentro do código (para os 3 técnicos, com faixa para os outros 2)

Regra combinada no slide 2: **cada slide tem a faixa "Em português"** — quem não programa lê só ela.

**2.** Combinado de leitura.
**3.** Stack: FastAPI, SQLite, HTML/CSS/JS puro, Cloudflare Tunnel. Sem novidade exótica.
**4.** Mapa: print real do VSCode + tabela de arquivos e linhas.
**5.** Decisões: sem build, sem node_modules, e o preço (app.js grande).
**6.** 28 rotas em 5 grupos — quem pode cada uma.
**7.** Login no código: token opaco, hash SHA-256, 24h, rate limit por RA+IP (e o detalhe do `CF-Connecting-IP`).
**8.** SED: site pergunta, SED responde; espelho do aluno; mock vs. real.
**9.** Banco: 6 tabelas e as chaves estrangeiras.
**10.** `BEGIN IMMEDIATE`: o slide que mostra por que dois cliques não furam o estoque.
**11.** Front: uma função por pedaço de tela, `api.js` centralizando fetch.
**12.** 75 verificações — inclui as tentativas de burlar (403, 400, 429), renovação, recado e avaliação.
**13.** Prints do VSCode (prova de que o código é o que está no editor).
**14.** Deploy: dois serviços systemd, túnel, `Restart=always`, Linger.
**15.** Números medidos.
**16.** Dívidas honestas + o que faria na próxima semana. Termine aqui: é o slide que dá credibilidade ao resto.

---

## Perguntas que provavelmente vão aparecer

- **"E se a SED cair?"** — o login falha com mensagem clara; o resto do site (catálogo) continua. Não há fila offline.
- **"Dá para dez escolas?"** — o banco é SQLite, um escritor. Para dez, troca para Postgres; a camada `db.py` é o único lugar que fala SQL.
- **"Quem tem acesso ao banco?"** — fica na máquina da escola; nome/CPF/e-mail nunca vão para o repositório (que é público).
- **"Por que não React?"** — decisão do slide 5: menos peça móvel, nada para compilar. O custo é o `app.js` monolítico, listado nas dívidas.
- **"Quanto custa rodar?"** — domínio (`jaconias.uk`) + túnel da Cloudflare + a máquina. Sem banco pago, sem serviço de fila.
- **"E se o site cair?"** — um pendrive com o site, o banco e o token do túnel: liga em qualquer PC e volta no mesmo endereço.

## Se pedirem para ver código ao vivo

```bash
cd ~/biblioteca_escolar/mvp && ./run.sh          # http://127.0.0.1:8123
# testes, contra uma base descartável:
BIBLIO_DB=/tmp/demo.db PORTA=8299 ./venv/bin/python server/main.py &
TEST_BASE=http://127.0.0.1:8299 BIBLIO_DB=/tmp/demo.db ./venv/bin/python tests/test_api.py
```

Nunca rode a suíte contra a base de produção: ela cria, empresta e apaga livro de teste.
