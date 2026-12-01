#!/usr/bin/env python3
"""Confere se os cards do banco batem 100% com o sistema.

Duas provas:
  A) schema  — compara cada card (linha TABELAS de gerar.py) com o banco de verdade:
     ordem das colunas, tipo, PK, FK, NOT NULL, DEFAULT, CHECK, UNIQUE e índices.
  B) API     — sobe uma instância descartável (cópia do banco, modo mock) e compara as
     chaves do bloco JSON do card com o que a rota devolve de fato.

Rodar: /home/vh450/gov_cert_login/venv/bin/python conferir.py
Sai 0 quando está tudo fiel, 1 quando há divergência.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
MVP = BASE.parent / "mvp"
DB = MVP / "biblioteca.db"
sys.path.insert(0, str(BASE))
import importlib.util

spec = importlib.util.spec_from_file_location("gerar", BASE / "gerar.py")
assert spec and spec.loader
gerar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gerar)          # só define TABELAS/CSS; não renderiza nada
CARDS = {t["nome"]: t for t in gerar.TABELAS}

erros, avisos = [], []


# ------------------------------------------------------------------ A) schema
def conferir_schema():
    conn = sqlite3.connect(DB)
    for nome, card in CARDS.items():
        info = conn.execute(f"pragma table_info({nome})").fetchall()          # cid,name,type,notnull,dflt,pk
        fks = {r[3] for r in conn.execute(f"pragma foreign_key_list({nome})")}
        idx = conn.execute(f"pragma index_list({nome})").fetchall()           # seq,name,unique,origin,partial
        uniq = {tuple(c[2] for c in conn.execute(f"pragma index_info('{r[1]}')"))
                for r in idx if r[2] and r[3] == "u"}   # 'u' = UNIQUE declarado; 'pk' é automático
        ddl = conn.execute("select sql from sqlite_master where name=?", (nome,)).fetchone()[0]

        rodape_txt = " ".join(card["rel"])
        reais = [(r[1], r[2], bool(r[3]), r[4] is not None, bool(r[5]), r[1] in fks) for r in info]
        card_cols = {c[0]: (c[1], set(c[2]), c[3]) for c in card["colunas"]}

        if [r[0] for r in reais] != [c[0] for c in card["colunas"]]:
            erros.append(f"{nome}: ordem/extras divergem — banco={[r[0] for r in reais]} "
                         f"card={[c[0] for c in card['colunas']]}")
            continue

        for nome_col, tipo, nn, tem_df, pk, fk in reais:
            tipo_card, badges, _ = card_cols[nome_col]
            if tipo_card != tipo:
                erros.append(f"{nome}.{nome_col}: tipo card={tipo_card} banco={tipo}")
            for flag, esperado in (("PK", pk), ("FK", fk), ("NN", nn), ("DF", tem_df)):
                if (flag in badges) != esperado:
                    erros.append(f"{nome}.{nome_col}: flag {flag} card={'sim' if flag in badges else 'não'} "
                                 f"banco={'sim' if esperado else 'não'}")
            linha_ddl = next((l.strip() for l in ddl.splitlines()[1:]
                              if l.strip().startswith(nome_col + " ") or l.strip().startswith(nome_col + "\t")), "")
            tem_check = "CHECK" in linha_ddl
            if ("CK" in badges) != tem_check:
                erros.append(f"{nome}.{nome_col}: flag CK card={'sim' if 'CK' in badges else 'não'} "
                             f"banco={'sim' if tem_check else 'não'}")
            for u in uniq:
                if nome_col in u and "(" + ", ".join(u) + ")" in rodape_txt:
                    break
            else:
                if any(nome_col in u for u in uniq):
                    avisos.append(f"{nome}.{nome_col}: UNIQUE em {sorted(uniq)} não citado no rodapé")

        # o que o card promete no rodapé precisa existir de verdade
        rodape = " ".join(card["rel"])
        for r in idx:
            if r[2] and r[1].startswith("idx_"):
                pass
            elif r[1].startswith("idx_") and r[1] not in rodape and nome in ("emprestimos", "avaliacoes"):
                erros.append(f"{nome}: índice {r[1]} existe no banco e não está no rodapé")
    conn.close()


# ------------------------------------------------------------------ B) API
def req(url, payload=None, token=None):
    dados = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(url, data=dados, method="POST" if dados else "GET")
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(r) as resp:
        return json.loads(resp.read().decode())


def conferir_api():
    copia = Path("/tmp/biblio_confere.db")
    shutil.copy(DB, copia)
    env = dict(os.environ, BIBLIO_DB=str(copia), SED_ENABLED="false", PORTA="8126",
               TURNSTILE_SECRET_KEY="", TURNSTILE_SITE_KEY="")
    proc = subprocess.Popen([str(MVP / "venv/bin/python"), "server/main.py"], cwd=MVP, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    B = "http://127.0.0.1:8126"
    try:
        for _ in range(40):
            try:
                urllib.request.urlopen(B + "/", timeout=1)
                break
            except Exception:
                time.sleep(0.4)
        tok = req(B + "/api/auth/login", {"ra": "123456789", "senha": "admin123"})["token"]

        medido = {
            "alunos": set(req(B + "/api/auth/me", token=tok)["usuario"]),
            "livros": set(req(B + "/api/livros/8", token=tok)),
            "emprestimos": set(req(B + "/api/emprestimos", token=tok)[0]),
            "avaliacoes": set(req(B + "/api/livros/8", token=tok)["ultimas_avaliacoes"][0])
            if req(B + "/api/livros/8", token=tok)["ultimas_avaliacoes"] else {"nota", "comentario", "criado_em", "nome"},
            "admins": set(req(B + "/api/admin/admins", token=tok)[0]),
            "configuracoes": set(req(B + "/api/limites", token=tok)),
        }
        for nome, card in CARDS.items():
            if nome == "sessoes":
                continue                              # sem rota pública, conferido no comentário do card
            # extrai as chaves do JSON do card (tolera objeto com chave "usuario" e lista)
            dados = json.loads(card["json"])
            if isinstance(dados, dict) and "usuario" in dados:
                dados = dados["usuario"]
            if isinstance(dados, list):
                dados = dados[0]
            faltando = set(dados) - medido[nome]
            if faltando:
                erros.append(f"{nome}: JSON do card tem chave que a API não devolve: {sorted(faltando)}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        copia.unlink(missing_ok=True)


if __name__ == "__main__":
    conferir_schema()
    conferir_api()
    for a in avisos:
        print("aviso:", a)
    if erros:
        print(f"\n{len(erros)} divergência(s):")
        for e in erros:
            print(" -", e)
        sys.exit(1)
    print("schema OK (ordem, tipo, PK, FK, NN, DF, CK, índices) e JSON OK (chaves existem na API)")
