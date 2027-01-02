#!/usr/bin/env python3
"""Gera páginas estáticas por caso do PTCyberattack em caso/<slug>.html.

Lê data.json (mesma pasta deste script), escreve uma página por caso em
caso/ e remove páginas obsoletas (casos que já não existem). O slug deriva
do nome da entidade (sem acentos); em caso de colisão acrescenta -<id>.
A mesma regra de slug está replicada no JavaScript do index.html
(função slugify) — manter as duas em sincronia.

Uso: python3 gerar-paginas-caso.py
"""
import html
from html.parser import HTMLParser
import json
import re
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SITE = "https://secbit-a-dpereira.github.io/PTCyberattack"
MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
          "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
NAV_ITEMS = (
    ("#numeros", "Números"),
    ("#setores", "Setores"),
    ("#mapa", "Mapa"),
    ("#casos", "Casos"),
    ("#sinais", "Sinais da comunidade"),
    ("#metodologia", "Metodologia"),
    ("proteger.html", "Como proteger"),
    ("feed.xml", "RSS"),
    ("data.json", "Dados (JSON)"),
)


class _NavLinksParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_navlinks = False
        self._div_depth = 0
        self._current_href = None
        self._text_parts = []
        self.links = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attr_map = dict(attrs)
        if not self._in_navlinks and tag == "div":
            classes = (attr_map.get("class") or "").split()
            if "navlinks" in classes:
                self._in_navlinks = True
                self._div_depth = 1
                return
        if self._in_navlinks:
            if tag == "div":
                self._div_depth += 1
            elif tag == "a":
                self._current_href = attr_map.get("href", "")
                self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_navlinks and self._current_href is not None:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_navlinks:
            return
        if tag == "a" and self._current_href is not None:
            label = " ".join("".join(self._text_parts).split())
            self.links.append((self._current_href, label))
            self._current_href = None
            self._text_parts = []
        elif tag == "div":
            self._div_depth -= 1
            if self._div_depth == 0:
                self._in_navlinks = False


def render_navlinks(prefix: str = "") -> str:
    links = "".join(
        f'<a href="{esc(prefix + href)}">{esc(label)}</a>'
        for href, label in NAV_ITEMS
    )
    return f'<div class="navlinks">{links}</div>'


def verify_index_nav_sync(index_path: Path = BASE_DIR / "index.html") -> None:
    parser = _NavLinksParser()
    parser.feed(index_path.read_text(encoding="utf-8"))
    actual = tuple(parser.links)
    if actual != NAV_ITEMS:
        raise SystemExit(
            "Navegação fora de sincronia entre index.html e gerar-paginas-caso.py (NAV_ITEMS).\n"
            f"  Esperado: {list(NAV_ITEMS)}\n"
            f"  Encontrado em {index_path.name}: {list(actual)}"
        )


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


def eur(v) -> str:
    return f"{v:,.0f} €".replace(",", " ")


def long_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} de {MONTHS[int(m) - 1]} de {y}"


