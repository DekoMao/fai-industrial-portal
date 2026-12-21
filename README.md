# Portal FAI Industrial

**Inspeção de Primeiro Artigo (FAI) — Offline-First + FastAPI + Docker**

Aplicação estruturada para apoiar engenheiros de NPI, Qualidade e Operações (com foco no Polo Industrial de Manaus e fornecedores Tier 2/3) a sair de planilhas soltas e PDFs dispersos na liberação de ramp-up.

> Princípio editorial: **"A qualidade é construída, não inspecionada."**

## Duas camadas no mesmo repositório

1. **Demo estática (GitHub Pages):** `docs/index.html`
   - Roda 100% no navegador, sem backend.
   - Matriz de Prontidão FAI em 4 blocos (12 critérios), calculadora automática de **cobertura de CTQs (%)**, **Ppk preliminar** com gráfico visual LIE/LSE, decisão **GO / GO com restrição / NO-GO**, cópia de parecer e exportação JSON.
   - Ative no GitHub em **Settings → Pages → Source: Branch `main`, folder `/docs`**.

2. **Edição on-premise robusta (FastAPI + Docker):** `app/`
   - API REST documentada em `/docs` (Swagger UI).
   - Persistência local em **SQLite (modo WAL)** com volume Docker persistente (pronta para migração PostgreSQL).
   - **Trava real de aprovação:** bloqueia aprovação (`HTTP 409`) enquanto a decisão calculada for `NO-GO`.
   - **Trilha de auditoria** (`audit_logs`) registrando criação, aprovação ou retenção com autor, papel e data/hora UTC.
   - Exportação de relatório em **CSV** (`/api/dossiers/{id}/export.csv`).
   - **PWA offline-first** (`manifest.json` + `sw.js`) para consulta em áreas da fábrica onde o Wi-Fi oscila.

## Como rodar com Docker (recomendado para fábrica)

```bash
cp .env.example .env
docker compose up -d --build
```

Acesse:
- Aplicação: `http://localhost:8000`
- Documentação da API (Swagger): `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/api/health`

## Como rodar localmente sem Docker (Python 3.11+)

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Endpoints principais

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Status do serviço |
| `GET` | `/api/blocks` | Definição dos 4 blocos e 12 critérios FAI |
| `POST` | `/api/evaluate` | Calcula CTQ%, Ppk e decisão GO/NO-GO sem gravar |
| `GET` | `/api/dossiers` | Lista pacotes FAI salvos |
| `POST` | `/api/dossiers` | Cria e avalia um novo pacote FAI |
| `POST` | `/api/dossiers/{id}/approve` | Aprova pacote (bloqueia `NO-GO` com `HTTP 409`) |
| `POST` | `/api/dossiers/{id}/hold` | Retém pacote para ação corretiva |
| `GET` | `/api/dossiers/{id}/audit` | Consulta trilha de auditoria |
| `GET` | `/api/dossiers/{id}/export.csv` | Exporta resumo do pacote em CSV |

## Testes automatizados

```bash
python3 -m pip install httpx
PYTHONPATH=. python3 tests/test_api.py
```

Para testar a demo em Chromium (Node.js e Playwright):

```bash
npm install --no-save playwright
npx playwright install chromium
node tests/test_demo.cjs
```

## Regras deste gate simulado

- O modo CSV/Leituras calcula o Ppk só com os dados brutos selecionados. Uma série inválida gera NO-GO sem Ppk e bloqueia a exportação JSON até a correção. Use ponto decimal em CSV separado por vírgulas, ou vírgula decimal com valores separados por espaço, ponto e vírgula ou quebra de linha.
- Neste exemplo, D2 (poka-yoke ou trava no MES) é obrigatório. Status pendente, com restrição ou ausente bloqueia a decisão; os demais critérios não foram reclassificados. Em um projeto real, defina as travas obrigatórias com base no risco e nos critérios do cliente.
- A API reavalia o gate ao tentar aprovar, inclusive para dossiês antigos. Avaliações históricas e registros de auditoria não são reescritos.

## Limites técnicos explícitos

- A ferramenta padroniza a avaliação de prontidão FAI, o cálculo estatístico preliminar (`Ppk`) e a trilha de aprovação local. Ela **não** substitui automaticamente certificação ISO/IATF, nem valida sozinha premissas de normalidade ou sistemas de medição (MSA).
- Para implantação multi-planta em produção, recomenda-se adicionar autenticação corporativa (OAuth2/SSO ou JWT), backup agendado do volume `/app/data` e HTTPS via proxy reverso (Nginx/Caddy).
