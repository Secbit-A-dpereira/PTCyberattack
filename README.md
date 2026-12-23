# PTCyberattack — Ciberataques em Portugal 2026

Site estático com o registo de ciberataques a entidades portuguesas em 2026:
quantidade total, confirmados/por confirmar, gráfico por setor, pesquisa e
filtros (setor, estado, tipo) e lista de casos com notícia associada.

## Conteúdo

- `index.html` — frontend (sem dependências; lê `data.json`)
- `data.json` — dados: 59 incidentes (48 confirmados, 11 por confirmar),
  obtidos do artifact `ciberataques-em-portugal-2026` via ação
  `listincidents` em 2026-12-21. Setores líderes: Autarquias (12) e
  Administração pública (12), seguidos de Banca e finanças (6).

Cada incidente tem: `id`, `entity`, `occurredOn`, `dateLabel`, `sector`,
`attackType`, `status` (`confirmado` | `por_confirmar`), `summary`,
`sourceName` e `sourceUrl` (pode ser `null`).

## Ver localmente

```bash
cd ptcyberattack
python3 -m http.server 8000
# abrir http://localhost:8000
```

(É preciso HTTP porque o browser bloqueia `fetch('data.json')` em `file://`.)

## Atualização

O artifact de origem atualiza-se diariamente. Para republicar: voltar a ler
`listincidents`, regenerar `data.json` (manter o mesmo esquema e atualizar
`updatedAt`) e fazer commit/push. O frontend calcula totais, gráfico e
filtros a partir dos dados — não é preciso mexer no `index.html`.

## Publicação (GitHub Pages)

1. Criar repositório público cujo nome inclua `PTCyberattack`
   (ex.: `PTCyberattack`).
2. Commit de `index.html`, `data.json` e `README.md` na raiz, branch `main`.
3. Settings → Pages → Source: `main` / root.
4. URL final: `https://<utilizador>.github.io/PTCyberattack/`

> Estado: preparado localmente, **ainda não publicado**.

## Contratos BASE.gov (2026-12-23)

Cada incidente tem `baseGov`: nas entidades públicas/Estado, NIPC do
adjudicante, total e timeline de contratos de cibersegurança núcleo
explícitos celebrados em 2023–2026 no Portal BASE (IMPIC, via
dados.gov.pt; dataset atualizado 20 dez 2026), com data, preço contratual,
fornecedor, objeto e link BASE. Preço contratual ≠ despesa paga nem
anualizada; plurianuais contam inteiros no ano de celebração; cyber dentro
de contratos IT genéricos escapa — os totais subestimam. Privadas:
`status: privado`, sem dados públicos. SIRP/SRPCBA/CGD/plataforma
GESAutarquia: `sem_adjudicante`. Ao regenerar `data.json` a partir do
artifact, preservar `baseGov` por `id` (ou recalcular do dataset IMPIC).
