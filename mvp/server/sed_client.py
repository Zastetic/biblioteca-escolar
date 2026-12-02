"""
Cliente SED (Secretaria Digital SP) — validação de credenciais.

MVP: por padrão roda em modo MOCK (SED_ENABLED != "true"), validando contra
alunos seed no banco local — o sistema funciona de ponta a ponta sem rede.

Produção: SED_ENABLED=true → valida na API real da SED:
  POST https://sedintegracoes.educacao.sp.gov.br/saladofuturobffapi/credenciais/api/LoginCompletoToken
  (mesmo fluxo do autoava — ver DOCUMENTACAO.md seção 2)

Quando o login vier do anti-bot Cloudflare (Turnstile), o token é validado
em main.py ANTES desta chamada.
"""
import json
import logging
import os
import re
import time

import db

log = logging.getLogger("biblio.sed")

SED_ENABLED = os.environ.get("SED_ENABLED", "false").lower() == "true"
# Chave de assinatura da SED — NUNCA versionada. Vem do ambiente (mvp/.env, ver .env.example).
SED_SUBSCRIPTION_KEY = os.environ.get("SED_SUBSCRIPTION_KEY", "")
SED_URL = "https://sedintegracoes.educacao.sp.gov.br/saladofuturobffapi/credenciais/api/LoginCompletoToken"
# Declaração de matrícula (dá escola, ensino, turma/série e turno). Exige a sessão `sf_sid`
# que o LoginCompletoToken devolve em Set-Cookie — por isso o login passou a usar requests.Session.
UA_SED = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36")
MATRICULA_URL = ("https://sedintegracoes.educacao.sp.gov.br/saladofuturobffapi/ncaapi"
                 "/api/DeclaracaoMatriculaSF/Matriculas")
SED_TIMEOUT = float(os.environ.get("SED_TIMEOUT", "8"))

# Escola que este site atende — de propósito no código, não em tabela de configuração.
# A SED entrega o nome em caixa alta na declaração de matrícula ("JACONIAS LEITE DA SILVA
# PASTOR"); quem é de outra escola entra pela SED mas NÃO entra aqui. Para atender mais de
# uma escola, troque por uma lista/variável de ambiente (ESCOLA_DA_BIBLIOTECA).
ESCOLA_DA_BIBLIOTECA = os.environ.get("ESCOLA_DA_BIBLIOTECA", "JACONIAS LEITE DA SILVA PASTOR")


def _json_bom(resp) -> dict:
    """JSON tolerante ao BOM: a resposta da NCAAPI vem com UTF-8 BOM e `resp.json()` estoura."""
    texto = resp.content.decode("utf-8-sig", errors="replace")
    try:
        dados = json.loads(texto)
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def corpo_json(resp) -> dict:
    """Corpo da resposta como dict (a SED às vezes responde sem JSON)."""
    try:
        dados = resp.json()
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def mensagem_de_recusa(status_code: int, motivo: str) -> str:
    """Traduz a recusa da SED mostrando o motivo real em vez de culpar sempre o RA/senha.

    - 401 = credencial errada (mensagem genérica DE PROPÓSITO: não revela qual dos dois).
    - 403 = a SED ACEITOU a credencial e recusou a conta ("Usuário não pertence a rede
      estadual!"). Isso acontece em janelas na SED e para contas sem matrícula ativa — quem
      barrou foi a SED, não o RA/senha; esconder isso atrás de "RA ou senha incorretos" faz o
      aluno (e o dono) caçar erro na senha por horas.
    """
    if status_code == 401:
        return "RA/RG ou senha incorretos. Confira os dados e tente novamente."
    if status_code == 403:
        return (f"A Secretaria Digital recusou esta conta ({motivo or 'acesso negado'}). "
                "A senha foi aceita — o bloqueio vem da SED. Tente de novo em alguns minutos; "
                "se persistir, procure a escola.")
    if status_code == 429:
        return "A Secretaria Digital está limitando os acessos. Tente novamente em alguns minutos."
    return ("A Secretaria Digital recusou o acesso no momento. "
            "Tente novamente em alguns minutos.")



# ---------------------------------------------------------------------------
# Quem entra: aluno com RA, professor/servidor com RG
# ---------------------------------------------------------------------------
# A SED usa dois usuários no MESMO login (Portal de Atendimento, artigo SED-01439):
#   aluno     → "<RA>sp"            (ex.: 123456789sp)
#   servidor  → "rg<RG>sp"          (ex.: RG 12.345.678-9 → rg123456789sp)
# Medido em 02/12/2026: o LoginCompletoToken aceita os dois formatos — o `rg...sp` volta
# 401 de credencial ("Usuário ou senha incorretos"), não recusa de formato. Então a mesma
# rota valida aluno e professor; o que muda é o usuário enviado e o que se faz com a
# resposta (professor não tem matrícula → não busca turma).
PREFIXO_RG = "rg"


