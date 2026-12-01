#!/usr/bin/env python3
"""Ilustrações do banco de dados do Jacoteca: 7 cards de tabela + diagrama relacional.

Saída: bd-ilustracoes/png/*.png (2800px de largura / dsf 2). Valores de exemplo são fictícios.
Rodar: /home/vh450/gov_cert_login/venv/bin/python gerar.py
"""
import pathlib
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent
FONTS = BASE.parent / "apresentacao" / "fonts"
OUT = BASE / "png"
OUT.mkdir(exist_ok=True)

CSS = """
@font-face{font-family:'Space Grotesk';src:url('FONTS/spacegrotesk-v22-V8mDoQDjQSkFtoMM3T6r8E7mPbF4Cw.woff2') format('woff2');font-weight:300 700;}
@font-face{font-family:'Space Grotesk';src:url('FONTS/spacegrotesk-v22-V8mDoQDjQSkFtoMM3T6r8E7mPb94C-s0.woff2') format('woff2');font-weight:300 700;}
@font-face{font-family:'DM Sans';src:url('FONTS/dmsans-v17-rP2Yp2ywxg089UriI5-g4vlH9VoD8Cmcqbu0-K4.woff2') format('woff2');font-weight:100 900;}
@font-face{font-family:'DM Sans';src:url('FONTS/dmsans-v17-rP2Yp2ywxg089UriI5-g4vlH9VoD8Cmcqbu6-K6h9Q.woff2') format('woff2');font-weight:100 900;}

:root{
  --creme:#f6efe2; --ink:#12161d; --texto:#1d2430; --muted:#6b6656;
  --cobalto:#0b4bd0; --coral:#ff5b45; --limao:#c9f24c; --roxo:#7b5cff; --agua:#12b8a6;
  --mono:ui-monospace,"DejaVu Sans Mono",Consolas,monospace;
  --disp:'Space Grotesk',system-ui,sans-serif; --body:'DM Sans',system-ui,sans-serif;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:var(--body);color:var(--texto);background:var(--creme);-webkit-font-smoothing:antialiased}

/* ---------- card de tabela ---------- */
.card{position:relative;width:1400px;height:950px;padding:44px 52px 38px;display:flex;flex-direction:column;overflow:hidden;
  background:
    radial-gradient(900px 520px at 88% -10%, rgba(201,242,76,.30), transparent 62%),
    radial-gradient(760px 480px at -8% 108%, rgba(11,75,208,.13), transparent 60%),
    linear-gradient(180deg,#f8f2e6,#f2e9d8);
}
.card::after{content:'';position:absolute;inset:0;pointer-events:none;
  background-image:radial-gradient(rgba(29,36,48,.16) 1px, transparent 1px);background-size:22px 22px;opacity:.28}
.top{display:flex;justify-content:space-between;align-items:baseline;font-family:var(--disp);
  font-size:15px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted);position:relative;z-index:2}
.top b{color:var(--cobalto);font-weight:700}
.titulo{display:flex;align-items:center;gap:22px;margin-top:22px;position:relative;z-index:2}
.ico{width:70px;height:70px;border-radius:18px;display:flex;align-items:center;justify-content:center;flex:none;
  font-family:var(--disp);font-weight:700;font-size:31px;
  box-shadow:0 16px 30px -14px rgba(18,22,29,.55), inset 0 1px 0 rgba(255,255,255,.35)}
h1{font-family:var(--mono);font-weight:700;font-size:52px;letter-spacing:-.035em;line-height:.95}
.sub{font-size:18px;color:var(--muted);margin-top:7px;max-width:700px;line-height:1.3}
.pillbox{margin-left:auto;text-align:right;font-family:var(--disp);font-size:12.5px;letter-spacing:.14em;
  text-transform:uppercase;color:var(--muted)}
.pillbox .grande{font-family:var(--mono);font-size:32px;letter-spacing:-.02em;color:var(--ink);display:block;line-height:1}

.corpo{display:grid;grid-template-columns:1fr 512px;gap:26px;margin-top:26px;flex:1;min-height:0;position:relative;z-index:2;align-items:stretch}
.painel{background:rgba(255,255,255,.74);border:1px solid rgba(29,36,48,.15);border-radius:16px;
  box-shadow:0 20px 40px -30px rgba(18,22,29,.5), inset 0 1px 0 #fff;overflow:hidden;display:flex;flex-direction:column}
.painel h2{font-family:var(--disp);font-size:12.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted);
  font-weight:700;padding:13px 18px 11px;border-bottom:1px solid rgba(29,36,48,.10);display:flex;justify-content:space-between;flex:none}
.painel h2 span{font-family:var(--mono);letter-spacing:0;text-transform:none;font-size:11.5px;color:rgba(29,36,48,.45)}
.painel h2 span.forte{font-family:var(--disp);letter-spacing:.12em;text-transform:uppercase;color:var(--cobalto);font-weight:700}
.cols{display:flex;flex-direction:column;flex:1;min-height:0;overflow:hidden;justify-content:center}
.col{display:grid;grid-template-columns:196px 1fr auto;align-items:center;gap:14px;padding:0 18px;flex:1 1 42px;max-height:78px;min-height:0;
  border-bottom:1px dashed rgba(29,36,48,.10)}
.painel.esq.compacta{align-self:start}
.corpo.compacto{align-items:start}
.painel.compacta .cols{flex:none;justify-content:flex-start}
.uso{padding:14px 18px 0;display:flex;gap:7px;flex-wrap:wrap;align-items:center}
.uso b{font-family:var(--disp);font-size:10px;letter-spacing:.13em;text-transform:uppercase;color:var(--muted);
  margin-right:3px;font-weight:700}
.uso span{font-family:var(--mono);font-size:11.5px;padding:4px 9px;border-radius:20px;
  border:1px solid rgba(11,75,208,.3);color:var(--cobalto);background:rgba(11,75,208,.08);white-space:nowrap}
.notas{margin-top:auto;padding:13px 18px 15px;border-top:1px dashed rgba(29,36,48,.22);font-size:12.5px;line-height:1.42;
  color:#4a515f;display:flex;flex-direction:column;gap:6px;background:rgba(246,239,226,.5)}
.notas div{padding-left:15px;position:relative}
.notas div::before{content:'·';position:absolute;left:3px;top:-1px;color:var(--cobalto);font-weight:700;font-size:17px}
.col:last-child{border-bottom:0}
.col .nome{font-family:var(--mono);font-size:17px;letter-spacing:-.02em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.col .tipo{font-family:var(--mono);font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.badges{display:flex;gap:5px;justify-content:flex-end}
.b{font-family:var(--disp);font-size:10px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;
  padding:3px 6px;border-radius:5px;border:1px solid rgba(29,36,48,.16);color:var(--muted);background:rgba(246,239,226,.7);white-space:nowrap}
.b.pk{background:var(--ink);color:var(--limao);border-color:var(--ink)}
.b.fk{background:rgba(11,75,208,.12);color:var(--cobalto);border-color:rgba(11,75,208,.35)}
.b.uq{background:rgba(123,92,255,.13);color:#5b3fd0;border-color:rgba(123,92,255,.35)}
.b.nn{background:rgba(255,91,69,.12);color:#c8382a;border-color:rgba(255,91,69,.32)}
.b.df{background:rgba(18,184,166,.12);color:#0a7d70;border-color:rgba(18,184,166,.35)}

table{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:14px}
thead th{text-align:left;font-family:var(--disp);font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;
  color:var(--muted);font-weight:700;padding:11px 14px;border-bottom:1px solid rgba(29,36,48,.16);white-space:nowrap}
tbody td{padding:0 14px;height:31px;border-bottom:1px dashed rgba(29,36,48,.10);color:#2a3140;white-space:nowrap}
td.pk{color:var(--cobalto);font-weight:700}
.vazio{color:rgba(29,36,48,.28)}
pre{margin:0;flex:1;min-height:0;padding:16px 18px;font-family:var(--mono);font-size:12.5px;line-height:1.62;
  color:#39404f;overflow:hidden;background:linear-gradient(180deg,rgba(246,239,226,.55),transparent)}
pre .k{color:var(--cobalto)}
pre .s{color:#0a7d70}
pre .n{color:#c8382a}
.aviso{font-family:var(--body);font-size:11.5px;color:var(--muted);padding:9px 14px;border-top:1px solid rgba(29,36,48,.10);
  background:rgba(246,239,226,.5);flex:none}

.rodape{margin-top:20px;display:grid;grid-template-columns:auto 1fr;gap:24px;align-items:end;position:relative;z-index:2}
.rel{display:flex;gap:8px;flex-wrap:wrap;max-width:620px}
.rel div{font-family:var(--mono);font-size:13px;padding:6px 11px;border-radius:9px;border:1px dashed rgba(29,36,48,.28);
  color:#39404f;background:rgba(255,255,255,.5);white-space:nowrap}
.rel div b{color:var(--cobalto);font-weight:700}
.regra{font-size:13px;color:var(--muted);text-align:right;line-height:1.4}
.regra b{color:var(--ink)}
.marca-pe{position:absolute;right:52px;bottom:14px;font-family:var(--disp);font-size:10.5px;letter-spacing:.18em;
  text-transform:uppercase;color:rgba(29,36,48,.32)}

/* ---------- diagrama ---------- */
.diag{position:relative;width:1600px;height:1040px;overflow:hidden;
  background:
    radial-gradient(1100px 620px at 84% -12%, rgba(201,242,76,.26), transparent 60%),
    radial-gradient(900px 560px at -6% 106%, rgba(11,75,208,.14), transparent 62%),
    linear-gradient(180deg,#f8f2e6,#f1e8d6)}
.diag::after{content:'';position:absolute;inset:0;pointer-events:none;z-index:0;
  background-image:radial-gradient(rgba(29,36,48,.14) 1px, transparent 1px);background-size:22px 22px;opacity:.28}
.dhead{position:absolute;left:56px;top:40px;right:56px;display:flex;justify-content:space-between;align-items:baseline;
  font-family:var(--disp);font-size:14.5px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted);z-index:5}
.dhead b{color:var(--cobalto)}
.dtitle{position:absolute;left:56px;top:70px;z-index:5}
.dtitle h1{font-family:var(--disp);font-size:42px;letter-spacing:-.03em;line-height:1}
.dtitle p{font-size:15px;color:var(--muted);margin-top:6px}
svg.linhas{position:absolute;inset:0;z-index:1}
.node{position:absolute;z-index:3;border-radius:13px;background:#fdfaf3;border:1px solid rgba(29,36,48,.22);
  box-shadow:0 22px 40px -26px rgba(18,22,29,.65), inset 0 1px 0 #fff;overflow:hidden}
.node .nh{display:flex;align-items:center;gap:9px;padding:0 13px;height:44px;border-bottom:1px solid rgba(29,36,48,.14);
  font-family:var(--mono);font-size:17px;font-weight:700;letter-spacing:-.01em;color:#fff}
.node .nh i{width:9px;height:9px;border-radius:3px;background:rgba(255,255,255,.75);flex:none}
.node .nr{display:flex;justify-content:space-between;gap:10px;padding:0 13px;height:26px;align-items:center;
  font-family:var(--mono);font-size:12.5px;color:#39404f;border-bottom:1px solid rgba(29,36,48,.06)}
.node .nr:last-child{border-bottom:0}
.node .nr.fk{color:var(--cobalto)}
.node .nr.mais{color:rgba(29,36,48,.42);font-size:11px;justify-content:flex-end;font-style:italic}
.node .nr.pk{font-weight:700;color:var(--ink)}
.node .k{font-family:var(--disp);font-size:9px;font-weight:700;letter-spacing:.08em;border-radius:3px;padding:1px 4px;
  background:var(--ink);color:var(--limao);vertical-align:middle}
.node .k.f{background:var(--cobalto);color:#fff}
.node .k.fp{background:var(--ink);color:var(--limao);box-shadow:0 0 0 1.5px var(--cobalto)}
.como-ler{position:absolute;left:70px;top:818px;z-index:5;width:520px;padding:16px 20px 18px;border-radius:14px;
  background:rgba(255,255,255,.62);border:1px solid rgba(29,36,48,.14);box-shadow:0 18px 34px -30px rgba(18,22,29,.6)}
.como-ler b{display:block;font-family:var(--disp);font-size:11px;letter-spacing:.16em;text-transform:uppercase;
  color:var(--muted);font-weight:700;margin-bottom:9px}
.como-ler div{font-size:12.5px;color:#3d4451;line-height:1.9;display:flex;align-items:center;gap:9px}
.como-ler .k{font-family:var(--disp);font-size:9px;font-weight:700;letter-spacing:.08em;border-radius:3px;padding:1px 5px;
  background:var(--ink);color:var(--limao)}
.como-ler .k.f{background:var(--cobalto);color:#fff}
.como-ler .dot{width:5px;height:5px;border-radius:50%;background:rgba(29,36,48,.4);flex:none;margin:0 4px}
.legenda{position:absolute;left:56px;bottom:34px;display:flex;gap:24px;font-size:12.5px;color:var(--muted);z-index:5}
.legenda i{display:inline-block;width:26px;height:0;border-top:2px solid rgba(29,36,48,.55);vertical-align:middle;margin-right:7px}
.ntxt{position:absolute;z-index:4;font-family:var(--disp);font-size:10.5px;font-weight:700;letter-spacing:.09em;
  text-transform:uppercase;color:#4d5464;background:rgba(246,239,226,.94);padding:3px 8px;border-radius:6px;
  border:1px solid rgba(29,36,48,.15)}
""".replace("FONTS", FONTS.as_posix())

