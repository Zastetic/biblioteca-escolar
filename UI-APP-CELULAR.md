# Jacoteca no celular: camada de aplicativo

Documento da mudança de 02/12/2026: o site aberto em celular (navegador ou APK/TWA) deixa de
ser "o site encolhido" e passa a ter casca de aplicativo. **O desktop não muda.**

## O problema

O site é um layout de cartaz: faixa superior, marca grande, rótulos em caixa alta com muito
espaçamento, quadros de papel com contorno duplo e sombra deslocada. Em 390 px isso vira
"site de secretaria espremido": o cabeçalho come um terço da tela, não existe navegação
persistente, os controles têm 30–40 px de altura e volta e meia o texto da ficha fica atrás
de algo fixo.

## Princípios aplicados (e de onde vieram)

- **Navegação visível e persistente, 3–5 destinos.** NN/g (Basic Patterns for Mobile
  Navigation): navegação precisa ser descoberta sem esforço e ocupar pouco espaço; barra
  inferior é o padrão para destinos de primeiro nível. Material 3 (Navigation bar) limita a
  3–5 itens e pede rótulo + ícone sempre visíveis quando há espaço — foi o que fizemos.
- **Barra de aplicativo com título que encolhe.** Padrão *large title* da Apple HIG: no topo
  mostra-se a marca, ao rolar o título da tela toma o lugar. Implementado com `scrollY > 42`
  e transição de 180 ms.
- **Alvo de toque de 44 px (Apple) / 48 dp (Material).** Medido no DOM: nenhum `button`,
  `a`, `input` ou `select` visível com menos de 44 px de altura nas telas testadas.
- **Superfície de app, não de papel.** Raio 18, hairline de 1 px (`--app-line`), sombra curta
  em vez de sombra deslocada de 6–8 px, contorno duplo interno removido.
- **Texto de entrada com 16 px.** Evita o zoom automático do iOS ao focar o campo.
- **Área segura do aparelho.** `env(safe-area-inset-*)` na barra, na navegação inferior e na
  folha de conta; `overscroll-behavior: contain` para não "arrastar" a página inteira.
- **Ação principal no polegar.** Na ficha do livro o "Solicitar empréstimo" vira barra fixa
  acima da navegação, com o prazo em uma linha e respiro de 96 px no conteúdo para nada ficar
  escondido no fim da rolagem.
- **Folha inferior em vez de modal centralizado.** Material 3 / iOS: escolhas rápidas e conta
  sobem de baixo, com puxador, arraste para fechar, `Escape` e foco devolvido ao sair. Os
  diálogos do `app.js` (`confirmar`, `pedirTexto`) herdam o mesmo desenho.
- **Sem "link de site" na casca.** O que era o rodapé (privacidade, QR, APK, sair) foi para a
  folha de conta; o rodapé e a faixa superior somem no celular.

## O que mudou por tela

| Tela | Antes (390 px) | Agora |
|---|---|---|
| Login | faixa + marca grande + matriz de fundo + cartão | onboarding: selo, título, subtítulo e cartão único; matriz desligada |
| Catálogo | cabeçalho de cartaz, busca com rótulo em caixa alta, prateleiras com setas | barra fixa + busca com ícone colada no topo, prateleiras com deslize e encaixe, grade em 2 colunas |
| Ficha do livro | duas colunas comprimidas, botão no meio do texto | capa 46vw centralizada, selo em pílula, sinopse/avaliação em cartões, CTA fixo embaixo |
| Meus empréstimos | linhas flexíveis que quebravam | linha em grade (capa, dados, selo) com o botão de renovar em largura total |
| Painel/Admin | abas de texto, 6 cartões de número, tabelas largas | abas na navegação inferior, números em 2 colunas (alerta em coral), seções em chips roláveis, tabelas com rolagem horizontal e borda esmaecida |
| Conta | botões espalhados no cabeçalho | folha inferior: nome, RA/RG, função, série, aparência, APK, QR, LGPD, sair |

## Arquivos

- `mvp/web/app-celular.css` — a pele. Todas as regras começam em `body.modo-app`, então nada
  vaza para o desktop.
- `mvp/web/app-celular.js` — a casca. Monta barra, navegação, folha e sincroniza com a rota.
  Não duplica lógica: tema, sair e APK são os próprios elementos do site, clicados por ele.
- `mvp/web/index.html` — duas linhas (`<link>` e `<script>` com `?v=`).

O modo é ligado por `matchMedia("(max-width: 860px)")` **ou** `display-mode: standalone`
(APK/PWA instalado). Se o JS não carregar, o site continua exatamente como era.

## Como testar

```bash
# instância descartável (não mexe na base viva)
cd ~/biblioteca_escolar/mvp
cp biblioteca.db /tmp/biblio_demo.db
BIBLIO_DB=/tmp/biblio_demo.db SED_ENABLED=false PORTA=8124 ./venv/bin/python server/main.py
# aluno: 987654321 / aluno123 · admin: 123456789 / admin123
```

No navegador do PC: DevTools → modo dispositivo 390x844. Conferir: barra fixa encolhendo ao
rolar, navegação inferior marcando a rota, folha de conta abrindo/fechando pelo puxador,
tema claro/escuro, e `document.documentElement.scrollWidth == 390` (sem rolagem lateral).

## Armadilhas que já morderam

- **`:has()` e `color-mix()`** são a base do desenho (barra translúcida, CTA da ficha). Chrome
  atual (inclusive o TWA) suporta; há valor de fallback para `background` e, sem `:has()`, o
  CTA só perde a fixação — não quebra.
- **`[hidden]` perde para `display`**: `.jc-bar`/`.jc-tabs` usam `display:flex/grid`, então o
  atributo `hidden` precisa de regra própria com `!important`.
- **Elemento inline do `app.js` vence CSS**: a data de atraso vem com `style="color:var(--stamp)"`
  e só muda de cor com `!important`.
- **`scroll-snap` sem `scroll-padding-left`** faz a prateleira nascer rolada e cortar o primeiro
  card na borda — foi o primeiro defeito visível.
- **`min-width` de item flex** estica o card além do `flex-basis` (o texto do autor força);
  `min-width: 0` + `max-width` no card resolvem.
- **`.busca-bar label` tem `display:none` em outra media query** do `estilo.css`; o ícone só
  apareceu ao forçar `display:block`.
- **Cartão com `padding` inline** (`.card style="padding:8px 30px"` na lista de empréstimos)
  espremia o conteúdo; normalizado por `[style*="padding"]`.
- **Seletor novo precisa cobrir a versão do outro agente**: o painel ganhou `.dash-nav`/
  `.dash-shell` em 02/12; sem regra própria a faixa de seções ficava como links soltos.

## O que NÃO foi feito (decisões do Okai)

- Sem `pull-to-refresh` nem atualização em segundo plano: a navegação já é rede-primeiro e
  qualquer gesto novo é risco de "atualizou sem eu pedir".
- Sem tela própria de busca: o campo do catálogo já é sticky e filtra na hora; uma tela de
  busca separada seria feature nova, não desenho.
- Sem transição de rota estilo push/pop (View Transitions) por enquanto: o `router` do site
  faz `await` antes de pintar e a animação poderia piscar conteúdo antigo.
- O APK continua sendo TWA: o app carrega o site ao vivo, então esta camada já vale para quem
  já instalou, sem rebuild.

## Como reverter

```bash
rm mvp/web/app-celular.css mvp/web/app-celular.js
# e apagar as duas linhas que citam "app-celular" em mvp/web/index.html
```
