#!/usr/bin/env python3
"""Gera capas digitais (arte tipográfica) para o acervo, no lugar das fotos.

Renderiza HTML com Playwright (mesmas fontes do site) e salva JPEG em web/capas/digital/.

Uso:
  ./venv/bin/python tools/capas_digitais.py --amostra 12            # só as 12 primeiras, para conferir
  ./venv/bin/python tools/capas_digitais.py --aplicar               # todas + atualiza capa_url
  ./venv/bin/python tools/capas_digitais.py --aplicar --ids 62,68   # livros específicos
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
SAIDA = WEB / "capas" / "digital"
PALETA = ["#2d3ce8", "#e0463c", "#0f9d76", "#7a4ddb", "#c9891a", "#cf3f7d", "#1f7a8c", "#8a5a2b"]
PY_PLAYWRIGHT = os.environ.get("PLAYWRIGHT_PY", "/home/vh450/gov_cert_login/venv/bin/python")

HTML = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<style>
@font-face{font-family:"Space Grotesk";src:url("file:///home/vh450/biblioteca_escolar/apresentacao/fonts/spacegrotesk-v22-V8mDoQDjQSkFtoMM3T6r8E7mPb54C-s0.woff2") format("woff2");font-weight:400 700;}
@font-face{font-family:"DM Sans";src:url("file:///home/vh450/biblioteca_escolar/apresentacao/fonts/dmsans-v17-rP2Yp2ywxg089UriI5-g4vlH9VoD8Cmcqbu0-K4.woff2") format("woff2");font-weight:400 700;}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#fff;font-family:"DM Sans",sans-serif;}
.prancha{display:flex;flex-wrap:wrap;gap:24px;padding:24px;width:max-content}
.capa{
  width:600px;height:900px;background:#f5f2e9;color:#1d2234;position:relative;
  padding:64px 56px 56px 76px;display:flex;flex-direction:column;justify-content:space-between;
  overflow:hidden;
}
.capa .faixa{position:absolute;left:0;top:0;bottom:0;width:16px;background:var(--cor)}
.capa .topo{display:flex;align-items:center;gap:12px;font-family:"DM Sans";font-size:15px;
  letter-spacing:.34em;text-transform:uppercase;color:#4f586b}
.capa .topo .ponto{width:9px;height:9px;border-radius:50%;background:var(--cor)}
.capa .meio{display:flex;flex-direction:column;gap:28px;padding-bottom:8px}
.capa h1{font-family:"Space Grotesk";font-weight:700;font-size:58px;line-height:1.03;
  letter-spacing:-1.2px;text-wrap:balance;overflow-wrap:break-word;hyphens:auto}
.capa .traco{width:74px;height:6px;background:var(--cor)}
.capa .autor{font-family:"DM Sans";font-weight:500;font-size:23px;letter-spacing:.14em;
  text-transform:uppercase;color:#4f586b;line-height:1.35}
.capa .rodape{display:flex;justify-content:space-between;align-items:flex-end;
  font-family:"DM Sans";font-size:13px;letter-spacing:.28em;text-transform:uppercase;color:#8b93a4}
.capa .rodape b{color:var(--cor);font-weight:700}
.capa .inicial{position:absolute;right:-30px;bottom:44px;font-family:"Space Grotesk";font-weight:700;
  font-size:420px;line-height:.78;color:var(--cor);opacity:.07;pointer-events:none;user-select:none}
</style></head><body><div class="prancha" id="prancha"></div>
<script>
const LIVROS = __LIVROS__;
const prancha = document.getElementById("prancha");
for (const l of LIVROS) {
  const el = document.createElement("div");
  el.className = "capa"; el.id = "capa-" + l.id; el.style.setProperty("--cor", l.cor);
  el.innerHTML = `
    <div class="faixa"></div>
    <div class="topo"><span class="ponto"></span><span>Jacoteca</span></div>
    <div class="meio">
      <h1>${l.titulo}</h1>
      <div class="traco"></div>
      <p class="autor">${l.autor || "Autoria não informada"}</p>
    </div>
    <div class="inicial">${(l.titulo || "?").trim().charAt(0).toUpperCase()}</div>
    <div class="rodape"><span>Acervo escolar</span><b>J.</b></div>`;
  prancha.appendChild(el);
}
// encolhe o título até caber em no máximo 5 linhas
for (const h of document.querySelectorAll(".capa h1")) {
  const alvo = h.closest(".meio");
  let tamanho = 58;
  const maxAltura = 560;
  while (h.scrollHeight > maxAltura && tamanho > 26) {
    tamanho -= 2;
    h.style.fontSize = tamanho + "px";
  }
}
document.title = "pronto";
</script></body></html>
"""


