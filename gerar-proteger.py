#!/usr/bin/env python3
"""Gera proteger.html — guia "Como proteger" por setor do PTCyberattack.

Lê data.json (mesma pasta), calcula todos os números a partir dos casos
registados e escreve a página companheira do registo. As checklists por
setor são texto curado neste script; os números, exemplos e ligações para
caso/<slug>.html são gerados dos dados, para a rotina diária poder
regenerar a página quando a contagem mudar.

Uso: python3 gerar-proteger.py
"""
import html
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SITE = "https://secbit-a-dpereira.github.io/PTCyberattack"
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
          "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFD", name.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "caso"


def assign_slugs(cases):
    used = {}
    for c in sorted(cases, key=lambda x: x["id"]):
        slug = slugify(c["entity"])
        if slug in used:
            slug = f"{slug}-{c['id']}"
        used[slug] = c["id"]
        c["_slug"] = slug
    return cases


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""), quote=True)


def long_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} de {MONTHS[int(m) - 1]} de {y}"


# Texto curado por setor: (como foram atacados — leitura dos dados,
# checklist prática). Os números são injetados na geração.
SECTORS = {
    "Autarquias": {
        "leitura": "Câmaras e juntas de freguesia são o alvo mais frequente do registo. "
                   "O padrão dominante não é sofisticado: sites públicos alterados "
                   "(defacement), muitas vezes através de plataformas partilhadas por "
                   "dezenas de juntas, e contas de email tomadas para esquemas de fraude. "
                   "Quem ataca sabe que equipas pequenas têm pouco tempo para manter sites e contas.",
        "checklist": [
            "Atualiza o site e a plataforma que o suporta (ou exige a atualização ao fornecedor, por escrito e com prazo). Plataformas partilhadas precisam de um responsável nomeado pela manutenção.",
            "Autenticação multifator (MFA) em todas as contas de email e de administração do site — sem exceções para presidente, tesoureiro ou técnico.",
            "Backups automáticos do site e dos documentos, guardados fora da rede da autarquia, e um teste de reposição pelo menos duas vezes por ano.",
            "Contas de email com palavras-passe únicas e um gestor de palavras-passe; rever quem tem acesso quando alguém muda de funções.",
            "Separar a rede dos serviços ao público (Wi-Fi, balcão) da rede interna de trabalho.",
            "Plano de resposta de uma página: quem decide, quem comunica, contactos do fornecedor e do CERT.PT, e como atender munícipes com os sistemas em baixo.",
            "Formação curta e regular contra phishing — o email continua a ser a porta de entrada mais barata.",
        ],
    },
    "Administração pública": {
        "leitura": "Ministérios, institutos e forças de segurança concentram o segundo maior "
                   "número de casos. Predominam sites públicos alterados em massa e alegadas "
                   "fugas de dados de cidadãos. O impacto é duplo: o serviço pára e a "
                   "confiança no Estado fica em causa.",
        "checklist": [
            "Inventário vivo de todos os sites e subdomínios públicos — o que não está inventariado não é atualizado nem vigiado.",
            "Atualizações de segurança com prazo máximo definido (dias, não meses) e registo de quem as aplicou.",
            "MFA obrigatório para acessos remotos, VPN e contas privilegiadas; rever acessos de fornecedores e ex-colaboradores.",
            "Segmentação entre sistemas expostos à internet e sistemas internos com dados de cidadãos.",
            "Cópias de segurança offline/imutáveis e exercícios de reposição testados, não apenas backups configurados.",
            "Monitorização e registo de acessos (logs) centralizados, com alertas para alterações em sites públicos.",
            "Procedimento de notificação ensaiado: CNCS/CERT.PT, CNPD quando há dados pessoais, e comunicação pública rápida e factual.",
        ],
    },
    "Comércio e retalho": {
        "leitura": "No retalho, o dano raramente entra pela loja: entra pelo fornecedor. "
                   "Plataformas de avaliações, reservas, entregas e comércio eletrónico "
                   "concentram dados de clientes de muitas marcas — quando caem, caem várias ao mesmo tempo.",
        "checklist": [
            "Mapa dos fornecedores com acesso a dados de clientes: quem são, que dados têm, que segurança garantem por contrato.",
            "Cláusulas contratuais de segurança e de notificação rápida de incidentes (horas, não semanas) com cada fornecedor digital.",
            "Minimizar dados: não guardar o que não é preciso; prazos de retenção curtos para dados de encomendas e marketing.",
            "MFA nas contas de administração da loja online, do email e das redes sociais da marca.",
            "Atualizações da plataforma de e-commerce e dos plugins tratadas como urgentes.",
            "Plano de comunicação a clientes pronto antes do incidente: o que dizer, por que canal, sem especular.",
            "Backups testados da loja e da base de clientes, fora do fornecedor principal.",
        ],
    },
    "Banca e finanças": {
        "leitura": "Bancos, seguradoras e financeiras sofrem intrusões com impacto direto no "
                   "cliente — canais digitais suspensos por precaução — e reivindicações de "
                   "ransomware com ameaça de publicar dados. Mesmo sem fuga confirmada, a "
                   "interrupção e o phishing oportunista a seguir ao incidente fazem dano real.",
        "checklist": [
            "Deteção e resposta 24/7 (equipa própria ou serviço gerido) com autoridade para suspender canais antes de o dano crescer.",
            "Segmentação forte entre canais digitais, sistemas centrais e rede corporativa.",
            "MFA resistente a phishing (chaves de segurança/passkeys) para colaboradores e acessos privilegiados.",
            "Exercícios regulares de crise com comunicação a clientes, regulador e autoridades — incluindo o cenário de canais em baixo vários dias.",
            "Vigilância de fraude pós-incidente: SMS, emails e chamadas falsas a usar o nome da instituição.",
            "Gestão rigorosa de fornecedores e plataformas externas ligadas a dados de clientes.",
            "Backups imutáveis e reposição ensaiada dos serviços essenciais.",
        ],
    },
    "Tecnologia e telecom": {
        "leitura": "Empresas tecnológicas são atacadas pelo que guardam e pelo acesso que dão "
                   "a outros: dados de clientes, código, tokens e infraestrutura. Um "
                   "comprometimento aqui propaga-se aos clientes — é a cadeia de fornecimento a funcionar ao contrário.",
        "checklist": [
            "Segredos e tokens fora do código, com rotação automática e deteção de fugas em repositórios.",
            "MFA/passkeys em tudo o que é administrativo; acessos just-in-time em vez de privilégios permanentes.",
            "Atualizações e gestão de vulnerabilidades com prazos por severidade, incluindo dependências de software de terceiros.",
            "Segmentação entre ambientes de produção, desenvolvimento e rede corporativa.",
            "Backups imutáveis e testados, incluindo configurações e não só dados.",
            "Registo e monitorização de acessos anómalos a dados de clientes.",
            "Plano de divulgação responsável e notificação a clientes ensaiado antes de ser preciso.",
        ],
    },
    "Educação": {
        "leitura": "Escolas, agrupamentos e universidades guardam dados muito sensíveis — de "
                   "alunos menores a formandos com documentos de identificação — com equipas "
                   "de informática mínimas. Plataformas de ensino externas e portais antigos "
                   "são os pontos fracos repetidos.",
        "checklist": [
            "Atualizar ou desligar portais antigos; nenhum sistema esquecido exposto à internet.",
            "MFA para direção, secretaria e professores com acesso a dados de alunos.",
            "Minimizar e proteger documentos de identificação: acesso restrito, registo de consultas, prazos de eliminação.",
            "Backups offline dos registos essenciais e teste de reposição.",
            "Contratos com plataformas de ensino que incluam segurança e notificação de incidentes.",
            "Contas de alunos e encarregados com políticas de palavras-passe e recuperação seguras.",
            "Plano simples de resposta: quem avisa encarregados, CNPD e Ministério, e com que texto.",
        ],
    },
    "Água e energia": {
        "leitura": "Entidades de água e energia são infraestrutura essencial: todos os casos "
                   "deste setor no registo estão confirmados, vários por intrusão e alguns "
                   "através de fornecedores. O risco não é só dados — é a continuidade de um serviço básico.",
        "checklist": [
            "Separação rigorosa entre rede corporativa (email, gestão) e sistemas de operação/controlo.",
            "Acesso remoto de fornecedores e técnicos sempre com MFA, registo e prazo de validade.",
            "Inventário de ativos expostos à internet e atualização prioritária dos que gerem clientes e faturação.",
            "Backups offline e procedimentos manuais ensaiados para manter o serviço essencial sem sistemas digitais.",
            "Monitorização de intrusões com alertas fora de horas — estes ataques não esperam pelo expediente.",
            "Contratos com fornecedores tecnológicos com cláusulas de segurança e notificação rápida.",
            "Exercícios conjuntos de crise com proteção civil e autoridades setoriais.",
        ],
    },
    "Indústria e construção": {
        "leitura": "Na indústria, o registo é quase só ransomware: grupos que roubam dados, "
                   "cifram sistemas e ameaçam publicar. Muitas empresas só aparecem quando o "
                   "grupo reivindica — o silêncio não significa ausência de ataque.",
        "checklist": [
            "Backups offline/imutáveis, testados com reposição real — é a diferença entre parar dias ou semanas.",
            "MFA em VPN, email e acessos remotos de manutenção; desligar acessos remotos que já não são usados.",
            "Segmentar rede de escritório, produção e máquinas; um posto infetado não deve parar a fábrica inteira.",
            "Atualizações de sistemas expostos e fim de vida de software sem suporte.",
            "Formação anti-phishing para quem trata de encomendas, faturas e pagamentos.",
            "Plano de resposta com contactos de apoio jurídico, seguradora e CERT.PT decididos antes.",
            "Decisão prévia e registada sobre resgates: quem decide, com que critérios — nunca improvisada sob pressão.",
        ],
    },
    "Transportes e logística": {
        "leitura": "Transportes e logística juntam dados de passageiros e clientes, sistemas "
                   "operacionais e muitos fornecedores. Os casos vão de ransomware a fugas "
                   "através de parceiros de reservas e entregas.",
        "checklist": [
            "MFA e acessos revistos em sistemas de reservas, bilhética e gestão de frotas.",
            "Fornecedores com dados de clientes mapeados e contratualmente obrigados a notificar incidentes.",
            "Segmentação entre sistemas operacionais e rede corporativa.",
            "Backups testados dos sistemas que param a operação se caírem.",
            "Atualizações prioritárias do que está exposto à internet.",
            "Plano de comunicação a passageiros/clientes e de operação degradada ensaiado.",
        ],
    },
    "Saúde": {
        "leitura": "Na saúde, os dados são dos mais sensíveis que existem e os sistemas não "
                   "podem parar. O registo junta acessos indevidos a dados de utentes e "
                   "ransomware em instituições de saúde e farmácias.",
        "checklist": [
            "Acesso a dados clínicos pelo mínimo necessário, com registo de consultas e revisão de acessos anómalos.",
            "MFA para profissionais e acessos remotos; contas partilhadas eliminadas.",
            "Segmentação entre sistemas clínicos, administrativos e rede de utentes/visitantes.",
            "Backups imutáveis e procedimentos clínicos em papel ensaiados para quando os sistemas caem.",
            "Atualizações de equipamentos e sistemas com software antigo — inventariar e isolar o que não pode ser atualizado.",
            "Formação contínua contra phishing, o vetor que não precisa de vulnerabilidades.",
            "Notificação rápida: CNCS/CERT.PT e CNPD quando há dados de saúde expostos.",
        ],
    },
}

