#!/usr/bin/env python3
"""Print ilustrativa de editor (VS Code) com o SQL de criação das tabelas do Jacoteca.

Lê o bloco SCHEMA direto de mvp/server/db.py — não é cópia manual: se o schema mudar,
basta rodar de novo. O tema imita o VS Code Dark+ (não é captura de tela real).

Rodar: /home/vh450/gov_cert_login/venv/bin/python gerar-codigo.py
"""
import html
import pathlib
import re
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
DB = BASE.parent / "mvp" / "server" / "db.py"
FONTS = BASE / "fonts"
OUT = BASE / "png"
OUT.mkdir(exist_ok=True)

# ------------------------------------------------------------------ extração
def linhas_schema() -> list[str]:
    txt = DB.read_text(encoding="utf-8").splitlines()
    i = next(n for n, l in enumerate(txt) if l.startswith("SCHEMA = "))
    corpo = []
    for l in txt[i + 1:]:
        if l.strip() == '"""':
            break
        corpo.append(l)
    return corpo


# ------------------------------------------------------------------ highlight
KEYWORDS = {"CREATE", "TABLE", "IF", "NOT", "EXISTS", "PRIMARY", "KEY", "REFERENCES", "ON", "DELETE",
            "CASCADE", "RESTRICT", "UNIQUE", "CHECK", "BETWEEN", "AND", "DEFAULT", "INDEX",
            "AUTOINCREMENT", "NULL"}
TYPES = {"TEXT", "INTEGER", "REAL"}
FUNCS = {"datetime", "date", "now"}
TOK = re.compile(r"('(?:[^']|'')*'|\b\d+\b|[A-Za-z_][A-Za-z_0-9]*|\s+|[^\sA-Za-z_0-9])")

COR = {"kw": "#569cd6", "tp": "#4ec9b0", "fn": "#dcdcaa", "st": "#ce9178",
       "nm": "#b5cea8", "id": "#9cdcf e".replace(" ", ""), "op": "#d4d4d4", "cm": "#6a9955"}


def pintar(linha: str) -> str:
    out = []
    for t in TOK.findall(linha):
        if t.isspace():
            out.append(html.escape(t))
            continue
        e = html.escape(t)
        if t.startswith("'"):
            out.append(f'<span style="color:{COR["st"]}">{e}</span>')
        elif t.isdigit():
            out.append(f'<span style="color:{COR["nm"]}">{e}</span>')
        elif t in FUNCS:
            out.append(f'<span style="color:{COR["fn"]}">{e}</span>')
        elif t.upper() in TYPES:
            out.append(f'<span style="color:{COR["tp"]}">{e}</span>')
        elif t.upper() in KEYWORDS:
            out.append(f'<span style="color:{COR["kw"]}">{e}</span>')
        elif re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", t):
            out.append(f'<span style="color:{COR["id"]}">{e}</span>')
        else:
            out.append(f'<span style="color:{COR["op"]}">{e}</span>')
    return "".join(out)


def cor_dominante(linha: str) -> str:
    s = linha.strip()
    if not s:
        return "transparent"
    up = s.upper()
    if up.startswith("CREATE TABLE"):
        return COR["kw"]
    if up.startswith("CREATE INDEX"):
        return "#7a9e5e"
    if s.startswith(")"):
        return "#6d6d6d"
    return "#8a949c"


