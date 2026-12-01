"""Minimização de dados de aluno na base da Jacoteca (LGPD art. 6, III).

O que este script apaga:
  - `cpf`, `email`, `nascimento`  -> a API da SED devolve esses campos, mas NENHUMA tela,
    regra ou relatório do site os usa. Guardar sem finalidade é o maior risco da base:
    o banco é copiado para backup e para o pendrive de emergência.
  - `senha_hash`                  -> derivado de senha. O site não usa mais (o modo mock
    confere a senha contra `db.SENHAS_MOCK`, em memória).

Uso:
    ./venv/bin/python tools/lgpd_minimizar.py            # só relata (simulação)
    ./venv/bin/python tools/lgpd_minimizar.py --aplicar  # faz backup e limpa

O backup vai para `backups/biblioteca-<data>-antes-lgpd.db` (pasta gitignored) e é a única
forma de recuperar os valores depois — por isso o `--aplicar` só roda com o banco parado
de escrever por alguns segundos.
"""
import argparse
import os
import sqlite3
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB_PADRAO = Path(os.environ.get("BIBLIO_DB", str(RAIZ / "biblioteca.db")))
CAMPOS = ("cpf", "email", "nascimento", "senha_hash")


def relatar(conn) -> dict:
    contagem = {}
    for campo in CAMPOS:
        contagem[campo] = conn.execute(
            f"SELECT COUNT(*) FROM alunos WHERE COALESCE({campo}, '') <> ''"
        ).fetchone()[0]
    contagem["_alunos"] = conn.execute("SELECT COUNT(*) FROM alunos").fetchone()[0]
    return contagem


def backup(origem: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(origem)
    d = sqlite3.connect(destino)
    try:
        with d:
            c.backup(d)  # conexão de origem limpa: sem transação de escrita aberta
    finally:
        c.close()
        d.close()


def main() -> int:
    ap = argparse.ArgumentParser(description="Limpa CPF/e-mail/nascimento/senha_hash da base.")
    ap.add_argument("--db", default=str(DB_PADRAO))
    ap.add_argument("--aplicar", action="store_true", help="grava (padrão: só simula)")
    args = ap.parse_args()

    caminho = Path(args.db)
    if not caminho.is_file():
        print(f"banco não encontrado: {caminho}")
        return 2

    conn = sqlite3.connect(caminho)
    conn.row_factory = sqlite3.Row
    try:
        antes = relatar(conn)
        print("alunos:", antes["_alunos"])
        for campo in CAMPOS:
            print(f"  {campo:12} preenchido em {antes[campo]} linha(s)")

        if not args.aplicar:
            print("\nSIMULAÇÃO — nada foi gravado. Use --aplicar para limpar.")
            return 0

        if not any(antes[c] for c in CAMPOS):
            print("\nnada a limpar.")
            return 0

        # backup em <pasta do banco>/backups, com extensão .db: a pasta e os *.db são
        # gitignored, então o backup (que tem CPF) nunca entra no repositório público.
        destino = caminho.parent / "backups" / (f"{caminho.stem}-"
                  f"{time.strftime('%Y%m%d-%H%M%S')}-antes-lgpd.db")
        backup(caminho, destino)
        print(f"\nbackup: {destino}")

        sets = ", ".join(f"{c} = ''" for c in CAMPOS)
        with conn:
            conn.execute(f"UPDATE alunos SET {sets}")
        depois = relatar(conn)
        print("depois:")
        for campo in CAMPOS:
            print(f"  {campo:12} preenchido em {depois[campo]} linha(s)")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