CSS = """
:root{--bg:#070d18;--bg2:#0b1526;--card:#101c30;--card2:#13233c;--text:#eaf1fa;--muted:#9db1c8;--accent:#38bdf8;--accent2:#818cf8;--ok:#34d399;--warn:#fbbf24;--danger:#fb7185;--border:#223655;--radius:18px}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:radial-gradient(900px 500px at 85% -10%,rgba(56,189,248,.22),transparent 60%),radial-gradient(700px 420px at -10% 10%,rgba(129,140,248,.18),transparent 60%),var(--bg);color:var(--text);line-height:1.55}
a{color:var(--accent)}a:hover{text-decoration:underline}
.wrap{max-width:980px;margin:0 auto;padding:0 18px}
nav{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:20px 0;flex-wrap:wrap}
.logo{font-weight:900;letter-spacing:-.02em;font-size:22px;color:var(--text);text-decoration:none}.logo span{color:var(--accent)}
.navlinks{display:flex;gap:18px;flex-wrap:wrap}.navlinks a{color:var(--muted);text-decoration:none;font-size:14px}.navlinks a:hover{color:var(--text)}
.hero{padding:36px 0 10px}
.eyebrow{text-transform:uppercase;letter-spacing:.16em;font-size:12px;color:var(--accent);font-weight:800}
h1{font-size:clamp(38px,6.5vw,64px);line-height:1;letter-spacing:-.04em;margin:12px 0 16px;max-width:860px}
h1 .grad{background:linear-gradient(90deg,var(--accent),var(--accent2),var(--danger));-webkit-background-clip:text;background-clip:text;color:transparent}
.lede{font-size:clamp(16px,2.4vw,20px);color:var(--muted);max-width:760px;margin:0}
.author{margin-top:20px;display:flex;align-items:center;gap:12px;color:var(--muted);flex-wrap:wrap}
.avatar{width:42px;height:42px;border-radius:50%;display:grid;place-items:center;font-weight:900;color:#06121f;background:linear-gradient(135deg,var(--accent),var(--accent2))}
.author b{color:var(--text)}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:30px 0 6px}
.stat{background:linear-gradient(160deg,var(--card2),var(--card));border:1px solid var(--border);border-radius:var(--radius);padding:20px}
.stat b{font-size:clamp(32px,5vw,48px);line-height:1;display:block;letter-spacing:-.03em}
.stat span{color:var(--muted);font-size:14px}.stat small{display:block;color:var(--muted);margin-top:8px}
.stat.ok b{color:var(--ok)}.stat.warn b{color:var(--warn)}.stat.accent b{color:var(--accent)}
.toc{display:flex;gap:10px;flex-wrap:wrap;margin:22px 0 4px}
.toc a{border:1px solid var(--border);border-radius:999px;padding:8px 14px;color:var(--text);text-decoration:none;font-size:14px;background:rgba(16,28,48,.7)}
.toc a:hover{border-color:var(--accent)}
section{padding:30px 0 6px}
h2.sec{font-size:clamp(25px,4vw,36px);letter-spacing:-.03em;margin:0 0 6px}
.secsub{color:var(--muted);margin:0 0 18px;max-width:740px}
.panel{background:rgba(16,28,48,.82);border:1px solid var(--border);border-radius:var(--radius);padding:22px;margin:0 0 16px}
.panel h3{margin:0 0 8px;font-size:22px;letter-spacing:-.02em}
.panel p{color:var(--muted);margin:6px 0}
.panel p b{color:var(--text)}
.meta{display:flex;gap:7px;flex-wrap:wrap;color:var(--muted);font-size:12.5px;margin-bottom:12px}
.tag{border:1px solid var(--border);border-radius:999px;padding:2px 9px;background:rgba(255,255,255,.03)}
.tag b{color:var(--text)}
ul.check{list-style:none;margin:14px 0 4px;padding:0;display:grid;gap:10px}
ul.check li{position:relative;padding-left:32px;color:var(--muted)}
ul.check li::before{content:"✓";position:absolute;left:0;top:0;width:22px;height:22px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:900;color:#06121f;background:var(--ok)}
ul.check li b{color:var(--text)}
.examples{margin-top:16px;border-top:1px solid var(--border);padding-top:12px}
.examples .ehead{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--accent);font-weight:800;margin-bottom:8px}
.examples ul{margin:0;padding-left:18px;color:var(--muted);display:grid;gap:6px}
.examples a{font-weight:700;text-decoration:none}.examples a:hover{text-decoration:underline}
.status-ok{color:var(--ok)}.status-warn{color:var(--warn)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.num{font-size:40px;font-weight:900;letter-spacing:-.03em;line-height:1;color:var(--accent)}
footer{border-top:1px solid var(--border);margin-top:44px;padding:26px 0 40px;color:var(--muted);font-size:14px}
footer .wrap{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}
@media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.grid2{grid-template-columns:1fr}.navlinks{flex-wrap:nowrap;overflow-x:auto;max-width:100%;gap:16px;padding-bottom:8px;scrollbar-width:none}.navlinks::-webkit-scrollbar{display:none}.navlinks a{white-space:nowrap}.panel{padding:18px}}
"""