CSS = """
@font-face{font-family:'Cascadia Mono';src:url('FONTS/CascadiaMono-Regular.ttf') format('truetype');font-weight:400;}
@font-face{font-family:'Cascadia Mono';src:url('FONTS/CascadiaMono-Bold.ttf') format('truetype');font-weight:700;}
*{box-sizing:border-box;margin:0;padding:0}
body{width:1600px;height:1000px;overflow:hidden;background:#1f1f1f;
  font-family:'DejaVu Sans',system-ui,sans-serif;color:#cccccc;-webkit-font-smoothing:antialiased}
.win{position:relative;width:1600px;height:1000px;display:flex;flex-direction:column;border-radius:0;overflow:hidden}

/* barra de título */
.titlebar{height:32px;flex:none;background:#181818;display:flex;align-items:center;padding:0 8px 0 10px;gap:10px;
  border-bottom:1px solid #2b2b2b}
.logo{width:17px;height:17px;border-radius:4px;background:#0a72bf;display:flex;align-items:center;justify-content:center;
  font-family:'Cascadia Mono',monospace;font-size:9px;color:#fff;font-weight:700;letter-spacing:-.5px}
.tb-center{flex:1;text-align:center;font-size:12.5px;color:#9d9d9d;letter-spacing:.1px}
.ctrl{display:flex;gap:16px;font-size:11px;color:#b9b9b9;align-items:center}
.ctrl span{display:flex;align-items:center;height:32px}

/* menu */
.menubar{height:28px;flex:none;background:#181818;display:flex;align-items:center;gap:2px;padding:0 10px;font-size:12.5px;
  color:#cccccc;border-bottom:1px solid #2b2b2b}
.menubar span{padding:3px 8px;border-radius:4px}

.main{flex:1;min-height:0;display:flex}
.actbar{width:48px;flex:none;background:#181818;display:flex;flex-direction:column;align-items:center;padding-top:8px;gap:6px}
.act{width:48px;height:42px;display:flex;align-items:center;justify-content:center;position:relative;color:#858585}
.act.on{color:#fff}
.act.on::before{content:'';position:absolute;left:0;top:6px;bottom:6px;width:2px;background:#0078d4}
.act svg{width:21px;height:21px;stroke:currentColor;fill:none;stroke-width:1.5}
.act .fillme{fill:currentColor;stroke:none}

.editor{flex:1;min-width:0;display:flex;flex-direction:column;background:#1f1f1f}
.tabs{height:35px;flex:none;display:flex;align-items:stretch;background:#181818}
.tab{display:flex;align-items:center;gap:8px;padding:0 14px;font-size:12.5px;color:#ffffff;background:#1f1f1f;
  border-top:1px solid #0078d4;position:relative}
.tab .tico{font-family:'Cascadia Mono',monospace;font-size:8.5px;font-weight:700;color:#fff;background:#2f7d3a;
  border-radius:3px;padding:1px 3px;letter-spacing:.3px}
.tab .x{margin-left:6px;color:#c9c9c9;font-size:13px}
.crumbs{height:24px;flex:none;display:flex;align-items:center;gap:7px;padding:0 14px;font-size:12px;color:#a0a0a0;
  background:#1f1f1f;border-bottom:1px solid #262626}
.crumbs b{color:#d7d7d7;font-weight:400}
.crumbs .sep{color:#5a5a5a}

.codewrap{flex:1;min-height:0;display:flex;overflow:hidden}
.gutter{width:62px;flex:none;padding:8px 14px 0 0;text-align:right;font-family:'Cascadia Mono',monospace;
  font-size:19px;line-height:27px;color:#6e7681;user-select:none}
.gutter .cur{color:#c8c8c8}
.code{flex:1;min-width:0;padding:8px 0 0 0;font-family:'Cascadia Mono',monospace;font-size:15.5px;line-height:22px;
  white-space:pre;overflow:hidden;color:#d4d4d4}
.code .ln{display:block;height:27px;padding-left:8px;position:relative}
.code .ln.ind{background-image:linear-gradient(90deg,transparent 0 3.2ch,#2a2a2a 3.2ch,#2a2a2a calc(3.2ch + 1px),transparent calc(3.2ch + 1px));
  background-size:100% 27px;background-repeat:no-repeat}
.code .ln.hl{background-color:#2a2d2e}
.caret{position:absolute;left:8px;top:4px;width:2px;height:21px;background:#aeafad}

.minimap{width:104px;flex:none;padding:8px 12px 0 8px;position:relative;overflow:hidden;background:#1f1f1f}
.mm{display:flex;flex-direction:column;gap:.9px}
.mm div{height:2.6px;flex:none}
.mmslider{position:absolute;left:0;right:0;background:rgba(160,160,160,.16);border-top:1px solid rgba(190,190,190,.16);
  border-bottom:1px solid rgba(190,190,190,.16);pointer-events:none}

/* barra de status */
.statusbar{height:24px;flex:none;background:#007acc;display:flex;align-items:center;justify-content:space-between;
  padding:0 10px;font-size:11.5px;color:#ffffff}
.statusbar .l,.statusbar .r{display:flex;align-items:center;gap:16px}
.statusbar .it{display:flex;align-items:center;gap:5px;opacity:.95}
.statusbar svg{width:12px;height:12px;stroke:#fff;fill:none;stroke-width:1.6}
""".replace("FONTS", FONTS.as_posix())

