#!/usr/bin/env python3
"""Resumo legível por IA do PTCyberattack.

Motivo (teste real com o Gemini, 25 dez 2026): chats de IA leem o data.json
com truncagem e não confirmam os totais, porque os contadores do site são
dinâmicos e o array de incidents é longo. Este script gera, sempre a partir
dos incidents (nunca à mão, para não dessincronizar):

  1. bloco "resumo" no TOPO do data.json (antes de incidents), com totais,
     agregados por mês/setor/tipo/geografia, CNCS, BASE e nota de rigor;
  2. resumo.json — ficheiro pequeno e estável: agregados + 15 casos mais
     recentes (entidade/data/estado/setor/fonte);
  3. llms.txt — descrição, links, contagens e regras de rigor para LLMs.

Uso: python3 gerar-resumo.py   (depois de campos-estruturados.py;
campos-estruturados.py já o chama no fim)
"""
import json
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SITE = "https://secbit-a-dpereira.github.io/PTCyberattack/"
NOTA = ("Registo público de casos de ciberataques a entidades portuguesas em "
        "2026 que se tornaram públicos nas notícias — não é uma estatística "
        "oficial. 'confirmado' = corroboração pela entidade, uma autoridade ou "
        "a imprensa; 'por_confirmar' = alegação/reivindicação sem confirmação "
        "pública, nunca apresentar como facto. O CNCS publica apenas "
        "agregados sem lista de entidades — os dois números não são "
        "comparáveis um para um. Valores BASE = preço contratual de contratos "
        "de cibersegurança de entidades públicas, não despesa paga.")


def build_resumo(data):
    inc = data["incidents"]
    confirmed = sum(1 for c in inc if c["status"] == "confirmado")
    months = Counter(c["occurredOn"][:7] for c in inc if c.get("occurredOn"))
    geo = data.get("geography", {})
    # geografia sempre dos incidents (o bloco geography pode ficar stale)
    districts = dict(Counter(c.get("district") or "Nacional" for c in inc))
    regions = dict(Counter(c.get("region") or "Nacional" for c in inc))
    data["geography"] = {"districts": districts, "regions": regions,
                         "method": geo.get("method", "")}
    base = data.get("baseGov", {})
    return {
        "total": len(inc),
        "confirmados": confirmed,
        "porConfirmar": len(inc) - confirmed,
        "atualizadoEm": data.get("updatedAt"),
        "casosPorMes": dict(sorted(months.items())),
        "casosPorSetor": dict(Counter(c["sector"] for c in inc).most_common()),
        "casosPorTipoAtaque": dict(
            Counter(c["attackType"] for c in inc).most_common()),
        "geografia": {
            "nacional": districts.get("Nacional", 0),
            "distritos": {k: v for k, v in sorted(
                districts.items(), key=lambda kv: -kv[1]) if k != "Nacional"},
            "regioes": regions,
            "nota": geo.get("method", ""),
        },
        "cncs": {"incidentes": 5797, "ate": "2026-12-14",
                 "nota": "Agregado oficial CNCS via Lusa; sem lista de "
                         "entidades, não comparável um para um com este registo."},
        "baseGovTotais": {
            "contratos": base.get("contracts"),
            "precoContratual": base.get("total"),
            "entidades": base.get("publicEntities"),
            "nota": "Preço contratual (em regra sem IVA) de contratos cyber "
                    "2023–2026 de entidades públicas atacadas; não é despesa "
                    "paga nem prova de eficácia.",
        },
        "notaDeRigor": NOTA,
        "fontesParaIA": {
            "resumo": SITE + "resumo.json",
            "dadosCompletos": SITE + "data.json",
            "feedRss": SITE + "feed.xml",
            "llmsTxt": SITE + "llms.txt",
            "site": SITE,
        },
    }


def recent_cases(data, n=15):
    inc = sorted(data["incidents"],
                 key=lambda c: (c.get("occurredOn") or "", c["id"]),
                 reverse=True)[:n]
    return [{
        "entidade": c["entity"],
        "data": c.get("occurredOn"),
        "estado": c["status"],
        "setor": c["sector"],
        "tipoAtaque": c.get("attackType"),
        "distrito": c.get("district"),
        "fonte": c.get("sourceName"),
        "fonteUrl": c.get("sourceUrl"),
    } for c in inc]


