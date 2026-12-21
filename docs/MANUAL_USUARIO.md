# Manual e Tutorial do Usuário — Portal FAI Industrial

**Matriz de Prontidão FAI (4 Blocos · 12 Critérios) · Cobertura de CTQs · Ppk Preliminar**  
*Versão do documento: 1.0 · Dezembro/2026 · Por Wanderley Uchôa*

---

## 1. Para que serve o Portal FAI Industrial

O **Portal FAI Industrial** padroniza a avaliação de prontidão antes de liberar um produto novo (NPI) ou mudança relevante para o *ramp-up* de produção. Ele responde a uma pergunta objetiva:

> **O processo e as evidências atuais sustentam a produção em escala — ou só funcionaram no cuidado manual do piloto?**

O projeto existe em duas camadas no mesmo repositório:
- **Demo Estática (`docs/index.html` / GitHub Pages):** roda 100% no navegador (sem servidor), salva automaticamente no `localStorage` e serve para triagem rápida, reuniões de NPI e demonstração comercial.
- **Edição On-Premise (`app/` + FastAPI + Docker):** roda dentro da rede da planta com banco SQLite (modo WAL), trava `HTTP 409` contra aprovação de pacotes `NO-GO`, trilha de auditoria e exportação CSV.

---

## 2. Tour rápido pela interface (5 minutos)

### Passo 1 — Escolha um ponto de partida (canto superior direito)
- **Simulação NO-GO:** carrega o exemplo didático de 30 conjuntos (13/20 CTQs = `65,0%`, `Ppk = 0,88`), mostrando como o portal barra uma liberação com risco oculto.
- **Exemplo GO:** carrega um pacote completo (20/20 CTQs = `100%`, `Ppk = 1,56` e os 12 critérios `OK`).
- **Limpar:** zera a avaliação para você preencher um caso real do zero.

### Passo 2 — Leia a faixa superior (resumo executivo)
- **Decisão do Gate:** `GO`, `GO COM RESTRIÇÃO` ou `NO-GO`, com o motivo principal logo abaixo.
- **Cobertura CTQs:** percentual de características críticas com medição objetiva validada.
- **Ppk Preliminar:** índice real considerando a centragem da média (meta mínima de referência: `≥ 1,33`).
- **Matriz FAI:** total de itens marcados como `OK` entre os 12 critérios (`A`, `B`, `C`, `D`).

### Passo 3 — Edite os dados do pacote
Clique em **Editar dados** na linha logo abaixo do resumo para informar:
- **Produto / Conjunto** (ex.: *Placas PCBAs + painel frontal*)
- **Código / Revisão (ECN)** (ex.: *PN-4420-REV03*)
- **Linha / Fornecedor** (ex.: *SMT-02 · Tier 2 Injeção*)
- **Amostra piloto (un.)** (ex.: *30*)

Clique em **Fechar** quando terminar; os dados ficam salvos automaticamente neste navegador.

---

## 3. Tutorial passo a passo das 3 abas

### Aba 1 — Matriz FAI (4 blocos · 12 critérios)
Cada critério traz uma etiqueta de referência industrial (`AS9102 Form 1/2/3`, `Balloon`, `ECN`, `MSA`, `PPAP`, `MES`, `CAPA`) e três estados possíveis:
- **OK:** evidência objetiva verificada.
- **Restr.:** pendência não crítica com plano de ação e contenção antes de subir cadência.
- **Pend.:** sem evidência válida.

**Dicas de uso:**
- Clique no título de qualquer bloco (**A**, **B**, **C** ou **D**) para abrir ou recolher. Por padrão, apenas o bloco com pendência crítica inicia aberto.
- Use o filtro **Só pendências** em reuniões de gate para focar direto no que trava a liberação.
- Clique no ícone de **comentário** ao lado de um item para registrar o número do relatório, responsável ou prazo.

**Os 4 blocos:**
- **Bloco A — Configuração e documentação** (*crítico, trava NO-GO*)
- **Bloco B — Cobertura de CTQs e evidência** (*crítico, trava NO-GO*)
- **Bloco C — Instrumento e estabilidade** (*estatística preliminar*)
- **Bloco D — Travas de chão de fábrica** (*contenção e escala*)