def _limpo(ident: str) -> str:
    """Identidade sem pontos, traços, barras e espaços, em minúscula."""
    return re.sub(r"[\s.\-/\\]", "", str(ident or "")).lower()


def _digitos(ident: str) -> str:
    """Só os dígitos do RA/RG, sem prefixo `rg`, sem sufixo `sp` e sem zeros à esquerda."""
    limpo = _limpo(ident)
    if limpo.endswith("sp"):
        limpo = limpo[:-2]
    if limpo.startswith(PREFIXO_RG):
        limpo = limpo[len(PREFIXO_RG):]
    return limpo.lstrip("0")


def eh_professor(ident: str) -> bool:
    """O professor digita o usuário da SED com o prefixo `rg` — é isso que o distingue."""
    return _limpo(ident).startswith(PREFIXO_RG)


def so_digitos(ident: str) -> bool:
    """Identidade numérica pura (RA ou RG digitado sem o prefixo `rg`)."""
    return bool(_digitos(ident)) and _digitos(ident).isdigit()


def normalize_ra(ra: str) -> str:
    """RA como a SED espera no `user` do login (sufixo 'sp' garantido, resto como digitado)."""
    ra = ra.strip()
    return ra if ra.lower().endswith("sp") else f"{ra}sp"


def chave_aluno(ident: str) -> str:
    """Chave canônica da pessoa no banco — UMA por pessoa, não uma por jeito de digitar.

    Aluno: '555666777', '555666777sp' e '000555666777sp' → '555666777sp'.
    Professor: 'rg112233445', 'RG 112.233.445', 'rg112233445sp' → 'rg112233445sp'.
    O prefixo `rg` é o que separa professor de aluno e é preservado na chave.
    É essa chave que vai para `alunos.ra`, `sessoes.ra` e `admins.ra` (as três têm FK/cascade).
    """
    digitos = _digitos(ident)
    if not digitos:
        return ""
    return f"{PREFIXO_RG}{digitos}sp" if eh_professor(ident) else f"{digitos}sp"


def normalize_usuario(ident: str) -> str:
    """`user` enviado à SED. Hoje é a mesma string da chave canônica (aluno <RA>sp / rg<RG>sp)."""
    return chave_aluno(ident)


def _candidatos(ident: str) -> list[str]:
    """Usuários a tentar, na ordem.

    Quem digita só números pode ser aluno (RA) ou professor (RG sem o prefixo `rg`); o
    primeiro palpite é o RA e o segundo é o RG. Quem digita `rg...` já está identificado.
    """
    chave = chave_aluno(ident)
    if not chave:
        return []
    if not eh_professor(ident) and so_digitos(ident):
        return [chave, f"{PREFIXO_RG}{_digitos(ident)}sp"]
    return [chave]


def validar_credenciais(ra: str, senha: str) -> dict:
    """
    Retorna {"ra", "nome", "turma", "tipo"} se válido (ra = chave canônica). Lança ValueError.
    """
    ra = ra.strip()
    if SED_ENABLED:
        return _validar_sed(ra, senha)
    return _validar_mock(ra, senha)


def normalizar_nome(nome: str) -> str:
    """'MARIA DA SILVA SOUZA' -> 'Maria da Silva Souza'"""
    partes = [p.lower().capitalize() for p in str(nome).strip().split()]
    prepos = {"Da", "De", "Do", "Das", "Dos", "E"}
    return " ".join(p if p not in prepos else p.lower() for p in partes)


def _validar_mock(ra: str, senha: str) -> dict:
    """Modo mock (dev offline). Procura pela chave canônica e, se não achar, pelo RA cru
    (os alunos seed do banco estão gravados sem o sufixo 'sp').

    A senha NÃO vem do banco: é conferida contra as credenciais fictícias de `db.SENHAS_MOCK`
    (ver decisão de LGPD em db.py). O banco só empresta nome, turma e o tipo (aluno/professor).
    """
    conn = db.conectar()
    try:
        for chave in _candidatos(ra):
            row = conn.execute(
                "SELECT ra, nome, turma, tipo FROM alunos WHERE ra IN (?, ?)",
                (chave, ra),
            ).fetchone()
            if row and db.senha_mock_confere(row["ra"], senha):
                return {"ra": row["ra"], "nome": row["nome"], "turma": row["turma"],
                        "tipo": row["tipo"] or "aluno"}
    finally:
        conn.close()
    raise ValueError("RA/RG ou senha incorretos. Confira os dados e tente novamente.")


