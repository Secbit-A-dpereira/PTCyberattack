#!/usr/bin/env python3
"""Campos estruturados + timeline "como se desenrolou" do PTCyberattack.

Enriquece cada incidente do data.json com:
  actor         grupo reivindicante, "não reivindicado" ou "desconhecido"
  dataExposure  {status: confirmado|alegado|sem_evidencia|desconhecido,
                 categories: [dados pessoais|dados financeiros|credenciais|outros dados]}
  defacement    true/false
  disclosedOn   data de divulgação (ISO) quando difere da data do ataque, senão null
  updatedOn     última atualização conhecida do caso (ISO)
  sources       [{name, url, type, position}] — tipo e posição face ao caso
  timeline      [{date (ISO), text}] — passos datados "como se desenrolou"

Idempotente e conservador: deriva dos campos/resumos existentes, nunca inventa
passos nem datas. Valores já presentes (curados à mão ou por corridas futuras)
são preservados — só preenche o que falta. Timelines ricas curadas abaixo vêm
exclusivamente de datas/factos já registados nos resumos do data.json.

Uso: python3 campos-estruturados.py [--recompute-exposure]   (antes de gerar-paginas-caso.py)
"""
import argparse
import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"])}

ACTORS = [
    ("SafePay", r"SafePay"), ("ShinyHunters", r"ShinyHunters"),
    ("Qilin", r"\bQilin\b"), ("The Gentlemen", r"The Gentlemen"),
    ("Nova", r"grupo Nova\b"), ("Panzer", r"grupo Panzer\b"),
    ("Islanders New Generation Cartel", r"Islanders New Generation Cartel"),
    ("n0n", r"grupo n0n\b"), ("Rhysida", r"\bRhysida\b"),
    ("Booba Project", r"Booba Project"), ("Settra", r"grupo Settra\b"),
    ("Unsafe", r"grupo Unsafe\b"),
    ("Gothic Panda", r"Gothic Panda|Panda_Gótico|GOTHIC PANDA"),
]

# tipo de fonte por nome (substring, minúsculas)
SOURCE_TYPES = [
    ("monitor de ransomware", ["socradar", "ransomware.live", "dexpose", "offcept",
                               "zone-h", "threatmap", "siberpol", "grayscaleinsight"]),
    ("fórum/venda de dados", ["leak.pt", "have i been pwned"]),
    ("comunicado da entidade", ["comunicado", "post-mortem", "aviso oficial"]),
    ("imprensa especializada", ["tugatech", "pplware", "cibersegurança.pt",
                                "ciberseguranca.pt", "ctrlshift", "itjobs", "techbit",
                                "dupin", "crime", "ca notícias", "matt", "compara"]),
    ("imprensa local", ["diário de leiria", "diário as beiras", "voz da planície",
                        "braga tv", "felgueiras magazine", "terra ruiva",
                        "notícias de águeda"]),
    ("autoridade", ["portal do governo"]),
    ("imprensa nacional", ["público", "expresso", "observador", "renascença", "rtp",
                           "sábado", "eco", "correio da manhã", "now", "tvi",
                           "jornal de negócios", "notícias ao minuto", "m80",
                           "executive digest", "lusa"]),
]

# fontes adicionais curadas (sem URL quando só há declarações registadas no resumo)
EXTRA_SOURCES = {
    73: [{"name": "Fidelidade (declarações registadas a 24 dez)", "url": None,
          "type": "comunicado da entidade", "position": "contradiz"}],
    53: [{"name": "moey! (declarações registadas)", "url": None,
          "type": "comunicado da entidade", "position": "contradiz"}],
    3: [{"name": "Have I Been Pwned", "url": None,
         "type": "fórum/venda de dados", "position": "corrobora"}],
}

