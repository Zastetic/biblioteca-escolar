#!/usr/bin/env python3
"""Busca capas reais (arte oficial) para o acervo e aplica como capa_url.

Provedores:
  - Google Books (precisa de GOOGLE_BOOKS_KEY; sem chave o projeto anônimo estoura a cota diária)
  - Open Library (sem chave)

Só aceita candidato com nota mínima (título parecido + autor batendo); o resto fica de fora
e continua com a capa tipográfica. Simula por padrão.

Uso:
  ./venv/bin/python tools/capas_reais.py                      # simula, só relatório
  ./venv/bin/python tools/capas_reais.py --limite 10 --baixar # baixa 10 para conferir
  ./venv/bin/python tools/capas_reais.py --aplicar            # grava e atualiza capa_url
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import time
import unicodedata
import urllib.parse
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
CACHE = WEB / "capas" / "reais"
H = {"User-Agent": "Jacoteca/1.0 (biblioteca escolar; contato@jaconias.uk)", "Accept-Language": "pt-BR,pt;q=0.9"}
S = requests.Session()
S.headers.update(H)
GOOGLE_KEY = os.environ.get("GOOGLE_BOOKS_KEY", "").strip()
NOTA_MINIMA = 0.68


def normal(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]+", " ", t).strip()


def parecido(a: str, b: str) -> float:
    A, B = set(normal(a).split()), set(normal(b).split())
    if not A or not B:
        return 0.0
    return len(A & B) / max(len(A), len(B))


def autor_bate(autor_livro: str, candidatos: list[str]) -> bool:
    if not autor_livro:
        return True
    sobrenome = normal(autor_livro).split()[-1]
    if len(sobrenome) < 4:
        return True
    return any(sobrenome in normal(c) for c in candidatos)


def buscar_google(titulo: str, autor: str) -> list[dict]:
    if not GOOGLE_KEY:
        return []
    consulta = f'intitle:"{titulo}"' + (f' inauthor:"{autor}"' if autor else "")
    url = "https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode(
        {"q": consulta, "maxResults": 8, "langRestrict": "pt", "key": GOOGLE_KEY})
    try:
        dados = S.get(url, timeout=20).json()
    except Exception:
        return []
    saida = []
    for it in dados.get("items") or []:
        v = it.get("volumeInfo") or {}
        links = v.get("imageLinks") or {}
        thumb = links.get("extraLarge") or links.get("large") or links.get("medium") or links.get("thumbnail")
        if not thumb:
            continue
        capa = re.sub(r"&zoom=\d", "&zoom=2", thumb.replace("http://", "https://"))
        saida.append({"fonte": "google", "titulo": v.get("title") or "", "autores": v.get("authors") or [],
                      "ano": v.get("publishedDate", "")[:4], "editora": v.get("publisher") or "",
                      "url": capa, "id": it.get("id")})
    return saida


def buscar_openlibrary(titulo: str, autor: str) -> list[dict]:
    params = {"title": titulo, "limit": 8, "fields": "title,author_name,cover_i,language,first_publish_year,publisher"}
    if autor:
        params["author"] = autor
    try:
        dados = S.get("https://openlibrary.org/search.json?" + urllib.parse.urlencode(params), timeout=20).json()
    except Exception:
        return []
    saida = []
    for d in dados.get("docs") or []:
        if not d.get("cover_i"):
            continue
        saida.append({"fonte": "openlibrary", "titulo": d.get("title") or "", "autores": d.get("author_name") or [],
                      "ano": str(d.get("first_publish_year") or ""), "editora": ", ".join((d.get("publisher") or [])[:1]),
                      "url": f"https://covers.openlibrary.org/b/id/{d['cover_i']}-L.jpg", "id": d["cover_i"],
                      "idioma": (d.get("language") or [""])[0]})
    return saida


def parece_portugues(texto: str) -> bool:
    if re.search(r"[ãõáéíóúâêôç]", (texto or "").lower()):
        return True
    return bool(set(normal(texto).split()) & {"de", "da", "do", "das", "dos", "o", "a", "os", "as", "um", "uma", "e"})


def escolher(titulo: str, autor: str, candidatos: list[dict]) -> dict | None:
    melhor, nota = None, 0.0
    for c in candidatos:
        n = parecido(titulo, c["titulo"])
        if c["fonte"] == "openlibrary" and c.get("idioma") == "por":
            n += 0.06
        # capa de edição estrangeira num livro em português é capa errada (ex.: "The Hour of the Star")
        if c["fonte"] == "openlibrary" and c.get("idioma") == "eng" and parece_portugues(titulo):
            n -= 0.45
        if not autor_bate(autor, c["autores"]):
            n -= 0.35
        if n > nota:
            melhor, nota = c, n
    if melhor and nota >= NOTA_MINIMA:
        melhor["nota"] = round(nota, 3)
        return melhor
    return None


def dimensoes_jpeg(dados: bytes) -> tuple[int, int] | None:
    """Lê largura/altura do JPEG pelos marcadores SOF (sem depender de Pillow)."""
    if dados[:2] != b"\xff\xd8":
        return None
    i = 2
    while i < len(dados) - 9:
        if dados[i] != 0xFF:
            i += 1
            continue
        marcador = dados[i + 1]
        if marcador in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            altura = int.from_bytes(dados[i + 5:i + 7], "big")
            largura = int.from_bytes(dados[i + 7:i + 9], "big")
            return (largura, altura)
        i += 2 + int.from_bytes(dados[i + 2:i + 4], "big")
    return None


def baixar(url: str, destino: Path) -> tuple[int, int] | None:
    try:
        r = S.get(url, timeout=25)
        if r.status_code != 200 or len(r.content) < 5000:
            return None
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(r.content)
        return dimensoes_jpeg(r.content)
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Busca capas reais para o acervo.")
    ap.add_argument("--db", default=str(RAIZ / "biblioteca.db"))
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--ids", default="")
    ap.add_argument("--baixar", action="store_true", help="baixa as imagens encontradas (não altera o banco)")
    ap.add_argument("--aplicar", action="store_true", help="baixa, move para web/capas e atualiza capa_url")
    ap.add_argument("--relatorio", default=str(RAIZ / "tools" / "capas_reais.json"))
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    sql = "SELECT id, titulo, autor, capa_url FROM livros"
    args_sql: list = []
    if args.ids:
        ids = [int(x) for x in args.ids.split(",") if x.strip()]
        sql += " WHERE id IN (" + ",".join("?" * len(ids)) + ")"
        args_sql = ids
    sql += " ORDER BY titulo COLLATE NOCASE"
    if args.limite:
        sql += f" LIMIT {args.limite}"
    livros = [dict(r) for r in conn.execute(sql, args_sql)]
    print(f"{len(livros)} livro(s) | google={'sim' if GOOGLE_KEY else 'sem chave'} | "
          f"{'APLICANDO' if args.aplicar else 'SIMULANDO'}")

    resultados = []
    achou = 0
    for i, livro in enumerate(livros, 1):
        candidatos = buscar_google(livro["titulo"], livro["autor"] or "") or buscar_openlibrary(livro["titulo"], livro["autor"] or "")
        melhor = escolher(livro["titulo"], livro["autor"] or "", candidatos)
        reg = {"id": livro["id"], "titulo": livro["titulo"], "autor": livro["autor"] or "",
               "capa_atual": livro["capa_url"]}
        if melhor:
            achou += 1
            reg.update({"status": "ok", "fonte": melhor["fonte"], "url": melhor["url"],
                        "match": melhor["titulo"], "match_autores": melhor["autores"],
                        "nota": melhor["nota"], "ano": melhor.get("ano"), "editora": melhor.get("editora")})
            if args.baixar or args.aplicar:
                destino = CACHE / f"{livro['id']:03d}.jpg"
                tam = baixar(melhor["url"], destino)
                if not tam or tam[0] < 240 or not (0.45 < tam[0] / tam[1] < 0.9):
                    reg["status"] = "imagem_ruim"
                    reg["tamanho"] = tam
                else:
                    reg["tamanho"] = tam
                    reg["arquivo"] = str(destino)
                    if args.aplicar:
                        final = WEB / "capas" / f"real-{livro['id']:03d}.jpg"
                        destino.replace(final)
                        conn.execute("UPDATE livros SET capa_url = ? WHERE id = ?",
                                     (f"capas/{final.name}", livro["id"]))
            print(f'{i:03d}. {livro["titulo"][:34]:36s} {reg["status"]:12s} {melhor["titulo"][:30]:32s} '
                  f'{[a[:14] for a in melhor["autores"]][:1]} nota={melhor["nota"]}')
        else:
            reg["status"] = "nao_encontrado"
            print(f'{i:03d}. {livro["titulo"][:34]:36s} nao_encontrado')
        resultados.append(reg)
        time.sleep(0.15)

    if args.aplicar:
        conn.commit()
    conn.close()
    Path(args.relatorio).write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nresumo: {achou}/{len(livros)} com candidato · relatório {args.relatorio}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