SVG = {
    "files": '<svg viewBox="0 0 24 24"><path d="M4 4h10l6 6v10H4z"/><path d="M14 4v6h6"/></svg>',
    "search": '<svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.2"/><path d="M15 15l5 5"/></svg>',
    "git": '<svg viewBox="0 0 24 24"><circle cx="6" cy="6" r="2.4"/><circle cx="6" cy="18" r="2.4"/>'
           '<circle cx="18" cy="9" r="2.4"/><path d="M6 8.4v7.2"/><path d="M6 12c0-3 4-3.4 9.6-3.4"/></svg>',
    "debug": '<svg viewBox="0 0 24 24"><path d="M6 4l12 8-12 8z"/></svg>',
    "ext": '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="7" height="7"/><rect x="13" y="4" width="7" height="7"/>'
           '<rect x="4" y="13" width="7" height="7"/><path d="M13 13h7v7h-7z"/></svg>',
    "branch": '<svg viewBox="0 0 24 24"><circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/>'
              '<circle cx="18" cy="8" r="2"/><path d="M6 7v10"/><path d="M6 11c0-2.2 2-2.6 5.4-2.9"/></svg>',
    "bell": '<svg viewBox="0 0 24 24"><path d="M12 4a5 5 0 0 1 5 5v4l1.5 3H5.5L7 13V9a5 5 0 0 1 5-5z"/>'
            '<path d="M10 19h4"/></svg>',
}


def frame_html(linhas: list[str], inicio_num: int, arquivo: list[str]) -> str:
    total = len(arquivo)
    gut, corpo = [], []
    for n, l in enumerate(linhas):
        num = inicio_num + n
        cur = n == 0
        gut.append(f'<div class="{"cur" if cur else ""}">{num}</div>')
        cls = "ln ind" if l.startswith("    ") else "ln"
        if cur:
            cls += " hl"
        caret = '<span class="caret"></span>' if cur else ""
        corpo.append(f'<div class="{cls}">{caret}{pintar(l)}</div>')

    mm = []
    for l in arquivo:
        s_ = l.strip()
        w = min(len(s_) * 0.62, 84)
        mm.append(f'<div style="width:{w:.0f}px;background:{cor_dominante(l)};opacity:{0.85 if s_ else 0}"></div>')
    topo = 8 + (inicio_num - 1) * 3.5
    altura = max(28, len(linhas) * 3.5)

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="win">
  <div class="titlebar">
    <div class="logo">&lt;/&gt;</div>
    <div class="tb-center">schema.sql — biblioteca-escolar</div>
    <div class="ctrl"><span>&#8211;</span><span>&#9744;</span><span>&#10005;</span></div>
  </div>
  <div class="menubar"><span>Arquivo</span><span>Editar</span><span>Seleção</span><span>Ver</span><span>Ir</span>
    <span>Executar</span><span>Terminal</span><span>Ajuda</span></div>
  <div class="main">
    <div class="actbar">
      <div class="act on">{SVG['files']}</div>
      <div class="act">{SVG['search']}</div>
      <div class="act">{SVG['git']}</div>
      <div class="act">{SVG['debug']}</div>
      <div class="act">{SVG['ext']}</div>
    </div>
    <div class="editor">
      <div class="tabs"><div class="tab"><span class="tico">SQL</span>schema.sql<span class="x">&times;</span></div></div>
      <div class="crumbs"><span>mvp</span><span class="sep">›</span><span>server</span><span class="sep">›</span>
        <b>schema.sql</b><span class="sep">›</span><span>SCHEMA</span></div>
      <div class="codewrap">
        <div class="gutter">{''.join(gut)}</div>
        <div class="code">{''.join(corpo)}</div>
        <div class="minimap"><div class="mm">{''.join(mm)}</div>
          <div class="mmslider" style="top:{topo:.0f}px;height:{altura:.0f}px"></div></div>
      </div>
    </div>
  </div>
  <div class="statusbar">
    <div class="l"><div class="it">{SVG['branch']} main*</div><div class="it">&#10005; 0</div><div class="it">&#9888; 0</div></div>
    <div class="r"><div class="it">Ln {inicio_num}, Col 1</div><div class="it">Espaços: 4</div>
      <div class="it">UTF-8</div><div class="it">LF</div><div class="it">SQL</div><div class="it">{SVG['bell']}</div></div>
  </div>
</div></body></html>"""


if __name__ == "__main__":
    arquivo = linhas_schema()
    # 3 quadros de altura parecida; o corte cai numa linha inteira (sem cortar linha no meio)
    n = -(-len(arquivo) // 3)
    blocos = [(i, min(i + n, len(arquivo))) for i in range(0, len(arquivo), n)]

    pw = sync_playwright().start()
    br = pw.chromium.launch()
    for i, (a, b) in enumerate(blocos, 1):
        nome = f"{7 + i:02d}-codigo-schema-{i}.png"
        arq = BASE / f"codigo-schema-{i}.html"
        arq.write_text(frame_html(arquivo[a:b], a + 1, arquivo), encoding="utf-8")
        ctx = br.new_context(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(arq.as_uri(), wait_until="load")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(OUT / nome))
        ctx.close()
        print("ok", nome, f"linhas {a + 1}-{b}")
    br.close()
    pw.stop()