def truncate(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


CSS = """
:root{--bg:#070d18;--card:#101c30;--card2:#13233c;--text:#eaf1fa;--muted:#9db1c8;--accent:#38bdf8;--accent2:#818cf8;--ok:#34d399;--warn:#fbbf24;--danger:#fb7185;--border:#223655;--radius:18px}
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:radial-gradient(900px 500px at 85% -10%,rgba(56,189,248,.22),transparent 60%),radial-gradient(700px 420px at -10% 10%,rgba(129,140,248,.18),transparent 60%),var(--bg);color:var(--text);line-height:1.55;overflow-x:clip}
a{color:var(--accent)}a:hover{text-decoration:underline}
.wrap{max-width:860px;margin:0 auto;padding:0 18px}
nav{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:20px 0;flex-wrap:wrap}
.logo{font-weight:900;letter-spacing:-.02em;font-size:22px;color:var(--text);text-decoration:none}.logo span{color:var(--accent)}
.navlinks{display:flex;gap:8px 11px;flex-wrap:wrap}.navlinks a{color:var(--muted);text-decoration:none;font-size:13.5px;white-space:nowrap}.navlinks a:hover{color:var(--text)}
.eyebrow{text-transform:uppercase;letter-spacing:.16em;font-size:12px;color:var(--accent);font-weight:800}
h1{font-size:clamp(32px,6vw,54px);line-height:1.02;letter-spacing:-.03em;margin:12px 0 14px;overflow-wrap:break-word}
.meta{display:flex;gap:7px;flex-wrap:wrap;color:var(--muted);font-size:13px;margin:0 0 18px}
.tag{border:1px solid var(--border);border-radius:999px;padding:3px 10px;background:rgba(255,255,255,.03)}
.tag.status-ok{color:var(--ok);border-color:rgba(52,211,153,.4)}.tag.status-warn{color:var(--warn);border-color:rgba(251,191,36,.4)}
.tag.leak-ok{color:#fff;background:rgba(251,113,133,.85);border-color:rgba(251,113,133,.9);font-weight:800}
.tag.leak-warn{color:var(--danger);border-color:rgba(251,113,133,.55);border-style:dashed;background:rgba(251,113,133,.08)}
.panel{background:linear-gradient(160deg,var(--card2),var(--card));border:1px solid var(--border);border-radius:var(--radius);padding:22px;margin:16px 0}
.panel h2{margin:0 0 12px;font-size:20px;letter-spacing:-.01em}
.summary{font-size:17px;color:var(--text);margin:0}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:0}
.facts div{min-width:0}.facts dt{font-size:12px;font-weight:800;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);margin:0 0 4px}
.facts dd{margin:0;font-size:16px;overflow-wrap:break-word}
.source{font-weight:700;text-decoration:none;overflow-wrap:break-word}.source:hover{text-decoration:underline}
.note{color:var(--muted);font-size:14px;margin:10px 0 0}
.base .bhead{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--accent);font-weight:800;margin:0 0 6px}
.base .btotal{font-size:30px;font-weight:900;letter-spacing:-.02em;margin:4px 0}
.base .bnote{color:var(--muted);font-size:14px;margin:4px 0}
.base details{margin-top:10px}.base summary{cursor:pointer;color:var(--accent);font-weight:700}
.base ul{list-style:none;margin:12px 0 0;padding:0 0 0 14px;border-left:2px solid var(--border)}
.base li{position:relative;padding:0 0 12px 10px;font-size:14px;color:var(--muted);overflow-wrap:break-word}
.base li::before{content:'';position:absolute;left:-20px;top:5px;width:8px;height:8px;border-radius:50%;background:var(--accent2)}
.base li b{color:var(--text)}.base li .bprice{color:var(--ok);font-weight:800}
.related{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.related li{border:1px solid var(--border);border-radius:14px;padding:12px 16px;background:rgba(255,255,255,.02)}
.related a{font-weight:700;text-decoration:none}.related a:hover{text-decoration:underline}
.related span{color:var(--muted);font-size:13.5px;display:block;margin-top:2px}
.back{display:inline-block;margin:8px 0 0;font-weight:800;text-decoration:none}
.sources{list-style:none;margin:0;padding:0;display:grid;gap:10px}
.sources li{border:1px solid var(--border);border-radius:14px;padding:12px 16px;background:rgba(255,255,255,.02);overflow-wrap:break-word}
.sources a{font-weight:700;text-decoration:none}.sources a:hover{text-decoration:underline}
.sources .smeta{color:var(--muted);font-size:13.5px;display:block;margin-top:2px}
.pos-ok{color:var(--ok)}.pos-no{color:var(--warn)}
.timeline{list-style:none;margin:0;padding:0 0 0 14px;border-left:2px solid var(--border)}
.timeline li{position:relative;padding:0 0 16px 12px;overflow-wrap:break-word}
.timeline li:last-child{padding-bottom:2px}
.timeline li::before{content:'';position:absolute;left:-21px;top:6px;width:8px;height:8px;border-radius:50%;background:var(--accent)}
.timeline .tdate{display:block;font-size:12.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-bottom:2px}
footer{border-top:1px solid var(--border);margin-top:44px;padding:26px 0 40px;color:var(--muted)}
footer .wrap{display:flex;justify-content:space-between;gap:18px;flex-wrap:wrap}
@media(max-width:640px){.wrap{padding:0 14px}.panel{padding:16px;border-radius:16px}.summary{font-size:16px}.base .btotal{font-size:24px}nav{flex-direction:column;align-items:flex-start;gap:10px;padding:16px 0 8px}.navlinks{flex-wrap:wrap;gap:6px 16px;width:100%}.navlinks a{font-size:13.5px;line-height:1.3;padding:4px 0;white-space:nowrap}}
""".strip()


def base_block(c) -> str:
    b = c.get("baseGov") or {}
    status = b.get("status")
    if status == "publico":
        head = f'<p class="bhead">Contratos cyber no Portal BASE · {esc(b.get("period", ""))}</p>'
        if not b.get("count"):
            return (f'<section class="panel base"><h2>Contratação pública (Portal BASE)</h2>{head}'
                    f'<p class="bnote">Sem contratos de cibersegurança explícitos identificados para '
                    f'{esc(b.get("baseEntity", ""))} (NIPC {esc(b.get("nipc", ""))}) em {esc(b.get("period", ""))}.'
                    f'{" " + esc(b["note"]) if b.get("note") else ""}</p></section>')
        items = "".join(
            f'<li><b>{esc(x.get("date", ""))}</b> · <span class="bprice">{eur(x.get("price", 0))}</span><br>'
            f'{esc(x.get("object", ""))}<br><span>{esc(x.get("supplier", ""))}</span> · '
            f'<a href="{esc(x.get("url", ""))}" target="_blank" rel="noopener noreferrer">BASE ↗</a></li>'
            for x in b.get("contracts", []))
        n = b["count"]
        return (f'<section class="panel base"><h2>Contratação pública (Portal BASE)</h2>{head}'
                f'<div class="btotal">{eur(b.get("total", 0))}</div>'
                f'<p class="bnote">{n} {"contrato" if n == 1 else "contratos"} · {esc(b.get("baseEntity", ""))} · '
                f'NIPC {esc(b.get("nipc", ""))} · <b>preço contratual</b> (em regra sem IVA), não despesa paga '
                f'nem anualizada — contratos plurianuais contam inteiros no ano de celebração.'
                f'{" " + esc(b["note"]) if b.get("note") else ""}</p>'
                f'<details><summary>Timeline de compras ({n})</summary><ul>{items}</ul></details></section>')
    note = b.get("note") or "Sem dados públicos de contratação."
    pending = "pendente" in note.lower()
    label = "Análise BASE pendente" if pending else "Portal BASE"
    return (f'<section class="panel base"><h2>Contratação pública (Portal BASE)</h2>'
            f'<p class="bhead">{label}</p><p class="bnote">{esc(note)}</p></section>')


def leak_pill(c) -> str:
    """Pill de fuga de dados: confirmada (forte) ou alegada (suave)."""
    st = (c.get("dataExposure") or {}).get("status")
    if st == "confirmado":
        return '<span class="tag leak-ok">Fuga de dados</span>'
    if st == "alegado":
        return '<span class="tag leak-warn">Fuga de dados alegada</span>'
    return ""


EXPOSURE_LABEL = {"confirmado": "exposição confirmada", "alegado": "exposição alegada",
                  "sem_evidencia": "sem evidência de exposição",
                  "desconhecido": "desconhecido"}


def structured_block(c, status_label, geo_label) -> str:
    exp = c.get("dataExposure") or {}
    exp_label = EXPOSURE_LABEL.get(exp.get("status"), "desconhecido")
    if exp.get("categories"):
        exp_label += " — " + ", ".join(exp["categories"])
    rows = [
        ("Veredicto", status_label),
        ("Ator", c.get("actor") or "desconhecido"),
        ("Dados expostos", exp_label),
        ("Defacement", "sim" if c.get("defacement") else "não"),
        ("Data do ataque", f"{long_date(c['occurredOn'])} ({c['dateLabel']})"),
    ]
    if c.get("disclosedOn"):
        rows.append(("Divulgação", long_date(c["disclosedOn"])))
    if c.get("updatedOn"):
        rows.append(("Atualizado em", long_date(c["updatedOn"])))
    rows += [("Setor", c["sector"]), ("Distrito / região", geo_label),
             ("Tipo de ataque", c["attackType"])]
    dl = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in rows)
    return f'<section class="panel"><h2>Detalhes</h2><dl class="facts">{dl}</dl></section>'


