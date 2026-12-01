#!/usr/bin/env python3
"""Gera a parte 2 da apresentação a partir do template.

Os blocos de código NÃO são digitados à mão: cada marcador
    <!--SNIP:mvp/server/auth.py:73:96:python-->
é trocado pelo trecho real do arquivo, com destaque de sintaxe e
números de linha. Assim o slide nunca mostra código que não existe.

Uso:  /tmp/apresvenv/bin/python build.py       (precisa de pygments)
"""
import html
import re
import sys
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import JavascriptLexer, PythonLexer, SqlLexer, BashLexer
from pygments.style import Style
from pygments.token import Comment, Keyword, Name, Number, Operator, String, Text

RAIZ = Path(__file__).resolve().parent.parent          # ~/biblioteca_escolar
APRES = Path(__file__).resolve().parent
MAX_COL = 100

LEXERS = {"python": PythonLexer, "js": JavascriptLexer, "sql": SqlLexer, "bash": BashLexer}


class VSCodeDark(Style):
    """Cores do tema Dark+ do VSCode, que é o tema dos prints."""
    background_color = "#1e1e1e"
    styles = {
        Text: "#d4d4d4",
        Comment: "italic #6a9955",
        Keyword: "#c586c0",
        Keyword.Constant: "#569cd6",
        Keyword.Type: "#4ec9b0",
        Name.Function: "#dcdcaa",
        Name.Class: "#4ec9b0",
        Name.Builtin: "#4ec9b0",
        Name.Decorator: "#dcdcaa",
        Name.Attribute: "#9cdcfe",
        Name.Tag: "#569cd6",
        String: "#ce9178",
        String.Doc: "#6a9955",
        Number: "#b5cea8",
        Operator: "#d4d4d4",
        Operator.Word: "#c586c0",
    }


def trecho(rel, ini, fim):
    linhas = (RAIZ / rel).read_text(encoding="utf-8").splitlines()
    return linhas[ini - 1:fim]


def encurtar(linhas):
    """Linha muito longa não cabe no slide: corta e marca com … (avise no caption)."""
    saida, cortou = [], False
    for l in linhas:
        if len(l) > MAX_COL:
            corte = l.rfind(" ", 0, MAX_COL - 2)
            l = (l[:corte] if corte > 40 else l[:MAX_COL - 2]) + " …"
            cortou = True
        saida.append(l)
    return saida, cortou


def bloco(rel, ini, fim, lang, titulo=None):
    linhas, cortou = encurtar(trecho(rel, ini, fim))
    codigo = "\n".join(linhas)
    lexer = LEXERS[lang]()
    corpo = highlight(codigo, lexer, HtmlFormatter(nowrap=True, style=VSCodeDark))
    gutter = "\n".join(str(n) for n in range(ini, ini + len(linhas)))
    nota = " · linhas longas encurtadas com …" if cortou else ""
    cap = titulo or f"{rel.split('/')[-1]} · linhas {ini}–{fim}"
    return (
        '<div class="codeblk">'
        f'<div class="codebar"><i class="dot r"></i><i class="dot y"></i><i class="dot g"></i>'
        f'<span>biblioteca_escolar › {rel}</span></div>'
        '<div class="codeview">'
        f'<div class="gutter">{gutter}</div><pre>{corpo}</pre>'
        '</div>'
        '</div>'
        f'<div class="caption-code">{cap}{nota}</div>'
    )


def main():
    src = (APRES / "_src" / "2-codigo.src.html").read_text(encoding="utf-8")
    faltando = []

    def troca(m):
        rel, ini, fim, lang = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
        if not (RAIZ / rel).exists():
            faltando.append(rel)
            return f'<p style="color:red">arquivo não encontrado: {rel}</p>'
        return bloco(rel, ini, fim, lang)

    out = re.sub(r"<!--SNIP:([^:]+):(\d+):(\d+):(\w+)-->", troca, src)
    (APRES / "2-codigo.html").write_text(out, encoding="utf-8")
    print(f"2-codigo.html gerado ({len(out)/1024:.0f} KB), {len(re.findall('codeblk', out))} blocos de código")
    if faltando:
        print("FALTANDO:", faltando)
        sys.exit(1)


if __name__ == "__main__":
    main()