# ------------------------------------------------------------------ metadados
TABELAS = [
    dict(
        nome="alunos", rotulo="aluno / usuário", cor="#0b4bd0", txt="#fff", inicial="A",
        sub="O aluno da rede estadual — o espelho nasce no primeiro login pela SED.",
        json_fonte="GET /api/auth/me",
        colunas=[
            ("ra", "TEXT", ["PK"], "chave canônica RA + sp"),
            ("nome", "TEXT", ["NN"], "vem da SED"),
            ("turma", "TEXT", ["NN", "DF"], "3ª série B · Manhã"),
            ("cpf", "TEXT", ["DF"], "opcional"),
            ("email", "TEXT", ["DF"], "opcional"),
            ("nascimento", "TEXT", ["DF"], "opcional"),
            ("senha_hash", "TEXT", ["NN", "DF"], "pbkdf2 · só no modo mock"),
            ("criado_em", "TEXT", ["NN", "DF"], "datetime('now')"),
        ],
        amostra=["ra", "nome", "turma"],
        linhas=[["1118…163sp", "Ana S.", "3ª série B"], ["5556…777sp", "Bruno L.", "2º ano B"],
                ["9012…544sp", "Carla M.", "3º ano A"], ["3456…108sp", "Diego R.", "1ª série C"]],
        json='''{
  "usuario": {
    "ra": "1118…163sp",
    "nome": "Ana S.",
    "turma": "3ª série B · Manhã",
    "is_admin": false
  }
}''',
        notas=["Chave canônica: 1099851476, 1099851476sp e 0001099851476sp são a mesma pessoa.",
               "senha_hash é pbkdf2 e só vale no modo mock; em produção quem valida a senha é a SED.",
               "Sem linha aqui o painel responde “aluno não encontrado”: nome e turma vêm da SED."],
        rel=["sessoes.ra → alunos.ra", "admins.ra → alunos.ra", "emprestimos.aluno_ra (RESTRICT)",
             "avaliacoes.aluno_ra (CASCADE)"],
        regra="No modo SED o espelho nasce no primeiro login (nome e turma vêm da própria SED); na demonstração offline vem do seed.",
    ),
    dict(
        nome="livros", rotulo="livro / acervo", cor="#ff5b45", txt="#fff", inicial="L",
        sub="Cada obra do acervo: exemplares, capa, sinopse e nota do catálogo externo.",
        json_fonte="GET /api/livros/{id}",
        colunas=[
            ("id", "INTEGER", ["PK"], "autoincrement"),
            ("titulo", "TEXT", ["NN"], ""),
            ("autor", "TEXT", ["NN", "DF"], ""),
            ("genero", "TEXT", ["NN", "DF"], ""),
            ("ano", "INTEGER", [], ""),
            ("isbn", "TEXT", ["DF"], "busca de capa"),
            ("cor", "TEXT", ["NN"], "capa sintética"),
            ("sinopse", "TEXT", ["DF"], ""),
            ("total_exemplares", "INTEGER", ["NN", "DF", "CK"], ">= 0"),
            ("disponiveis", "INTEGER", ["NN", "DF", "CK"], ">= 0"),
            ("criado_em", "TEXT", ["NN", "DF"], "datetime('now')"),
            ("capa_url", "TEXT", ["DF"], "capas/…jpg"),
            ("nota_media", "REAL", [], "nota externa · nula = sem nota"),
            ("nota_qtd", "INTEGER", ["NN", "DF"], "nº de avaliações"),
            ("nota_fonte", "TEXT", ["NN", "DF"], "Open Library / Google"),
        ],
        amostra=["id", "titulo", "disp."],
        linhas=[["08", "As Luas de Vidro", "3/4"], ["11", "Caderno de Marés", "0/2"],
                ["12", "Trilha do Ipê", "5/5"], ["23", "O Relógio de Areia", "1/3"]],
        json='''{
  "id": 8,
  "titulo": "As Luas de Vidro",
  "autor": "R. Almeida",
  "genero": "Fantasia",
  "total_exemplares": 4,
  "disponiveis": 3,
  "capa_url": "capas/real-008.jpg",
  "nota_media": 4.3,
  "nota_alunos": 4.7,
  "pode_avaliar": true
}''',
        rel=["emprestimos.livro_id → livros.id (RESTRICT)", "avaliacoes.livro_id → livros.id (CASCADE)"],
        regra="<b>disponiveis</b> cai na solicitação e volta no cancelamento, na devolução ou na expiração. Livro com empréstimo no histórico não pode ser apagado (FK RESTRICT).",
    ),
    dict(
        nome="emprestimos", rotulo="empréstimo", cor="#12161d", txt="#c9f24c", inicial="E",
        sub="O ciclo completo: solicitação → preparo → retirada → devolução.",
        json_fonte="GET /api/emprestimos",
        colunas=[
            ("id", "INTEGER", ["PK"], "autoincrement"),
            ("livro_id", "INTEGER", ["FK", "NN"], "→ livros.id"),
            ("aluno_ra", "TEXT", ["FK", "NN"], "→ alunos.ra"),
            ("status", "TEXT", ["NN", "DF"], "6 estados no banco"),
            ("data_solicitacao", "TEXT", ["NN", "DF"], "date('now')"),
            ("data_preparado", "TEXT", [], ""),
            ("data_emprestimo", "TEXT", [], "dia da retirada"),
            ("data_prevista", "TEXT", [], "prazo de devolução"),
            ("data_devolucao", "TEXT", [], ""),
            ("criado_em", "TEXT", ["NN", "DF"], "datetime('now')"),
            ("renovacoes", "INTEGER", ["NN", "DF"], "0"),
            ("feedback", "TEXT", ["NN", "DF"], "recado do bibliotecário"),
            ("feedback_em", "TEXT", [], ""),
        ],
        amostra=["id", "status", "prevista"],
        linhas=[["31", "ativo", "2026-12-12"], ["32", "solicitado", "—"],
                ["28", "pronto", "—"], ["19", "devolvido", "2026-11-20"]],
        json='''{
  "id": 31,
  "titulo": "As Luas de Vidro",
  "aluno_nome": "Ana S.",
  "aluno_turma": "3ª série B · Manhã",
  "status": "ativo",
  "data_emprestimo": "2026-11-28",
  "data_prevista": "2026-12-12",
  "dias_atraso": 0,
  "renovacoes": 1,
  "pode_renovar": true
}''',
        rel=["aluno_ra → alunos.ra (RESTRICT)", "livro_id → livros.id (RESTRICT)",
             "índices: idx_emp_aluno, idx_emp_livro"],
        regra="“atrasado” não é gravado: o servidor calcula pela <b>data_prevista</b>. Valores no banco: solicitado, pronto, ativo, devolvido, cancelada, expirada.",
    ),
    dict(
        nome="avaliacoes", rotulo="avaliação do aluno", cor="#7b5cff", txt="#fff", inicial="★",
        sub="Nota de 1 a 5 que o aluno dá depois de ter levado o livro para casa.",
        json_fonte="GET /api/livros/{id}",
        colunas=[
            ("id", "INTEGER", ["PK"], "autoincrement"),
            ("livro_id", "INTEGER", ["FK", "NN"], "→ livros.id"),
            ("aluno_ra", "TEXT", ["FK", "NN"], "→ alunos.ra"),
            ("nota", "INTEGER", ["NN", "CK"], "CHECK 1..5"),
            ("comentario", "TEXT", ["NN", "DF"], ""),
            ("criado_em", "TEXT", ["NN", "DF"], ""),
        ],
        amostra=["livro", "nota", "comentário"],
        linhas=[["As Luas…", "5", "“Li em duas noites.”"], ["Trilha do Ipê", "4", "“Bom, final corrido.”"],
                ["Caderno…", "5", "—"], ["Relógio…", "3", "—"]],
        json='''{
  "nota": 5,
  "comentario": "Li em duas noites.",
  "criado_em": "2026-11-20 19:41:07",
  "nome": "Ana S."
}''',
        notas=["Uma nota por aluno e livro: UNIQUE (livro_id, aluno_ra).",
               "A média dos alunos (nota_alunos) é separada da nota do catálogo externo.",
               "Reavaliar substitui nota, comentário e data (ON CONFLICT DO UPDATE)."],
        rel=["(livro_id, aluno_ra) UNIQUE", "livro_id → livros.id (CASCADE)",
             "aluno_ra → alunos.ra (CASCADE)", "índice: idx_aval_livro"],
        regra="Só quem já retirou o livro avalia (exige <b>data_emprestimo</b>); quem só viu a capa recebe 400.",
    ),
    dict(
        nome="sessoes", rotulo="sessão", cor="#12b8a6", txt="#fff", inicial="S",
        sub="Quem está logado agora — guarda o hash do token, nunca o token.",
        json_titulo="como fica gravado", json_fonte="sem rota pública",
        colunas=[
            ("token_hash", "TEXT", ["PK"], "sha256 do token"),
            ("ra", "TEXT", ["FK", "NN"], "→ alunos.ra"),
            ("criada_em", "TEXT", ["NN", "DF"], "datetime('now')"),
            ("expira_em", "TEXT", ["NN"], ""),
            ("revogada_em", "TEXT", [], "logout / expiração"),
        ],
        amostra=["ra", "expira_em", "revogada"],
        linhas=[["1118…163sp", "2026-11-28 14:22", "—"],
                ["5556…777sp", "2026-11-28 09:05", "2026-11-27 22:10"],
                ["9012…544sp", "2026-11-29 08:41", "—"]],
        json='''{
  "token_hash": "9f2c…a1",
  "ra": "1118…163sp",
  "criada_em": "2026-11-27 08:41:55",
  "expira_em": "2026-11-28 14:22:07",
  "revogada_em": null
}''',
        notas=["O token cru fica só no navegador; o banco guarda o sha256 dele.",
               "Logout não apaga a linha: marca revogada_em.",
               "Revogadas e expiradas são apagadas quando outra sessão é criada."],
        rel=["ra → alunos.ra (CASCADE)", "token_hash é a PK"],
        regra="Sai junto com o aluno (CASCADE): apagar o aluno derruba as sessões dele.",
    ),
    dict(
        nome="admins", rotulo="bibliotecário", cor="#0b4bd0", txt="#fff", inicial="B",
        sub="Quem pode preparar, entregar e devolver — a tabela é só o RA.",
        json_fonte="GET /api/admin/admins",
        colunas=[
            ("ra", "TEXT", ["PK", "FK"], "→ alunos.ra (CASCADE)"),
        ],
        amostra=["ra"],
        linhas=[["1118…163sp"], ["0000…001sp"]],
        json='''[
  {
    "ra": "1118…163sp",
    "nome": "Ana S."
  }
]''',
        usada_por=["login", "cada ação do painel", "gerenciar admins"],
        notas=["Uma linha = um bibliotecário.",
               "Não existe senha de admin: o login é o mesmo do aluno.",
               "Tirar o aluno daqui remove o acesso ao painel na hora."],
        rel=["ra → alunos.ra (CASCADE)"],
        regra="Não existe admin solto: virou bibliotecário, é um <b>aluno</b> com uma linha aqui.",
    ),
    dict(
        nome="configuracoes", rotulo="config da escola", cor="#c9f24c", txt="#12161d", inicial="C",
        sub="Chave-valor com os limites que o painel deixa a escola mudar.",
        json_fonte="GET /api/limites",
        colunas=[
            ("chave", "TEXT", ["PK"], "nome do ajuste"),
            ("valor", "TEXT", ["NN"], "sempre texto"),
        ],
        amostra=["chave", "valor"],
        linhas=[["prazo_emprestimo_dias", "14"], ["limite_livros_por_aluno", "3"],
                ["prazo_preparacao_dias", "2"], ["limite_solicitacoes_pendentes", "2"],
                ["max_renovacoes", "1"]],
        json='''{
  "prazo_emprestimo_dias": 14,
  "limite_livros_por_aluno": 3,
  "prazo_preparacao_dias": 2,
  "limite_solicitacoes_pendentes": 2,
  "max_renovacoes": 1
}''',
        usada_por=["GET /api/limites", "painel admin", "novo empréstimo"],
        notas=["Cinco chaves hoje: prazo de empréstimo, limite de livros, prazo de preparação, limite de solicitações e renovações.",
               "GET /api/limites devolve os valores já convertidos em número.",
               "Solicitação não preparada dentro do prazo vira 'expirada' e libera o exemplar."],
        rel=["sem chave estrangeira — tabela solta"],
        regra="Texto por decisão: quem lê converte. O aluno recebe os limites por <b>GET /api/limites</b>.",
    ),
]