### Aba 2 — CTQs & Ppk
1. **Cobertura de CTQs:** informe o **Total no desenho/PFMEA** e quantas possuem **medição objetiva validada** (não conte "OK visual" onde a característica é quantitativa).
2. **Capacidade Preliminar (2 modos de entrada):**
   - **Resumo (x̄, s):** digite `LIE`, `LSE`, `Média (x̄)` e `Desvio-padrão (s)` quando já tiver os dados consolidados.
   - **CSV / Leituras:** cole os valores brutos (com ponto decimal se usar CSV separado por vírgulas; com vírgula decimal, separe as leituras por espaço, ponto e vírgula ou quebra de linha), clique em **Importar CSV** ou teste com **Usar amostra 30 un.** O portal calcula `n`, `x̄`, `s`, `Pp`, `Ppl`, `Ppu`, `Ppk`, leituras fora da especificação e desenha o **histograma + curva LIE/LSE**.

**Como ler o diagnóstico automático (`Pp × Ppk`):**
- **`Pp ≥ 1,33` e `Ppk < 1,33` (problema de centragem):** a dispersão cabe na tolerância, mas a média está deslocada. Priorize centralizar o processo antes de mexer no ferramental.
- **`Pp < 1,33` (problema de variação):** a dispersão em si é larga demais para a tolerância. Reduza variação de processo ou de medição (MSA) antes de escalar.
- **`Pp ≥ 1,33` e `Ppk ≥ 1,33`:** processo estreito e bem posicionado dentro dos limites.

### Aba 3 — Decisão & Exportação
Mostra o veredito final, todos os motivos que geraram a decisão e o **Parecer Técnico** pronto para uso:
- **Copiar parecer:** copia o texto limpo para colar em e-mail, Teams ou registro no QMS.
- **Exportar JSON:** baixa o pacote estruturado (`schema_version: 1.1`), compatível com arquivamento ou integração.
- **Imprimir / PDF:** gera uma versão limpa de impressão com os blocos abertos automaticamente.

---

## 4. Regras de decisão do Gate

- **GO:** 100% dos blocos **A** e **B** concluídos, cobertura de CTQs em **100%**, `Ppk ≥ 1,33` e todos os critérios de **C/D** OK, incluindo a trava D2 validada.
- **GO COM RESTRIÇÃO:** blocos **A/B** e CTQs completos, **D2 validada** e `Ppk ≥ 1,00`; aplica-se quando `Ppk < 1,33` ou há até **2** restrições/pendências não críticas em **C/D** (exige ação fechada e contenção antes de subir cadência).
- **NO-GO:** qualquer pendência no bloco **A** ou **B**, cobertura de CTQs `< 100%`, trava **D2** não validada (obrigatória neste gate simulado), `Ppk < 1,00`, dados inválidos ou mais de 2 restrições/pendências em **C/D**. No modo bruto, leituras inválidas bloqueiam o Ppk e a exportação JSON; o resumo não é reaproveitado.

---

## 5. Publicação no GitHub Pages e execução via Docker

### Publicar a demo estática no GitHub Pages
1. Suba o conteúdo da pasta `fai-industrial-portal` para o repositório `DekoMao/fai-industrial-portal`.
2. No GitHub, acesse **Settings → Pages**.
3. Em **Source**, escolha **Deploy from a branch**, selecione **`main`** e a pasta **`/docs`**.
4. Salve e aguarde o deploy verde.

### Rodar a edição robusta (FastAPI + Docker)
```bash
cp .env.example .env
docker compose up -d --build
```
- Aplicação web: `http://localhost:8000`
- Documentação interativa da API (Swagger): `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/api/health`

Na edição com backend, pacotes com decisão **`NO-GO`** ficam bloqueados para aprovação (`HTTP 409`), e toda criação, aprovação ou retenção grava registro na trilha de auditoria (`GET /api/dossiers/{id}/audit`).

---

## 6. Limites técnicos e boas práticas

- **Amostra pequena é triagem:** 30 peças ajudam a detectar deslocamento grosseiro e falta de centragem, mas não substituem estudos de estabilidade em múltiplos lotes, turnos e matérias-primas.
- **Premissa estatística:** o cálculo simples de `Pp`/`Ppk` assume distribuição aproximadamente normal. Em processos com múltiplas cavidades ou forte assimetria, estratifique por cavidade antes de decidir.
- **Escopo regulatório:** o portal organiza o pacote de evidências e a lógica de gate, mas não substitui sozinho certificação ISO/IATF, aprovação de cliente nem análise de MSA.

---

*Princípio editorial: "A qualidade é construída, não inspecionada."*