# timelines ricas curadas — só datas/factos já nos resumos
TIMELINES = {
    73: [("2026-12-16", "O grupo n0n lista anonimamente uma «Company #396» no seu site de fugas."),
         ("2026-12-23", "O grupo nomeia a Fidelidade, alegando exfiltração de sinistros de saúde, faturas de prémios, mandatos bancários e registos de veículos, com prazo de divulgação a 29 dez."),
         ("2026-12-24", "A Fidelidade confirma ter sido contactada pelo grupo, abre investigação e diz não ter encontrado indícios de acesso não autorizado nem de divulgação."),
         ("2026-12-29", "Prazo alegado pelo grupo para divulgar os dados.")],
    91: [("2026-12-21", "Comunicado do CINEL: terceiros exploraram uma vulnerabilidade no portal de formação e extraíram dados de formandos (podendo incluir CC, NIF, NISS e IBAN)."),
         ("2026-12-22", "CNPD notificada; reporte ao CERT.PT/CNCS e comunicação à Polícia Judiciária.")],
    50: [("2026-12-20", "Ciberataque detetado pelos sistemas internos da CGD; site, app e homebanking suspensos por precaução, cartões e Multibanco a funcionar."),
         ("2026-12-21", "Ataque confirmado publicamente; sem indícios, até agora, de dados ou contas de clientes comprometidos.")],
    62: [("2026-12-15", "Revelado o ataque à OutSystems: cópias de segurança com dados de cerca de 28 mil pessoas e projetos científicos do Conselho de Investigação da Noruega comprometidas; os ficheiros deveriam ter sido eliminados em setembro.")],
    79: [("2026-12-24", "A TopAtlântico avisa os clientes por email de um incidente num fornecedor de transferes e atividades turísticas, com possível acesso a dados pessoais e informações de reservas.")],
    78: [("2026-12-24", "Revelado o incidente numa plataforma externa do Banco Credibom: nome, contactos, NIF e rendimento de utilizadores do simulador poderão ter sido acedidos. O banco diz ter resolvido o incidente e notificado as autoridades.")],
    47: [("2026-12-14", "Acesso não autorizado identificado a dados de acesso da área de cliente da Dominios.pt."),
         ("2026-12-15", "Clientes avisados; passwords e configuração 2FA invalidadas.")],
    3: [("2026-04-27", "Os CTT confirmam a exposição externa de dados de contacto associados à rede de cacifos Locky, com o CNCS notificado. Um fórum alega mais de 1 milhão de registos; o Have I Been Pwned cataloga 468 mil emails únicos — o volume total continua alegação.")],
    2: [("2026-03-17", "Ransomware do grupo SafePay atinge a Navigator (data aproximada)."),
        ("2026-04-16", "Caso revelado; dados de trabalhadores, atas e contratos publicados na dark web.")],
    4: [("2026-04-29", "Ataque à Instructure (plataforma Canvas), reivindicado pelo ShinyHunters; a Universidade Europeia notifica a CNPD."),
        ("2026-05-07", "O ShinyHunters volta a atacar a plataforma.")],
    10: [("2026-06-06", "Ataque de ransomware à Santa Casa da Misericórdia de Santo Tirso durante o fim de semana; consultas externas afetadas."),
         ("2026-06-08", "Ataque detetado."),
         ("2026-06-16", "O grupo Qilin reivindica o ataque.")],
    12: [("2026-07-06", "Ransomware nos sistemas internos do Metro Mondego; serviço continua, com aviso de cópia provável de dados de titulares de passe."),
         ("2026-07-16", "O grupo The Gentlemen reivindica o ataque.")],
    15: [("2026-07-20", "Ransomware com exfiltração de emails e de pelo menos uma base de dados da Universidade de Aveiro (data de notificação registada)."),
         ("2026-07-29", "Ataque anunciado publicamente.")],
    16: [("2026-07-31", "Ataque «de elevada complexidade» detetado a 13 empresas do Grupo Águas de Portugal; abastecimento não afetado."),
         ("2026-08-04", "Ataque confirmado publicamente.")],
    30: [("2026-11-14", "Portal de serviços do IMT instável."),
         ("2026-11-19", "O IMT confirma «vários ciberataques» e suspende serviços, sem indícios de exfiltração.")],
    43: [("2026-12-07", "Página da Plataforma Digital da Justiça desfigurada durante a noite com a assinatura Gothic Panda; CNCS e PJ investigam."),
         ("2026-12-09", "Plataforma reposta; ministério diz que o Citius não foi afetado e não há indícios de acesso a dados pessoais.")],
    44: [("2026-12-08", "Ataque à EPAL reivindicado pelo Islanders New Generation Cartel."),
         ("2026-12-10", "A EPAL admite acesso a dados de trabalhadores e clientes; abastecimento e qualidade da água sem impacto.")],
    42: [("2026-12-07", "Cinco sites da Biblioteca Nacional no mesmo servidor alterados pelo Panda_Gótico (catálogo, PORBASE, Depósito Legal, ISSN, ISMN)."),
         ("2026-12-07", "A BNP confirma depois intrusão e acesso não autorizado a servidores, sem alterações a registos bibliográficos.")],
    60: [("2026-12-17", "Utilizador reporta uma autenticação que não fez no Autenticação.gov."),
         ("2026-12-19", "ARTE, com o CNCS, corrige a falha de madrugada e encerra por precaução todas as sessões ativas; sem indícios de acesso indevido a dados pessoais.")],
    74: [("2026-12-23", "IKEA avisa por email clientes em Portugal: ciberataque ao fornecedor de avaliações Yotpo, com dados de clientes acedidos e transferidos sem autorização; fuga dada como contida e autoridades notificadas.")],
    76: [("2026-12-19", "Ciberataque à GoFit expõe dados de identificação, contactos, moradas, emails, datas de nascimento e cópias de cartões de cidadão de clientes; empresa bloqueia novos acessos e comunica à CNPD.")],
    80: [("2026-12-23", "Confirmado o incidente no fornecedor da plataforma de gestão comercial dos SMAS de Leiria; dados de clientes poderão ter sido acedidos, sem confirmação de exfiltração; CNPD comunicada.")],
    77: [("2026-12-23", "Endesa bloqueia por precaução o acesso à My Endesa após incidente num fornecedor tecnológico; sem sinais de acesso indevido a dados de clientes.")],
    72: [("2026-12-09", "Atividade maliciosa em servidores da Vimágua com dados pessoais de clientes (9–10 dez)."),
         ("2026-12-10", "Vimágua confirma a atividade maliciosa; acesso ou extração de dados não confirmado nem excluído; SIG isolado, investigação forense e notificação à CNPD.")],
    49: [("2026-12-20", "Site da Proteção Civil dos Açores desfigurado às 08:00 locais e reposto cerca das 08:45; sem indícios de dados pessoais sensíveis comprometidos.")],
    84: [("2026-06-22", "Página oficial de Facebook da Junta de Freguesia de Águeda tomada; junta emite aviso urgente para não interagir com a página."),
         ("2026-09-01", "Em setembro, a junta anuncia nova página oficial.")],
}