def _validar_sed(ra: str, senha: str) -> dict:
    """
    Valida na SED real via LoginCompletoToken (sedintegracoes).
    Sucesso (200) -> token JWT (24h) + DadosUsuario (nome, CPF, email, nascimento).
    Credencial inválida -> HTTP 401. Em sucesso, cria/atualiza o espelho da pessoa.
    """
    candidatos = _candidatos(ra)
    if not candidatos:
        raise ValueError("Informe o RA (aluno) ou o RG (professor).")

    if not SED_SUBSCRIPTION_KEY:
        raise ValueError("SED_SUBSCRIPTION_KEY não configurada (defina em mvp/.env).")

    import requests  # import local: dependência opcional no modo mock

    sessao = requests.Session()
    sessao.headers.update({"User-Agent": UA_SED})
    resp = None
    usuario = candidatos[0]
    for indice, usuario in enumerate(candidatos):
        try:
            resp = sessao.post(
                SED_URL,
                json={"user": usuario, "senha": senha},
                headers={
                    "Accept": "application/json, text/plain, */*",
                    "Content-Type": "application/json",
                    "Ocp-Apim-Subscription-Key": SED_SUBSCRIPTION_KEY,
                    "User-Agent": UA_SED,
                },
                timeout=SED_TIMEOUT,
            )
        except requests.RequestException:
            raise ValueError("Serviço da Secretaria Digital indisponível. Tente novamente em instantes.")
        if resp.status_code == 200:
            break
        # Só 401 (credencial) justifica tentar o outro formato: 403 é a conta recusada
        # pela SED e 429/5xx são indisponibilidade — insistir não muda nada.
        if resp.status_code != 401 or indice == len(candidatos) - 1:
            corpo = corpo_json(resp)
            motivo = str(corpo.get("statusRetorno") or "").strip()
            # Nunca loga a senha; o usuário + status já bastam para correlacionar com o relato.
            log.warning("SED recusou o login: HTTP %s statusRetorno=%r user=%s",
                        resp.status_code, motivo, usuario)
            raise ValueError(mensagem_de_recusa(resp.status_code, motivo))

    dados = corpo_json(resp)
    if not dados.get("token"):
        raise ValueError("Resposta inesperada da Secretaria Digital. Tente novamente.")

    professor = usuario.startswith(PREFIXO_RG)
    tipo = "professor" if professor else "aluno"
    if professor and usuario != candidatos[0]:
        log.info("login de professor pelo RG (o usuário digitou só os números)")

    du = dados.get("DadosUsuario") or {}
    # Professor não tem matrícula: a declaração de matrícula devolveria lista vazia e a
    # turma não faz sentido para ele. Só o aluno busca a série.
    if professor:
        turma, escola = "", ""
    else:
        info = _matricula(sessao, str(du.get("CD_USUARIO") or ""))
        turma, escola = info.get("turma", ""), info.get("escola", "")
        # Escola errada não entra: a Jacoteca é a biblioteca de UMA escola (nome no topo deste
        # módulo). Se a SED não informou a escola, não há como comparar e o login segue.
        if not escola_confere(escola):
            log.warning("login recusado: escola %r fora de %r (user=%s)",
                        escola, ESCOLA_DA_BIBLIOTECA, usuario)
            raise ValueError(
                f"Esta conta é da escola {_escola_bonita(escola) or 'informada pela SED'}. "
                f"A Jacoteca atende só a {_escola_bonita(ESCOLA_DA_BIBLIOTECA)}."
            )
    nome = normalizar_nome(du.get("NAME") or (f"Professor {_digitos(usuario)}" if professor
                                             else f"Aluno {ra}"))

    # LGPD (art. 6, III — minimização): a SED devolve CPF, e-mail e data de nascimento, mas
    # o site NÃO usa nenhum dos três em nenhuma tela ou regra. Campo sem finalidade não é
    # gravado. Só ficam RA/RG, nome, tipo e turma — o necessário para o empréstimo funcionar.
    conn = db.conectar()
    try:
        conn.execute(
            """INSERT INTO alunos (ra, nome, turma, tipo)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(ra) DO UPDATE SET
                 nome = excluded.nome,
                 turma = CASE WHEN excluded.turma <> '' THEN excluded.turma ELSE alunos.turma END,
                 tipo = excluded.tipo,
                 senha_hash = ''""",
            (usuario, nome, turma, tipo),
        )
        conn.commit()
    finally:
        conn.close()
    return {"ra": usuario, "nome": nome, "turma": turma, "tipo": tipo}