def colorir_json(txt: str) -> str:
    import html, re
    out = html.escape(txt).replace("&quot;", '"')
    out = re.sub(r'"([A-Za-z_][A-Za-z_0-9]*)":', r'<span class="k">"\1"</span>:', out)
    out = re.sub(r"(: )(&quot;)", r'\1<span class="s">\2', out)
    out = re.sub(r'(: )(")([^"]*)(")', r'\1<span class="s">"\3"</span>', out)
    out = re.sub(r"(\s)(-?\d+(?:\.\d+)?)(,?)\b", r'\1<span class="n">\2</span>\3', out)
    for lit in ("null", "true", "false"):
        out = out.replace(f'" {lit}', f'" <span class="n">{lit}</span>').replace(f': {lit}', f': <span class="n">{lit}</span>')
    return out


def card_html(t, idx, total):
    ch = []
    for nome, tipo, badges, note in t["colunas"]:
        cls = {"PK": "pk", "FK": "fk", "UQ": "uq", "NN": "nn", "DF": "df", "CK": "df"}
        bs = "".join(f'<span class="b {cls.get(b,"")}">{b}</span>' for b in badges)
        texto_tipo = tipo + (f"  ·  {note}" if note else "")
        ch.append(f'<div class="col"><span class="nome">{nome}</span>'
                  f'<span class="tipo">{texto_tipo}</span>'
                  f'<span class="badges">{bs}</span></div>')
    cab = "".join(f"<th>{c}</th>" for c in t["amostra"])
    corpo = ""
    for linha in t["linhas"]:
        cels = ""
        for j, v in enumerate(linha):
            cls = "pk" if j == 0 and t["amostra"][0] in ("ra", "id") else ""
            vv = f'<span class="vazio">{v}</span>' if v == "—" else v
            cels += f'<td class="{cls}">{vv}</td>'
        corpo += f"<tr>{cels}</tr>"
    rels = "".join(f"<div>{r}</div>" for r in t["rel"])
    notas = ""
    if t.get("notas"):
        notas = '<div class="notas">' + "".join(f"<div>{n}</div>" for n in t["notas"]) + "</div>"
    compacta = len(t["colunas"]) <= 2
    uso = ""
    if compacta and t.get("usada_por"):
        uso = '<div class="uso"><b>usada por</b>' + "".join(f"<span>{u}</span>" for u in t["usada_por"]) + "</div>"

    tabela = ('<h2 style="border-top:1px solid rgba(29,36,48,.10)">amostra '
              '<span>valores fictícios</span></h2>'
              f'<table><thead><tr>{cab}</tr></thead><tbody>{corpo}</tbody></table>')
    if compacta:
        amostra_esq, amostra_dir = tabela, ""
    else:
        amostra_esq, amostra_dir = "", tabela

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}
.card .ico{{background:{t['cor']};color:{t['txt']}}}</style></head><body>
<div class="card">
  <div class="top"><div><b>Jacoteca</b> · banco de dados</div><div>tabela {idx:02d} / {total:02d}</div></div>
  <div class="titulo">
    <div class="ico">{t['inicial']}</div>
    <div><h1>{t['nome']}</h1><p class="sub">{t['sub']}</p></div>
    <div class="pillbox"><span class="grande">{len(t['colunas'])}</span>{'coluna' if len(t['colunas'])==1 else 'colunas'}</div>
  </div>
  <div class="corpo">
    <div class="painel esq{' compacta' if compacta else ''}"><h2>{t['rotulo']} <span>colunas da tabela</span></h2><div class="cols">{''.join(ch)}</div>{amostra_esq}{uso}{notas}</div>
    <div class="painel">
      {amostra_dir}
      <h2 style="border-top:1px solid rgba(29,36,48,.10)">{t.get('json_titulo', 'como a API devolve')} <span class="forte">{t['json_fonte']}</span></h2>
      <pre>{colorir_json(t['json'])}</pre>
      <div class="aviso">Ilustração do desenho da tabela — nenhum dado real de aluno aparece aqui.</div>
    </div>
  </div>
  <div class="rodape"><div class="rel">{rels}</div><div class="regra">{t['regra']}</div></div>
  <div class="marca-pe">Espaço do J. · database</div>