def main() -> None:
    data = json.loads((BASE_DIR / "data.json").read_text(encoding="utf-8"))
    cases = assign_slugs(data["incidents"])
    total = len(cases)
    confirmed = sum(c["status"] == "confirmado" for c in cases)
    unconfirmed = total - confirmed
    by_month = Counter(c["occurredOn"][:7] for c in cases)
    latest_month = max(by_month)
    latest_label = f"{MONTHS[int(latest_month[5:7]) - 1]} de {latest_month[:4]}"
    by_sector = Counter(c["sector"] for c in cases)
    top_sectors = by_sector.most_common(2)

    ransomware = sum("ransomware" in c["attackType"].lower() for c in cases)
    defacement = sum(bool(c.get("defacement")) for c in cases)
    supplier = sum(any(k in c["attackType"].lower() for k in
                       ("fornecedor", "cadeia de fornecimento", "plataforma externa"))
                   for c in cases)
    credentials = sum(c["attackType"] in (
        "Email comprometido", "Conta de rede social tomada",
        "Autenticação não autorizada", "Acesso não autorizado") for c in cases)
    exposure_confirmed = sum(c["dataExposure"]["status"] == "confirmado" for c in cases)
    exposure_alleged = sum(c["dataExposure"]["status"] == "alegado" for c in cases)

    sector_cases = defaultdict(list)
    for c in cases:
        sector_cases[c["sector"]].append(c)

    ordered = [s for s, _ in by_sector.most_common() if s in SECTORS]

    toc = "".join(
        f'<a href="#{slugify(s)}">{esc(s)} ({by_sector[s]})</a>' for s in ordered)

    sector_html = []
    for sector in ordered:
        scases = sorted(sector_cases[sector], key=lambda c: c["occurredOn"], reverse=True)
        n = len(scases)
        n_conf = sum(c["status"] == "confirmado" for c in scases)
        types = Counter(c["attackType"] for c in scases).most_common(3)
        type_tags = "".join(
            f'<span class="tag">{esc(t)}: <b>{k}</b></span>' for t, k in types)
        examples = []
        for c in scases[:3]:
            status = ('<span class="status-ok">confirmado</span>'
                      if c["status"] == "confirmado"
                      else '<span class="status-warn">por confirmar</span>')
            examples.append(
                f'<li><a href="caso/{c["_slug"]}.html">{esc(c["entity"])}</a> — '
                f'{esc(c["attackType"].lower())}, {long_date(c["occurredOn"])}, {status}</li>')
        checklist = "".join(f"<li>{esc(item)}</li>" for item in SECTORS[sector]["checklist"])
        sector_html.append(f"""
    <article class="panel" id="{slugify(sector)}">
      <h3>{esc(sector)}</h3>
      <div class="meta"><span class="tag"><b>{n}</b> casos no registo</span><span class="tag"><b>{n_conf}</b> confirmados</span>{type_tags}</div>
      <p>{esc(SECTORS[sector]["leitura"])}</p>
      <ul class="check">{checklist}</ul>
      <div class="examples"><div class="ehead">Exemplos reais do registo</div><ul>{''.join(examples)}</ul></div>
    </article>""")

    cncs = data.get("resumo", {}).get("cncs", {})
    cncs_n = f"{cncs.get('incidentes', 0):,}".replace(",", " ")
    cncs_ate = long_date(cncs["ate"]) if cncs.get("ate") else ""
    updated = data.get("updatedAt", "")[:10]
    updated_label = long_date(updated) if updated else ""

    page = f"""<!DOCTYPE html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Como proteger — guia por setor · PTCyberattack</title>
<meta name="description" content="O que os {total} ciberataques a entidades portuguesas em 2026 ensinam, setor a setor, e a checklist prática de proteção para cada um. Por Daniel Pereira.">
<meta name="author" content="Daniel Pereira">
<link rel="canonical" href="{SITE}/proteger.html">
<link rel="alternate" type="application/rss+xml" title="PTCyberattack — casos novos (RSS)" href="feed.xml">
<meta property="og:type" content="article">
<meta property="og:site_name" content="PTCyberattack">
<meta property="og:title" content="Como proteger — o que {total} ciberataques em Portugal ensinam, setor a setor">
<meta property="og:description" content="Checklists práticas de proteção para autarquias, administração pública, retalho, banca, educação, saúde e mais, derivadas dos casos reais de 2026. Por Daniel Pereira.">
<meta property="og:url" content="{SITE}/proteger.html">
<meta property="og:image" content="{SITE}/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="PTCyberattack — {total} casos registados em Portugal em 2026">
<meta property="og:locale" content="pt_PT">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Como proteger — guia por setor · PTCyberattack">
<meta name="twitter:description" content="O que os ciberataques de 2026 em Portugal ensinam e como cada setor se protege. Por Daniel Pereira.">
<meta name="twitter:image" content="{SITE}/og-image.png">
<style>{CSS}</style>
</head>
<body>
<header class="wrap">
  <nav>
    <a class="logo" href="./">PT<span>Cyberattack</span></a>
    <div class="navlinks"><a href="./">Registo de casos</a><a href="#padrao">O padrão que se repete</a><a href="#setores">Setores</a><a href="#checklist">Checklist universal</a><a href="feed.xml">RSS</a><a href="data.json">Dados (JSON)</a></div>
  </nav>
  <div class="hero">
    <div class="eyebrow">Guia prático · Portugal · 2026</div>
    <h1>Como <span class="grad">proteger</span> a tua entidade</h1>
    <p class="lede">O registo PTCyberattack conta {total} ciberataques a entidades portuguesas tornados públicos em 2026 — {confirmed} confirmados e {unconfirmed} por confirmar, com {by_month[latest_month]} só em {latest_label}. Os setores mais atingidos são {esc(top_sectors[0][0].lower())} ({top_sectors[0][1]} casos) e {esc(top_sectors[1][0].lower())} ({top_sectors[1][1]}). Este guia transforma esses casos em proteção prática, setor a setor, em linguagem simples.</p>
    <div class="author"><div class="avatar" aria-hidden="true">DP</div><div>Autor: <b>Daniel Pereira</b><br><span>Dados do registo atualizados a {updated_label} · <a href="./">ver o registo completo</a></span></div></div>
    <div class="stats">
      <div class="stat accent"><b>{total}</b><span>casos públicos em 2026</span><small>{confirmed} confirmados · {unconfirmed} por confirmar</small></div>
      <div class="stat warn"><b>{by_month[latest_month]}</b><span>só em {latest_label}</span><small>o mês mais pesado do registo</small></div>
      <div class="stat"><b>{ransomware}</b><span>casos de ransomware</span><small>roubo de dados + cifra + ameaça de publicar</small></div>
      <div class="stat ok"><b>{supplier}</b><span>via fornecedor</span><small>o ataque entrou por um parceiro</small></div>
    </div>
    <div class="toc">{toc}</div>
  </div>
</header>
<main class="wrap">
  <section id="padrao">
    <h2 class="sec">O padrão que se repete</h2>
    <p class="secsub">Quatro formas de ataque explicam a maior parte do registo. Na maioria dos casos públicos conhece-se o impacto, não a porta de entrada — mas a defesa correspondente é conhecida e, em grande parte, barata.</p>
    <div class="grid2">
      <div class="panel"><div class="num">{ransomware}</div><h3>Ransomware com dupla extorsão</h3><p>Roubam os dados primeiro, cifram os sistemas depois e ameaçam publicar. <b>Defesa:</b> backups offline/imutáveis testados com reposição real, MFA em acessos remotos e segmentação da rede. Sem backups testados, a negociação é feita de joelhos.</p></div>
      <div class="panel"><div class="num">{defacement}</div><h3>Sites públicos alterados</h3><p>Defacement em massa de sites de autarquias e organismos públicos, muitas vezes por plataformas partilhadas mal mantidas. <b>Defesa:</b> inventário de sites e subdomínios, atualizações com prazo e responsável nomeado, monitorização de alterações.</p></div>
      <div class="panel"><div class="num">{supplier}</div><h3>Ataque via fornecedor</h3><p>Plataformas de reservas, avaliações, ensino, comércio ou gestão comercial concentram dados de muitas entidades — uma queda, muitas vítimas. <b>Defesa:</b> mapear fornecedores com dados teus, cláusulas de segurança e notificação rápida, minimizar os dados partilhados.</p></div>
      <div class="panel"><div class="num">{credentials}</div><h3>Credenciais e contas tomadas</h3><p>Emails de juntas e empresas tomados para fraude, contas de redes sociais roubadas, autenticações antigas reutilizadas. <b>Defesa:</b> MFA em tudo, palavras-passe únicas com gestor, revisão de acessos quando as pessoas mudam de funções.</p></div>
    </div>
    <div class="panel"><h3>E os dados?</h3><p>Em <b>{exposure_confirmed} casos</b> a exposição de dados está confirmada e em <b>{exposure_alleged}</b> é alegada pelos atacantes. A lição prática: guarda menos dados, durante menos tempo, com acesso mais restrito — o que não existe não vaza, e o que está segmentado vaza menos.</p></div>
  </section>

  <section id="setores">
    <h2 class="sec">Proteção por setor</h2>
    <p class="secsub">Para cada setor: quantos casos, como foram atacados, a checklist específica e exemplos reais ligados às páginas de caso do registo.</p>
    {''.join(sector_html)}
  </section>

  <section id="checklist">
    <h2 class="sec">Checklist universal — 10 pontos</h2>
    <p class="secsub">Para qualquer entidade pequena, seja qual for o setor. Se só puderes fazer cinco, faz os cinco primeiros.</p>
    <div class="panel"><ul class="check">
      <li><b>MFA em tudo</b> — email, acessos remotos, administração de sites e redes sociais. É a medida com melhor retorno por euro.</li>
      <li><b>Backups offline ou imutáveis, testados</b> — repõe um ficheiro e um sistema por trimestre para provar que funcionam.</li>
      <li><b>Atualizações com prazo</b> — sistemas expostos à internet primeiro; software sem suporte sai de serviço ou fica isolado.</li>
      <li><b>Palavras-passe únicas</b> com gestor de palavras-passe; contas partilhadas eliminadas.</li>
      <li><b>Inventário do que está exposto</b> — sites, subdomínios, acessos remotos e fornecedores com os teus dados.</li>
      <li><b>Formação anti-phishing</b> curta e regular, incluindo quem trata de pagamentos: confirmar por outro canal qualquer mudança de IBAN.</li>
      <li><b>Segmentação básica</b> — rede de visitantes/público separada da rede de trabalho; sistemas críticos isolados.</li>
      <li><b>Fornecedores sob contrato</b> — segurança e notificação de incidentes em horas, não semanas.</li>
      <li><b>Plano de resposta de uma página</b> — quem decide, quem comunica, contactos do fornecedor, da seguradora e do CERT.PT.</li>
      <li><b>Ensaiar</b> — um exercício de mesa por ano: “os sistemas caíram numa sexta-feira à noite, e agora?”</li>
    </ul></div>
    <div class="panel"><h3>Se fores atacado</h3>
    <p>Isola os sistemas afetados sem os desligar à pressa (preserva evidência), muda credenciais a partir de um equipamento limpo e pede ajuda cedo: o <b>CERT.PT</b>, serviço do Centro Nacional de Cibersegurança (<a href="https://www.cncs.gov.pt" target="_blank" rel="noopener">cncs.gov.pt</a>), apoia entidades em incidentes; se houver dados pessoais envolvidos, a <b>CNPD</b> tem de ser notificada nos prazos legais. Comunica de forma factual e rápida — o silêncio é preenchido por especulação e por burlas a usar o teu nome.</p></div>
  </section>

  <section id="rigor">
    <h2 class="sec">Rigor e limites deste guia</h2>
    <div class="panel">
      <p>Os números vêm do <a href="./">registo PTCyberattack</a>: casos que se tornaram públicos nas notícias em 2026 — <b>não é uma estatística oficial</b> e subestima o total real. O CNCS registou {cncs_n} incidentes até {cncs_ate}, mas publica apenas agregados, sem lista de entidades; os dois números não são comparáveis um para um.</p>
      <p><b>Confirmado</b> significa corroboração pela entidade, uma autoridade ou a imprensa; <b>por confirmar</b> é alegação ou reivindicação sem confirmação pública — está assinalado em cada exemplo e nunca deve ser lido como facto.</p>
      <p>Este guia é prático e geral: não substitui uma auditoria de segurança nem aconselhamento jurídico. Entidades abrangidas pela NIS2 ou pelo DORA têm obrigações formais adicionais.</p>
      <p>Correções e casos em falta são bem-vindos. Acompanha casos novos no <a href="feed.xml">feed RSS</a> e os dados abertos em <a href="data.json">data.json</a>.</p>
    </div>
  </section>
</main>
<footer>
  <div class="wrap">
    <div><b style="color:var(--text)">PTCyberattack</b> · Autor: Daniel Pereira</div>
    <div><a href="./">Registo de casos</a> · <a href="feed.xml">RSS</a> · <a href="data.json">data.json</a></div>
  </div>
</footer>
</body>
</html>
"""
    out = BASE_DIR / "proteger.html"
    out.write_text(page, encoding="utf-8")
    print(f"proteger.html gerado: {total} casos ({confirmed}/{unconfirmed}), "
          f"{len(ordered)} setores: " +
          ", ".join(f"{s} {by_sector[s]}" for s in ordered))


if __name__ == "__main__":
    main()