def _formatar_turma(bruta: str) -> str:
    """'6082 - DESENVOLVIMENTO DE SISTEMAS - 3ª SERIE B MANHA ANUAL' -> '3ª série B · Manhã'."""
    texto = " ".join(str(bruta or "").upper().split())
    if not texto:
        return ""
    import re as _re

    serie = ""
    m = _re.search(r"\b(\d+)\s*[ªA]?\s*S[EÉ]RIE\s*([A-Z])?", texto)
    if m:
        serie = f"{m.group(1)}ª série" + (f" {m.group(2)}" if m.group(2) else "")
    else:
        m = _re.search(r"\b(\d+)\s*[ºO]\s*ANO\s*([A-Z])?", texto)
        if m:
            serie = f"{m.group(1)}º ano" + (f" {m.group(2)}" if m.group(2) else "")
    turno = ""
    for chave, rotulo in (("MANHA", "Manhã"), ("TARDE", "Tarde"), ("NOITE", "Noite"),
                          ("INTEGRAL", "Integral")):
        if chave in texto:
            turno = rotulo
            break
    partes = [p for p in (serie, turno) if p]
    return " · ".join(partes) if partes else " ".join(str(bruta or "").split())[:40]


def _escola_bonita(nome: str) -> str:
    """'EE PROFESSOR ANTONIO ALVES' -> 'EE Professor Antonio Alves' (siglas curtas ficam em caixa alta)."""
    partes = []
    for pedaco in str(nome or "").split():
        baixa = pedaco.lower()
        if baixa in ("da", "de", "do", "das", "dos", "e"):
            partes.append(baixa)
        elif len(pedaco) <= 3:
            partes.append(pedaco.upper())
        else:
            partes.append(pedaco.capitalize())
    return " ".join(partes)


def _normalizar_escola(texto: str) -> str:
    """'E.E. Prof. Jacônias' -> 'EEPROFJACONIAS' (só A-Z e 0-9, sem acento)."""
    import unicodedata

    sem_acento = unicodedata.normalize("NFD", str(texto or ""))
    sem_acento = "".join(c for c in sem_acento if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]", "", sem_acento.upper())


def escola_confere(escola: str) -> bool:
    """A escola do aluno é a desta biblioteca?

    Comparação por conteúdo nos dois sentidos, sem acento/pontuação/caixa: serve tanto para
    `ESCOLA_DA_BIBLIOTECA` completo quanto para um pedaço ("JACONIAS"). String vazia = a SED
    não informou a escola — nesse caso NÃO barra (fail-open): sem o dado não há o que comparar.
    """
    atual = _normalizar_escola(escola)
    if not atual:
        return True
    esperada = _normalizar_escola(ESCOLA_DA_BIBLIOTECA)
    return bool(esperada) and (esperada in atual or atual in esperada)


def _matricula(sessao, cd_usuario: str) -> dict:
    """Turma/série e escola da declaração de matrícula, usando a sessão do login.

    Falha em silêncio (devolve {}) — turma é enfeite e escola não pode derrubar o login por
    instabilidade da SED; quem decide o que fazer com vazio é `_validar_sed`.
    `codigoAluno` NÃO é o CD_USUARIO: medido em 3 contas, é o CD_USUARIO sem o último dígito.
    """
    if not cd_usuario or not SED_SUBSCRIPTION_KEY:
        return {}
    codigo = cd_usuario[:-1]
    cabecalhos = {
        "Accept": "application/json, text/plain, */*",
        "Ocp-Apim-Subscription-Key": SED_SUBSCRIPTION_KEY,
        "Origin": "https://saladofuturo.educacao.sp.gov.br",
        "Referer": "https://saladofuturo.educacao.sp.gov.br/",
        "X-Product-Name": "SalaDoFuturo",
        # sem UA de navegador o gateway da NCAAPI responde 403 com uma pagina HTML de erro
        "User-Agent": UA_SED,
    }
    ano = time.strftime("%Y")
    for ano_letivo in (ano, str(int(ano) - 1)):
        try:
            r = sessao.get(MATRICULA_URL, params={"anoLetivo": ano_letivo, "codigoAluno": codigo},
                           headers=cabecalhos, timeout=SED_TIMEOUT)
            if r.status_code != 200:
                continue
            matriculas = (_json_bom(r).get("Matriculas") or [])
            if not matriculas:
                continue
            ativa = next((m for m in matriculas if str(m.get("situacaoAluno", "")).lower() == "ativo"),
                         matriculas[0])
            return {
                "turma": _formatar_turma(ativa.get("turma", "")),
                "escola": " ".join(str(ativa.get("escola") or "").split()),
            }
        except Exception:
            continue
    return {}


def _turma_da_matricula(sessao, cd_usuario: str) -> str:
    """Só a turma formatada (compatibilidade com quem chama a versão antiga)."""
    return _matricula(sessao, cd_usuario).get("turma", "")