def sources_block(c) -> str:
    sources = c.get("sources") or []
    if not sources:
        return ""
    lis = ""
    for s in sources:
        name = (f'<a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">'
                f'{esc(s["name"])} ↗</a>') if s.get("url") else f"<b>{esc(s['name'])}</b>"
        pos = s.get("position") or "neutro"
        pos_cls = "pos-ok" if pos == "corrobora" else "pos-no" if pos == "contradiz" else ""
        lis += (f'<li>{name}<span class="smeta">{esc(s.get("type", ""))} · '
                f'<span class="{pos_cls}">{esc(pos)}</span></span></li>')
    return (f'<section class="panel"><h2>Fontes</h2><ul class="sources">{lis}</ul>'
            f'<p class="note">Posição face ao caso: <b>corrobora</b> sustenta a ocorrência, '
            f'<b>contradiz</b> contesta-a (ex.: entidade sem indícios), <b>neutro</b> apenas regista.</p></section>')


def timeline_block(c) -> str:
    steps = c.get("timeline") or []
    if not steps:
        return ""
    lis = "".join(
        f'<li><span class="tdate">{esc(long_date(s["date"]))}</span>{esc(s["text"])}</li>'
        for s in steps)
    return (f'<section class="panel"><h2>Como se desenrolou</h2>'
            f'<ol class="timeline">{lis}</ol></section>')