def llms_txt(r):
    meses = ", ".join(f"{k}: {v}" for k, v in r["casosPorMes"].items())
    setores = ", ".join(f"{k}: {v}" for k, v in r["casosPorSetor"].items())
    return f"""# PTCyberattack — Ciberataques a entidades portuguesas em 2026

> Registo público, da autoria de Daniel Pereira, dos ciberataques a entidades
> portuguesas em 2026 que se tornaram públicos nas notícias, com setor, fonte
> ligada a cada caso e distinção entre confirmado e por confirmar. Atualizado
> diariamente. Não é uma estatística oficial.

## Números atuais (atualizado em {r['atualizadoEm']})

- Total de casos: {r['total']} ({r['confirmados']} confirmados, {r['porConfirmar']} por confirmar)
- Casos por mês: {meses}
- Casos por setor: {setores}
- Geografia: {r['geografia']['nacional']} de âmbito nacional/sem distrito; restantes por distrito no resumo.json
- Contexto oficial: CNCS registou 5.797 incidentes até 14 dez 2026 (agregados apenas, sem lista de entidades — não comparável um para um)
- Portal BASE: {r['baseGovTotais']['contratos']} contratos cyber, {r['baseGovTotais']['precoContratual']} EUR de preço contratual 2023–2026 em {r['baseGovTotais']['entidades']} entidades públicas atacadas (preço contratual, não despesa paga)

## Dados para leitura por IA (por esta ordem)

- [Resumo em JSON — agregados + casos recentes]({SITE}resumo.json): ficheiro pequeno, comece por aqui
- [Dados completos em JSON]({SITE}data.json): bloco "resumo" no topo, depois todos os casos com fontes e timeline
- [Site]({SITE}): página principal com mapa, filtros e casos por mês
- [Feed RSS]({SITE}feed.xml): casos mais recentes primeiro

## Regras de rigor

- Distinguir sempre casos confirmados de alegações/reivindicações por confirmar; nunca apresentar uma alegação como facto.
- É um registo de casos públicos nas notícias, não uma estatística oficial.
- CNCS publica apenas agregados; os dois números não são comparáveis um para um.
- Valores BASE são preço contratual, não despesa paga nem prova de eficácia.
- Entidades de âmbito nacional não devem ser forçadas a um distrito.
- Se não conseguir aceder aos links, diga-o em vez de inventar números ou casos.
"""


INDEX_FIELDS = (
    "id", "entity", "occurredOn", "dateLabel", "sector", "district", "region",
    "attackType", "status", "summary", "sourceName", "sourceUrl", "baseGov",
)


def build_index_data(data):
    slim_incidents = []
    for inc in data.get("incidents", []):
        item = {}
        for k in INDEX_FIELDS:
            if k not in inc:
                continue
            if k == "baseGov" and isinstance(inc[k], dict):
                item[k] = {bk: bv for bk, bv in inc[k].items() if bk != "contracts"}
            else:
                item[k] = inc[k]
        slim_incidents.append(item)
    return {
        "updatedAt": data.get("updatedAt"),
        "incidents": slim_incidents,
    }


def build_base_contracts(data):
    contracts_map = {}
    for inc in data.get("incidents", []):
        bg = inc.get("baseGov")
        if isinstance(bg, dict) and bg.get("count", 0) > 0 and bg.get("contracts"):
            contracts_map[str(inc["id"])] = bg["contracts"]
    return contracts_map


def main():
    path = BASE_DIR / "data.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    resumo = build_resumo(data)
    # "resumo" primeiro, antes de incidents, para leitura truncada apanhar os totais
    ordered = {"resumo": resumo}
    for k, v in data.items():
        if k != "resumo":
            ordered[k] = v
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    (BASE_DIR / "resumo.json").write_text(
        json.dumps({"resumo": resumo, "casosRecentes": recent_cases(data)},
                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (BASE_DIR / "llms.txt").write_text(llms_txt(resumo), encoding="utf-8")
    index_data = build_index_data(data)
    base_contracts = build_base_contracts(data)
    (BASE_DIR / "index-data.json").write_text(
        json.dumps(index_data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    (BASE_DIR / "base-contracts.json").write_text(
        json.dumps(base_contracts, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    print(f"resumo: {resumo['total']} casos "
          f"({resumo['confirmados']} confirmados, "
          f"{resumo['porConfirmar']} por confirmar); "
          f"resumo.json + llms.txt + index-data.json + base-contracts.json gerados")


if __name__ == "__main__":
    main()