UPDATED = {73: "2026-12-24", 91: "2026-12-22", 50: "2026-12-21", 44: "2026-12-10",
           47: "2026-12-15", 60: "2026-12-19", 43: "2026-12-09", 16: "2026-08-04",
           15: "2026-07-29", 30: "2026-11-19", 10: "2026-06-16", 12: "2026-07-16",
           2: "2026-04-16", 4: "2026-05-07"}

# exposição de dados curada para casos ambíguos ou contestados
DATA_EXPOSURE_OVERRIDES = {
    14: {"status": "desconhecido", "categories": []},
    19: {"status": "confirmado", "categories": ["outros dados"]},
    23: {"status": "desconhecido", "categories": []},
    25: {"status": "desconhecido", "categories": []},
    26: {"status": "desconhecido", "categories": []},
    27: {"status": "desconhecido", "categories": []},
    28: {"status": "confirmado", "categories": ["dados pessoais"]},
    42: {"status": "desconhecido", "categories": []},
    72: {"status": "sem_evidencia", "categories": []},
    77: {"status": "sem_evidencia", "categories": []},
    80: {"status": "sem_evidencia", "categories": []},
    89: {"status": "desconhecido", "categories": []},
    90: {"status": "desconhecido", "categories": []},
}


def actor_of(c):
    text = f"{c['attackType']} {c['summary']}"
    for name, pat in ACTORS:
        if re.search(pat, text):
            return name
    if c["status"] == "por_confirmar":
        return "desconhecido"
    return "não reivindicado"