</div></body></html>"""


# ------------------------------------------------------------------ browser
_pw = None
_br = None


def render(arquivo, nome, w, h):
    global _pw, _br
    if _pw is None:
        _pw = sync_playwright().start()
        _br = _pw.chromium.launch()
    ctx = _br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
    page = ctx.new_page()
    page.goto(pathlib.Path(arquivo).as_uri(), wait_until="load")
    page.wait_for_timeout(700)
    page.screenshot(path=str(OUT / nome))
    ctx.close()
    return OUT / nome


# ------------------------------------------------------------------ diagrama
VIS = {
    "sessoes": [("token_hash", "PK"), ("ra", "FK"), ("criada_em", ""), ("expira_em", ""), ("revogada_em", "")],
    "alunos": [("ra", "PK"), ("nome", ""), ("turma", ""), ("cpf", ""), ("email", ""), ("nascimento", ""),
               ("senha_hash", ""), ("criado_em", "")],
    "admins": [("ra", "PKFK")],
    "livros": [("id", "PK"), ("titulo", ""), ("autor", ""), ("genero", ""), ("ano", ""), ("isbn", ""),
               ("cor", ""), ("total_exemplares", ""), ("disponiveis", ""), ("capa_url", ""),
               ("nota_media", ""), ("+ 4 colunas", "MAIS")],
    "emprestimos": [("id", "PK"), ("livro_id", "FK"), ("aluno_ra", "FK"), ("status", ""), ("data_solicitacao", ""),
                    ("data_emprestimo", ""), ("data_prevista", ""), ("renovacoes", ""), ("+ 5 colunas", "MAIS")],
    "avaliacoes": [("id", "PK"), ("livro_id", "FK"), ("aluno_ra", "FK"), ("nota", ""), ("comentario", ""),
                   ("+ 1 coluna", "MAIS")],
    "configuracoes": [("chave", "PK"), ("valor", "")],
}
GEO = {
    "sessoes": (70, 196, 300),
    "alunos": (70, 420, 330),
    "admins": (70, 712, 300),
    "emprestimos": (640, 250, 330),
    "avaliacoes": (640, 665, 330),
    "livros": (1180, 185, 330),
    "configuracoes": (1225, 790, 285),
}
HDR, RH = 44, 26


def diagrama_html():
    meta = {t["nome"]: t for t in TABELAS}
    sizes, nodes = {}, []
    for nome, cols in VIS.items():
        x, y, w = GEO[nome]
        h = HDR + RH * len(cols)
        sizes[nome] = (x, y, w, h)
        t = meta[nome]
        linhas = ""
        for base, flag in cols:
            k, cls = "", "nr"
            if flag == "PK":
                k, cls = '<span class="k">PK</span>', "nr pk"
            elif flag == "FK":
                k, cls = '<span class="k f">FK</span>', "nr fk"
            elif flag == "PKFK":
                k, cls = '<span class="k fp">PK · FK</span>', "nr fk"
            elif flag == "MAIS":
                k, cls = "", "nr mais"
            linhas += f'<div class="{cls}"><span>{base} {k}</span></div>'
        nodes.append(
            f'<div class="node" style="left:{x}px;top:{y}px;width:{w}px">'
            f'<div class="nh" style="background:{t["cor"]};color:{t["txt"]}"><i></i>{nome}</div>{linhas}</div>')

    def ponto(n, lado, desloca=0.5):
        x, y, w, h = sizes[n]
        return {"r": (x + w, y + h * desloca), "l": (x, y + h * desloca),
                "t": (x + w / 2, y), "b": (x + w / 2, y + h)}[lado]

    def edge(a, la, b, lb, ka=0.55, kb=0.55, wa=0.5, wb=0.5):
        x1, y1 = ponto(a, la, wa)
        x2, y2 = ponto(b, lb, wb)
        d = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5
        dx, dy = x2 - x1, y2 - y1
        c1 = {"r": (x1 + d * ka, y1), "l": (x1 - d * ka, y1), "t": (x1, y1 - d * ka), "b": (x1, y1 + d * ka)}[la]
        c2 = {"r": (x2 + d * kb, y2), "l": (x2 - d * kb, y2), "t": (x2, y2 - d * kb), "b": (x2, y2 + d * kb)}[lb]
        cor = "rgba(29,36,48,.45)"
        return (f'<path d="M{x1},{y1} C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {x2},{y2}" fill="none" '
                f'stroke="{cor}" stroke-width="2.4" stroke-linecap="round"/>'
                f'<circle cx="{x1}" cy="{y1}" r="4.5" fill="#f6efe2" stroke="{cor}" stroke-width="2.2"/>'
                f'<circle cx="{x2}" cy="{y2}" r="4.5" fill="{cor}"/>')

    caminhos = "".join([
        edge("sessoes", "b", "alunos", "t", 0.45, 0.45),
        edge("admins", "t", "alunos", "b", 0.45, 0.45),
        edge("alunos", "r", "emprestimos", "l", 0.62, 0.62, 0.28),
        edge("alunos", "r", "avaliacoes", "l", 0.45, 0.45, 0.80),
        edge("livros", "l", "emprestimos", "r", 0.55, 0.55, 0.42),
        edge("livros", "b", "avaliacoes", "t", 0.55, 0.55, 0.55),
    ])

    rotulos = [
        ("1 aluno · N sessões", 250, 378),
        ("1 aluno · 0..1 bibliotecário", 250, 682),
        ("1 aluno · N empréstimos", 418, 452),
        ("1 livro · N empréstimos", 1002, 222),
        ("1 aluno · N avaliações", 418, 566),
        ("1 livro · N avaliações", 1130, 610),
        ("sem ligação", 1225, 760),
    ]
    rots = "".join(f'<div class="ntxt" style="left:{x}px;top:{y}px">{t}</div>' for t, x, y in rotulos)

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="diag">
  <svg class="linhas" width="1600" height="1040">{caminhos}</svg>
  <div class="dhead"><div><b>Jacoteca</b> · banco de dados</div><div>modelo relacional · 7 tabelas</div></div>
  <div class="dtitle"><h1>O acervo em sete tabelas</h1>
    <p>Aluno, livro e empréstimo no centro; avaliação, sessão, bibliotecário e configuração em volta.</p></div>
  {rots}
  {''.join(nodes)}
  <div class="como-ler">
    <b>como ler</b>
    <div><span class="k">PK</span> chave primária — identifica a linha</div>
    <div><span class="k f">FK</span> chave estrangeira — aponta para outra tabela</div>
    <div><span class="dot"></span> etiqueta na linha = cardinalidade (1 aluno : N empréstimos)</div>
    <div><span class="dot"></span> CASCADE apaga junto · RESTRICT impede apagar</div>
  </div>
  <div class="legenda"><span><i></i>ligação entre tabelas</span><span>SQLite · Jacoteca · jacoteca.jaconias.uk</span></div>
</div></body></html>"""


if __name__ == "__main__":
    total = len(TABELAS)
    for i, t in enumerate(TABELAS, 1):
        html = card_html(t, i, total)
        arq = BASE / f"card-{t['nome']}.html"
        arq.write_text(html, encoding="utf-8")
        print("ok", render(arq, f"{i:02d}-{t['nome']}.png", 1400, 950).name)
    arq = BASE / "diagrama.html"
    arq.write_text(diagrama_html(), encoding="utf-8")
    print("ok", render(arq, "00-diagrama-banco.png", 1600, 1040).name)
    if _pw:
        _pw.stop()