def livros_do_banco(db: str, ids: list[int] | None, amostra: int | None) -> list[dict]:
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    sql = "SELECT id, titulo, autor, cor FROM livros"
    args: list = []
    if ids:
        sql += " WHERE id IN (" + ",".join("?" * len(ids)) + ")"
        args = ids
    sql += " ORDER BY titulo COLLATE NOCASE"
    if amostra:
        sql += f" LIMIT {amostra}"
    linhas = [dict(r) for r in conn.execute(sql, args)]
    for linha in linhas:      # cor estável por título, dentro da paleta curada
        import hashlib
        h = int(hashlib.md5(linha["titulo"].encode("utf-8")).hexdigest(), 16)
        linha["cor"] = PALETA[h % len(PALETA)]
    conn.close()
    return linhas


def gerar(livros: list[dict], html_path: Path, saida: Path) -> list[Path]:
    saida.mkdir(parents=True, exist_ok=True)
    html_path.write_text(HTML.replace("__LIVROS__", json.dumps(livros, ensure_ascii=False)), encoding="utf-8")
    script = f'''
import json, sys
from playwright.sync_api import sync_playwright
saida = {str(saida)!r}
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox", "--allow-file-access-from-files"])
    pg = b.new_page(viewport={{"width": 700, "height": 1000}}, device_scale_factor=1)
    pg.goto("file://{html_path}", wait_until="load")
    pg.wait_for_function("document.title === 'pronto'")
    pg.wait_for_timeout(600)
    arquivos = []
    for el in pg.query_selector_all(".capa"):
        ident = el.get_attribute("id").replace("capa-", "")
        destino = f"{{saida}}/{{int(ident):03d}}.jpg"
        el.screenshot(path=destino, type="jpeg", quality=88)
        arquivos.append(destino)
    b.close()
print(json.dumps(arquivos))
'''
    tmp = Path("/tmp/_gerar_capas.py")
    tmp.write_text(script, encoding="utf-8")
    r = subprocess.run([PY_PLAYWRIGHT, str(tmp)], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        print(r.stdout[-800:], r.stderr[-1200:])
        raise SystemExit("falha ao renderizar as capas")
    return [Path(p) for p in json.loads(r.stdout.strip().splitlines()[-1])]


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera capas digitais tipográficas para o acervo.")
    ap.add_argument("--db", default=str(RAIZ / "biblioteca.db"))
    ap.add_argument("--ids", default="", help="ids separados por vírgula")
    ap.add_argument("--amostra", type=int, default=0, help="gera só as N primeiras (ordem alfabética)")
    ap.add_argument("--aplicar", action="store_true", help="copia para web/capas e atualiza capa_url no banco")
    args = ap.parse_args()

    ids = [int(x) for x in args.ids.split(",") if x.strip()] or None
    livros = livros_do_banco(args.db, ids, args.amostra or None)
    print(f"{len(livros)} capa(s) para gerar")
    if not livros:
        return 1

    html_path = Path("/tmp/capas_digitais.html")
    arquivos = gerar(livros, html_path, SAIDA)
    print(f"{len(arquivos)} imagens em {SAIDA}")

    if args.aplicar:
        conn = sqlite3.connect(args.db)
        for livro, arquivo in zip(livros, arquivos):
            final = WEB / "capas" / f"digital-{livro['id']:03d}.jpg"
            arquivo.replace(final)
            conn.execute("UPDATE livros SET capa_url = ? WHERE id = ?", (f"capas/{final.name}", livro["id"]))
        conn.commit()
        conn.close()
        print("capa_url atualizado em", len(arquivos), "livros")
    return 0


if __name__ == "__main__":
    sys.exit(main())