def case_page(c, cases) -> str:
    ok = c["status"] == "confirmado"
    status_label = "Confirmado" if ok else "Por confirmar"
    url = f"{SITE}/caso/{c['_slug']}.html"
    title = f"{c['entity']} — ciberataque em 2026 | PTCyberattack"
    desc = truncate(f"{c['entity']} ({c['sector']}, {long_date(c['occurredOn'])}): {c['summary']}")
    geo = c.get("district") or "Nacional"
    if geo != "Nacional" and c.get("region") and c["region"] != geo:
        geo_label = f"{geo} · {c['region']}"
    else:
        geo_label = geo
    related = [x for x in cases if x["sector"] == c["sector"] and x["id"] != c["id"]]
    related.sort(key=lambda x: (x["occurredOn"], x["id"]), reverse=True)
    related = related[:6]
    related_html = ""
    if related:
        lis = "".join(
            f'<li><a href="{esc(x["_slug"])}.html">{esc(x["entity"])}</a>'
            f'<span>{esc(x["dateLabel"])} 2026 · {"Confirmado" if x["status"] == "confirmado" else "Por confirmar"} · {esc(x["attackType"])}</span></li>'
            for x in related)
        related_html = (f'<section class="panel"><h2>Outros casos em {esc(c["sector"])}</h2>'
                        f'<ul class="related">{lis}</ul></section>')
    source_html = (f'<a class="source" href="{esc(c["sourceUrl"])}" target="_blank" rel="noopener noreferrer">'
                   f'Notícia: {esc(c["sourceName"])} ↗</a>') if c.get("sourceUrl") else \
                  f'<span class="source">{esc(c["sourceName"])}</span>'
    caveat = "" if ok else ('<p class="note">Caso <b>por confirmar</b>: alegação, reivindicação de grupo ou '
                             'venda de dados sem confirmação pública da entidade. Só passa a confirmado com '
                             'corroboração da entidade, de uma autoridade ou da imprensa.</p>')
    return f"""<!DOCTYPE html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="Daniel Pereira">
<link rel="canonical" href="{esc(url)}">
<link rel="alternate" type="application/rss+xml" title="PTCyberattack — casos novos (RSS)" href="../feed.xml">
<meta property="og:type" content="article">
<meta property="og:site_name" content="PTCyberattack">
<meta property="og:title" content="{esc(c['entity'])} — ciberataque em 2026 ({status_label.lower()})">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{SITE}/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="PTCyberattack — ciberataques a entidades portuguesas em 2026">
<meta property="og:locale" content="pt_PT">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(c['entity'])} — ciberataque em 2026 ({status_label.lower()})">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{SITE}/og-image.png">
<style>
{CSS}
</style>
</head>
<body>
<header class="wrap">
  <nav>
    <a class="logo" href="../">PT<span>Cyberattack</span></a>
    {render_navlinks("../")}
  </nav>
</header>
<main class="wrap">
  <p class="eyebrow">Caso · {esc(c['sector'])} · 2026</p>
  <h1>{esc(c['entity'])}</h1>
  <div class="meta">
    <span class="tag {'status-ok' if ok else 'status-warn'}">● {status_label}</span>
    {leak_pill(c)}
    <span class="tag">{esc(c['dateLabel'])} 2026</span>
    <span class="tag">{esc(c['sector'])}</span>
    <span class="tag">{esc(geo_label)}</span>
    <span class="tag">{esc(c['attackType'])}</span>
  </div>
  <section class="panel">
    <p class="summary">{esc(c['summary'])}</p>
    {caveat}
    <p style="margin:16px 0 0">{source_html}</p>
  </section>
  {structured_block(c, status_label, geo_label)}
  {timeline_block(c)}
  {sources_block(c)}
  {base_block(c)}
  {related_html}
  <a class="back" href="../#casos">← Voltar ao registo de casos</a>
</main>
<footer>
  <div class="wrap">
    <div><b style="color:var(--text)">PTCyberattack</b> · Autor: Daniel Pereira</div>
    <div>Registo público de ciberataques a entidades portuguesas em 2026 · <a href="../">Todos os casos</a> · <a href="../feed.xml">RSS</a> · <a href="../data.json">data.json</a></div>
  </div>
</footer>
</body>
</html>
"""


def main() -> None:
    verify_index_nav_sync()
    data = json.loads((BASE_DIR / "data.json").read_text(encoding="utf-8"))
    cases = assign_slugs(data["incidents"])
    out = BASE_DIR / "caso"
    out.mkdir(exist_ok=True)
    wanted = set()
    for c in cases:
        name = f"{c['_slug']}.html"
        wanted.add(name)
        (out / name).write_text(case_page(c, cases), encoding="utf-8")
    removed = []
    for f in out.glob("*.html"):
        if f.name not in wanted:
            f.unlink()
            removed.append(f.name)
    print(f"{len(cases)} páginas em {out}" + (f"; removidas obsoletas: {removed}" if removed else ""))


if __name__ == "__main__":
    main()
