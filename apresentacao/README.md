# Apresentação — Jacoteca

Duas partes, dois públicos.

**No ar:** https://jacoteca.jaconias.uk/apresentacao/ (servido pelo próprio site, pasta montada em `/apresentacao`).
**Local:** abre `index.html` no navegador.

| arquivo | o que é |
|---|---|
| `index.html` | menu com as duas partes |
| `1-plataforma.html` | 13 slides, sem código — para as 5 pessoas |
| `2-codigo.html` | 16 slides com código — para os 3 que programam, com faixa "Em português" nos slides |
| `ROTEIRO.md` | o que falar em cada slide + perguntas prováveis |

Navegação: `→`/`espaço` avança, `←` volta, `Home`/`End` pontas, `f` tela cheia, `p` PDF (paisagem), `#7` na URL abre o slide 7.
**Clique em qualquer foto/print para ampliar** em tela cheia (Esc ou clique fora fecha) — útil para mostrar o print do VSCode de perto.

## Como o código dos slides é gerado

Nenhum trecho de código foi digitado à mão. `2-codigo.html` é gerado a partir de
`_src/2-codigo.src.html`, onde cada bloco é um marcador:

```html
<!--SNIP:mvp/server/auth.py:73:95:python-->
```

O `build.py` lê o arquivo real, aplica destaque de sintaxe (tema Dark+ do VSCode), numera as
linhas e injeta no slide. Linhas com mais de 100 caracteres são encurtadas com `…` (e o caption avisa).

```bash
/tmp/apresvenv/bin/python build.py      # precisa de pygments; veja abaixo
```

Para atualizar um slide de código depois de mexer no projeto: ajuste as linhas no marcador e rode
o `build.py` de novo. Se o pygments não existir mais:

```bash
python3 -m venv /tmp/apresvenv && /tmp/apresvenv/bin/pip install pygments pillow
```

## Imagens

- `img/01..09-*.jpg` — telas do site, as mesmas de `../capturas/` (não são mockup).
- `img/vscode-*.png` — print da janela inteira do VSCode com o projeto aberto.
- `img/crop-*.png` — recorte só da área do editor dos mesmos prints.
- `fonts/` — Space Grotesk e DM Sans em woff2, servidos local: a apresentação funciona sem internet.

## Exportar para PDF

`p` na apresentação ou Ctrl+P no navegador → destino "Salvar como PDF", paisagem, margens "nenhuma",
marcar "gráficos de segundo plano". O CSS de impressão já define 13,33 × 7,5 in por slide.
