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

Uso: python3 campos-estruturados.py   (antes de gerar-paginas-caso.py)
"""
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
    ("arquivo de defacement", ["zone-h", "offcept"]),
    ("monitor de ransomware", ["socradar", "ransomware.live", "dexpose",
                               "threatmap", "siberpol", "grayscaleinsight"]),
    ("serviço de verificação de fugas", ["have i been pwned"]),
    ("fórum/venda de dados", ["fórum", "forum", "breachforums", "dark web"]),
    ("comunicado da entidade", ["comunicado", "post-mortem", "aviso oficial"]),
    ("imprensa especializada", ["tugatech", "pplware", "cibersegurança.pt",
                                "ciberseguranca.pt", "ctrlshift", "itjobs", "techbit",
                                "dupin", "crime", "ca notícias", "matt", "compara",
                                "leak.pt", "smtpedia", "lemagit", "sapo tek"]),
    ("imprensa local", ["diário de leiria", "diário as beiras", "voz da planície",
                        "braga tv", "felgueiras magazine", "terra ruiva",
                        "notícias de águeda"]),
    ("autoridade", ["portal do governo", "autoridade", "kvkk"]),
    ("imprensa nacional", ["público", "expresso", "observador", "renascença", "rtp",
                           "sábado", "eco", "correio da manhã", "now", "tvi",
                           "jornal de negócios", "notícias ao minuto", "m80",
                           "executive digest", "lusa"]),
]

SOURCE_PREFIX = {
    "imprensa nacional": "Notícia:",
    "imprensa especializada": "Notícia:",
    "imprensa local": "Notícia:",
    "comunicado da entidade": "Comunicado:",
    "autoridade": "Autoridade:",
    "monitor de ransomware": "Monitor:",
    "arquivo de defacement": "Arquivo:",
    "serviço de verificação de fugas": "Registo:",
    "fórum/venda de dados": "Registo:",
}

# fontes adicionais curadas (sem URL quando só há declarações registadas no resumo)
EXTRA_SOURCES = {
    73: [{"name": "Fidelidade (declarações registadas a 24 dez)", "url": None,
          "type": "comunicado da entidade", "position": "contradiz"}],
    53: [{"name": "moey! (declarações registadas)", "url": None,
          "type": "comunicado da entidade", "position": "contradiz"}],
    3: [{"name": "Have I Been Pwned", "url": None,
         "type": "serviço de verificação de fugas", "position": "corrobora"}],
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


def actor_of(c):
    text = f"{c['attackType']} {c['summary']}"
    for name, pat in ACTORS:
        if re.search(pat, text):
            return name
    if c["status"] == "por_confirmar":
        return "desconhecido"
    return "não reivindicado"


def exposure_of(c):
    s = c["summary"].lower()
    cats = []
    if re.search(r"dados pessoais|dados de (clientes|trabalhadores|utentes|alunos|formandos|"
                 r"apostadores|utilizadores|titulares|pacientes|contacto)|nomes?\b|\bnif\b|"
                 r"cart(ão|ões) de cidadão|\bcc\b|morada|email|telefone|contactos|"
                 r"data de nascimento|fotografia|grupo sanguíneo|n\.º de utente|"
                 r"registos de (clientes|pacientes)|mil clientes", s):
        cats.append("dados pessoais")
    if re.search(r"iban|mandatos bancários|faturas|rendimento|financeir|contabilístic|"
                 r"sinistros de saúde", s):
        cats.append("dados financeiros")
    if re.search(r"credencia|password|token", s):
        cats.append("credenciais")
    if re.search(r"documentos internos|contratos|atas|código-fonte|dados internos|"
                 r"dados sap|logística|projetos científicos|registos de veículos", s):
        cats.append("outros dados")
    no_evidence = bool(re.search(
        r"sem (indícios|sinais|evidência)|não (houve|foram|há) (dados|indícios)|"
        r"não ter (encontrado|identificado) indícios|sem acesso a dados|"
        r"sem intrusão nem acesso|não refere exfiltração|sem perda ou roubo|"
        r"dados (dos clientes )?estão seguros|sem passwords nem pagamentos", s))
    exposed = bool(re.search(
        r"expost|exposiç|acesso (indevido|não autorizado|externo)|aceder a dados|"
        r"extraí|extraç|cópia de dados|roub|publicad|exfiltra|à venda|vender|"
        r"descarregado|obtido|comprometid|divulgaç", s))
    if no_evidence and c["status"] == "confirmado" and not (
            exposed and re.search(r"admitiu|confirmou.*acesso|exposição", s)):
        return {"status": "sem_evidencia", "categories": []}
    if exposed or cats:
        status = "confirmado" if c["status"] == "confirmado" else "alegado"
        return {"status": status, "categories": cats or ["outros dados"]}
    return {"status": "desconhecido", "categories": []}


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


def source_position(status, src_type):
    if status == "por_confirmar":
        return "neutro"
    return "corrobora"


def source_prefix_of(c):
    sources = c.get("sources") or []
    if not sources:
        return "Fonte:"
    return SOURCE_PREFIX.get(sources[0].get("type"), "Fonte:")


def parse_date_label(c):
    label = c["dateLabel"].strip()
    year = c["occurredOn"][:4]
    m = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", label)
    if m:
        base, note = m.group(1).strip(), m.group(2).strip()
        short = f"{base} {year} · {note}" if year not in base else f"{base} · {note}"
        return note, short
    short = f"{label} {year}" if year not in label else label
    return None, short


def sources_of(c):
    out = []
    # sourceName pode juntar duas fontes com " / "
    names = [n.strip() for n in re.split(r"\s+/\s+", c["sourceName"]) if n.strip()]
    for i, name in enumerate(names):
        typ = source_type(name, c["entity"])
        out.append({"name": name,
                    "url": c.get("sourceUrl") if i == 0 else None,
                    "type": typ,
                    "position": source_position(c["status"], typ)})
    for extra in EXTRA_SOURCES.get(c["id"], []):
        out.append(dict(extra))
    return out


def reconcile_sources(c):
    derived = sources_of(c)
    existing = c.get("sources") or []
    if not existing:
        return derived
    existing_by_name = {s["name"].strip().lower(): s for s in existing if s.get("name")}
    seen = set()
    merged = []
    for s in derived:
        key = s["name"].strip().lower()
        seen.add(key)
        prev = existing_by_name.get(key)
        if prev:
            if not s.get("url") and prev.get("url"):
                s["url"] = prev["url"]
            if prev.get("position") == "contradiz":
                s["position"] = "contradiz"
        merged.append(s)
    for prev in existing:
        name = (prev.get("name") or "").strip()
        key = name.lower()
        if not key or key in seen:
            continue
        typ = source_type(name, c["entity"])
        pos = prev.get("position")
        if pos != "contradiz":
            pos = source_position(c["status"], typ)
        merged.append({
            "name": name,
            "url": prev.get("url"),
            "type": typ,
            "position": pos,
        })
    return merged


def minimal_timeline(c):
    date_short = c.get("dateShort") or parse_date_label(c)[1]
    steps = [{"date": c["occurredOn"],
              "text": f"{c['attackType']} — {c['entity']} ({date_short})."}]
    disc = c.get("disclosedOn")
    if disc:
        steps.append({"date": disc, "text": "Caso divulgado/confirmado publicamente."})
        steps.sort(key=lambda x: x["date"])
    return steps


def enrich(c):
    c.setdefault("actor", actor_of(c))
    c.setdefault("dataExposure", exposure_of(c))
    c.setdefault("defacement", "defacement" in c["attackType"].lower())
    if "disclosedOn" not in c:
        c["disclosedOn"] = disclosed_of(c)
    c.setdefault("updatedOn", UPDATED.get(c["id"], c.get("disclosedOn") or c["occurredOn"]))
    date_note, date_short = parse_date_label(c)
    c["dateNote"] = date_note
    c["dateShort"] = date_short
    c["sources"] = reconcile_sources(c)
    c["sourcePrefix"] = source_prefix_of(c)
    if "timeline" not in c:
        if c["id"] in TIMELINES:
            c["timeline"] = [{"date": d, "text": t} for d, t in TIMELINES[c["id"]]]
        else:
            c["timeline"] = minimal_timeline(c)
    else:
        old_text = f"{c['attackType']} — {c['entity']} ({c['dateLabel']} {c['occurredOn'][:4]})."
        new_text = f"{c['attackType']} — {c['entity']} ({date_short})."
        for step in c["timeline"]:
            if step.get("text") == old_text:
                step["text"] = new_text
    return c


def main():
    path = BASE_DIR / "data.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for c in data["incidents"]:
        enrich(c)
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