def _heuristic_exposure_of(c):
    s = c["summary"].lower()
    at = c.get("attackType", "").lower()
    s_clean = re.sub(r"\bem (?:seu )?nome\b", "", s)
    s_clean = re.sub(r"\b(?:email|telefones?|comunicações)[^.;]*\bem baixo\b", "", s_clean)
    s_clean = re.sub(r"\bfotografias? do site\b", "", s_clean)
    s_clean = re.sub(r"\bcontas? de email\b[^.;]*\busadas? para enviar\b", "", s_clean)
    s_clean = re.sub(r"\b(?:emails?|mensagens) fraudulent[ao]s?\b", "", s_clean)
    s_clean = re.sub(r"\bnão abrirem emails?\b", "", s_clean)
    s_clean = re.sub(r"\bsem passwords?(?: nem pagamentos?)?\b", "", s_clean)

    cats = []
    if re.search(r"dados pessoais|dados de (?:clientes|trabalhadores|utentes|alunos|formandos|"
                 r"apostadores|utilizadores|titulares|pacientes|contacto|"
                 r"um grupo reduzido de clientes)|\bnomes?\b|\bnif\b|"
                 r"cart(?:ão|ões) de cidadão|\bcc\b|\bmoradas?\b|\bemails?\b|\btelefones?\b|\bcontactos\b|"
                 r"datas? de nascimento|\bfotografias?\b|grupo sanguíneo|n\.º de utente|"
                 r"registos de (?:clientes|pacientes)|mil clientes", s_clean):
        cats.append("dados pessoais")
    if re.search(r"\biban\b|mandatos bancários|\bfaturas\b|rendimento|financeir|contabilístic|"
                 r"sinistros de saúde", s_clean):
        cats.append("dados financeiros")
    if re.search(r"credencia|password|\btoken\b", s_clean):
        cats.append("credenciais")
    if re.search(r"documentos internos|\bcontratos\b|\batas\b|código-fonte|dados internos|"
                 r"dados sap|logística|projetos científicos|registos de veículos", s_clean):
        cats.append("outros dados")

    no_evidence = bool(re.search(
        r"sem (?:indícios|sinais|evidência|confirmação de exfiltração)|"
        r"não (?:houve|foram|há) (?:dados|indícios)|"
        r"não ter (?:encontrado|identificado)(?:, até ao momento,)? (?:indícios|sinais)|"
        r"acesso ou extração de dados não confirmado|"
        r"sem acesso a dados|sem intrusão nem acesso|não refere exfiltração|"
        r"sem perda ou roubo|dados (?:dos clientes )?estão seguros", s))

    s_exp = re.sub(r"acesso (?:indevido|não autorizado|externo) a servidores\b", "", s_clean)
    s_exp = re.sub(r"acesso externo indevido durante a noite\b", "", s_exp)
    exposed = bool(re.search(
        r"expost|exposiç|acesso (?:indevido|não autorizado|externo)|aceder a dados|"
        r"extraí|extraç|cópia de dados|roub|publicad|exfiltra|venda de|à venda|vender|"
        r"descarregado|obtido|comprometid|divulgaç", s_exp))

    if "defacement" in at and not re.search(
            r"exfiltra|fuga de dados|dados pessoais|extraí|roub|venda de|à venda|publicad", s_clean):
        exposed = False
        cats = []

    if no_evidence and c["status"] == "confirmado" and not (
            exposed and re.search(r"admitiu|confirmou[^.;]*acesso|exposição", s)):
        return {"status": "sem_evidencia", "categories": []}
    if exposed or cats:
        status = "confirmado" if c["status"] == "confirmado" else "alegado"
        return {"status": status, "categories": cats or ["outros dados"]}
    return {"status": "desconhecido", "categories": []}


