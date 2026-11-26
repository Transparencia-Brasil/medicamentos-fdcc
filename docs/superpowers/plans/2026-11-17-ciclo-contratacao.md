# Ciclo da contratação: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** uma página HTML que conta, etapa por etapa, o pregão SRP 90113/2025 do Ministério da Saúde, do planejamento aos contratos e empenhos.

**Architecture:** página estática única, com os dados do caso escritos nela; os valores são conferidos contra os arquivos de origem por um script de checagem antes de publicar.

**Tech Stack:** HTML, CSS e JS sem bibliotecas; Python (biblioteca padrão) só para a checagem.

**Spec:** `docs/superpowers/specs/2026-11-17-ciclo-contratacao-design.md`

## Global Constraints

- Contrato de página do Artifact: sem `<html>/<head>/<body>`, `<title>` no topo, tokens de cor com claro e escuro, gutter lateral com `max(16px, env(...))`, sem rolagem horizontal a 400px, só Google Fonts como recurso externo.
- Todo número da página sai dos dois arquivos citados no spec; nenhum valor inventado.
- Pontos de atenção escritos como perguntas, nunca como conclusão.

## Review Focus

- Um valor da página diferente da fonte (data, R$, percentual): a checagem do Step 1 compara cada número com os arquivos.
- Linha do tempo ilegível no celular: vira lista vertical abaixo de 640px.
- Texto escuro sobre fundo escuro em algum tema: tudo por tokens.
- Links do PNCP quebrados: usar exatamente `link_compra_pncp` e `link_ata_pncp` da tabela de atas.
- Citação legal errada: só os artigos já no spec (28, I; 24; 55, I, a; 84; 86; 95; 18; 12, VII), cada um com o que diz.

---

### Task 1: página do ciclo

**Files:**
- Create: `tasks/ciclo-contratacao/docs/ciclo-contratacao.html`
- Create (descartável, fora do repositório): script de checagem dos fatos no scratchpad

- [ ] **Step 1: Escrever a checagem dos fatos** — lê a release `ocds-914jxj-25000505901132025` e as atas de `id_compra` `25000505901132025` e verifica: edital 17/09/2025, propostas até 30/09/2025 (13 dias), 16 itens, 3 adjudicados em 11/11/2025 somando R$ 18.080, 13 itens com valor estimado 0, 3 atas (00203 e 00204 em 02/12/2025, 00224 em 09/12/2025), contratos 00055/2026 (R$ 4.000, 27/02/2026), 00101/2026 (R$ 2.988, 08/04/2026) e empenho 2026NE000313 (R$ 612, 23/03/2026), e os percentuais de uso das atas.
- [ ] **Step 2: Rodar a checagem** — Expected: todas as asserções passam (se alguma falhar, corrigir o spec antes da página).
- [ ] **Step 3: Escrever a página** conforme a seção "A página" do spec.
- [ ] **Step 4: Uma olhada no preview** (claro, escuro, celular) e uma rodada de ajustes.
- [ ] **Step 5: Publicar** como artefato privado, `icon` "timeline".

Sem commit: o usuário não pediu commit neste repositório.

### Task 2: refazer a página no desenho combinado (revisão 2 do spec)

**Files:**
- Modify: `tasks/ciclo-contratacao/docs/ciclo-contratacao.html` (reescrita; mesma URL do artefato)

- [ ] **Step 1: Escrever a página** — cenas da narrativa com gráfico fixo de 16 linhas (estados: abertura, edital, resultado, atas, compras), barra fixa de contadores, cenas que faltam hachuradas, perguntas numeradas, mapa de fluxo em SVG com chave R$/itens e painel por nó, caderno de perguntas e fontes. Números só da checagem da Task 1, mais as contas derivadas: desconto R$ 1.300 (1.000 + 300), saldo R$ 10.480 (6.880 + 3.012 + 588), 58%.
- [ ] **Step 2: Conferir as contas derivadas** com um script (soma das faixas por coluna no modo R$ e no modo itens).
- [ ] **Step 3: Uma captura local** (Edge headless, se existir) em largura de desktop e de celular; uma rodada de ajustes.
- [ ] **Step 4: Republicar** no mesmo caminho de arquivo (mantém a URL).
