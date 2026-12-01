# Ilustrações do banco de dados — Jacoteca

8 PNGs (2800 px de largura, @2x) com a identidade Campus Pop do site. **Nenhum dado real de aluno**:
todo valor de exemplo é fictício (RA truncado, nomes inventados, títulos inventados).

- `00-diagrama-banco.png` — modelo relacional das 7 tabelas (PK/FK, cardinalidade, "como ler").
- `01-alunos.png` … `07-configuracoes.png` — um card por tabela: colunas com tipo e flags (PK/FK/NN/DF/CK),
  amostra fictícia, como a API devolve em JSON, relações e a regra que importa.

- `08-codigo-schema-1.png` … `10-codigo-schema-3.png` — print ilustrativa de editor (VS Code Dark+)
  com o SQL de criação das tabelas em 3 quadros (linhas 1–23, 24–46, 47–68 do arquivo).

## Conferir fidelidade (`conferir.py`)

```bash
/home/vh450/gov_cert_login/venv/bin/python conferir.py    # exit 0 = tudo fiel
```

Duas provas por execução: (1) compara cada card com o banco de verdade — ordem das colunas, tipo, PK, FK,
NN, DF, CHECK e índices; (2) sobe uma instância descartável (cópia do banco, modo mock, porta 8126) e
confere se as chaves do bloco JSON existem na resposta real da rota citada no card. Sai 1 e lista as
divergências.

Regras que a conferência descobriu e que o card precisa respeitar: `disponiveis` cai na **solicitação**
(não na retirada) e volta no cancelamento, devolução ou expiração; `atrasado` **não é gravado** em
`emprestimos.status` (o servidor calcula por `data_prevista`); as chaves de `configuracoes` são
`prazo_emprestimo_dias`, `limite_livros_por_aluno`, `prazo_preparacao_dias`,
`limite_solicitacoes_pendentes`, `max_renovacoes`; `sessoes` não tem rota pública.

## Print de código (`gerar-codigo.py`)

Não é captura de tela: é um mockup em HTML que imita o VS Code (barra de título, abas, gutter, minimapa
com slider, barra de status) e destaca o SQL com as cores do tema Dark+. O código é **lido do arquivo
real** `mvp/server/db.py` (bloco `SCHEMA`), então nunca fica desatualizado; a aba se chama `schema.sql`
porque ali o SQL aparece com highlight de SQL — dentro do `db.py` o VS Code pintaria tudo como string.

```bash
cd ~/biblioteca_escolar/bd-ilustracoes
/home/vh450/gov_cert_login/venv/bin/python gerar-codigo.py
```

Fonte dos quadros: Cascadia Mono em `fonts/` (baixada do release oficial da Microsoft; não é fonte de
sistema no WSL). Sem ela o `fc-match` cai em DejaVu e o print perde a cara de VS Code.

## Regenerar

```bash
cd ~/biblioteca_escolar/bd-ilustracoes
/home/vh450/gov_cert_login/venv/bin/python gerar.py
```

O venv do `mvp` não tem Playwright; use o de `gov_cert_login`. Fontes vêm de
`../apresentacao/fonts/*.woff2` (Space Grotesk + DM Sans), então os cards ficam idênticos ao site.

## Mexeu no banco?

O schema em `gerar.py` é escrito à mão (lista `TABELAS`) para dar legibilidade ao card — não é lido do
`biblioteca.db`. Ao adicionar coluna no `mvp/server/db.py`, atualize também:

1. a lista `colunas` da tabela aqui;
2. a lista `VIS` (colunas visíveis) do diagrama, se a coluna for estrutural;
3. a altura dos nós do diagrama é calculada por `HDR + 26*n`, então nada precisa ser ajustado na mão.

Conferir o schema real:

```bash
cd ~/biblioteca_escolar/mvp && ./venv/bin/python -c "
import sqlite3;c=sqlite3.connect('biblioteca.db')
print(c.execute(\"select sql from sqlite_master where name='emprestimos'\").fetchone()[0])"
```