def exposure_of(c):
    if c.get("id") in DATA_EXPOSURE_OVERRIDES:
        ov = DATA_EXPOSURE_OVERRIDES[c["id"]]
        return {"status": ov["status"], "categories": list(ov["categories"])}
    return _heuristic_exposure_of(c)


def disclosed_of(c):
    label = c["dateLabel"].lower()
    m = re.search(r"(?:revelado|anunciado|confirmado|notificado|detetado|identificado|"
                  r"reportado|noticiado|clientes avisados|comunicado|alerta)"
                  r"(?: a| em)?\s*(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)",
                  label)
    if not m:
        m = re.search(r"\((?:revelado|anunciado) a (\d{1,2}) "
                      r"(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\)", label)
    if m:
        iso = f"2026-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}"
        return iso if iso != c["occurredOn"] else None
    return None


def source_type(name, entity):
    low = name.lower()
    if low.strip() == entity.lower().split(" (")[0].strip() or \
            entity.lower().startswith(low.strip()):
        return "comunicado da entidade"
    for typ, needles in SOURCE_TYPES:
        if any(n in low for n in needles):
            return typ
    return "imprensa nacional"


def sources_of(c):
    out = []
    # sourceName pode juntar duas fontes com " / "
    names = [n.strip() for n in re.split(r"\s+/\s+", c["sourceName"]) if n.strip()]
    for i, name in enumerate(names):
        out.append({"name": name,
                    "url": c.get("sourceUrl") if i == 0 else None,
                    "type": source_type(name, c["entity"]),
                    "position": "corrobora"})
    out.extend(EXTRA_SOURCES.get(c["id"], []))
    return out


def minimal_timeline(c):
    steps = [{"date": c["occurredOn"],
              "text": f"{c['attackType']} — {c['entity']} ({c['dateLabel']} 2026)."}]
    disc = c.get("disclosedOn")
    if disc:
        steps.append({"date": disc, "text": "Caso divulgado/confirmado publicamente."})
        steps.sort(key=lambda x: x["date"])
    return steps


def enrich(c, recompute_exposure=False):
    c.setdefault("actor", actor_of(c))
    if c["id"] in DATA_EXPOSURE_OVERRIDES:
        ov = DATA_EXPOSURE_OVERRIDES[c["id"]]
        c["dataExposure"] = {"status": ov["status"], "categories": list(ov["categories"])}
    elif recompute_exposure or "dataExposure" not in c:
        c["dataExposure"] = exposure_of(c)
    c.setdefault("defacement", "defacement" in c["attackType"].lower())
    if "disclosedOn" not in c:
        c["disclosedOn"] = disclosed_of(c)
    c.setdefault("updatedOn", UPDATED.get(c["id"], c.get("disclosedOn") or c["occurredOn"]))
    c.setdefault("sources", sources_of(c))
    if "timeline" not in c:
        if c["id"] in TIMELINES:
            c["timeline"] = [{"date": d, "text": t} for d, t in TIMELINES[c["id"]]]
        else:
            c["timeline"] = minimal_timeline(c)
    return c


def main():
    parser = argparse.ArgumentParser(description="Enriquece data.json com campos estruturados.")
    parser.add_argument(
        "--recompute-exposure",
        action="store_true",
        help="Recalcula dataExposure para todos os incidentes (mantendo overrides curados).",
    )
    args = parser.parse_args()
    path = BASE_DIR / "data.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for c in data["incidents"]:
        enrich(c, recompute_exposure=args.recompute_exposure)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    rich = sum(1 for c in data["incidents"] if len(c["timeline"]) >= 2)
    print(f"{len(data['incidents'])} casos enriquecidos; "
          f"timeline com ≥2 passos: {rich}; mínima: {len(data['incidents']) - rich}")
    # bloco "resumo" no topo do data.json + resumo.json + llms.txt (legível por IA)
    import subprocess, sys
    subprocess.run([sys.executable, str(BASE_DIR / "gerar-resumo.py")], check=True)


if __name__ == "__main__":
    main()
