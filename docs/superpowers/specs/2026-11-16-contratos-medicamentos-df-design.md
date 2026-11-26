# Contratos nas contratações de medicamentos do DF

Data: 2026-11-16. Status: aprovado; primeiro teste com 2025.

## Objetivo

Gerar um JSON único com as 681 contratações de medicamentos do DF de 2025, cada uma com o
bloco OCDS `contracts[]` preenchido a partir do CSV de contratos do Contratos.gov.br. É o
último passo do fluxo planejado em `fluxo-medicamentos-df.excalidraw`. Fora do escopo:
empenhos do GDF, atas de registro de preço e qualquer outro cruzamento.

## Medido em 2026-11-16 (contratações de 2025)

| Arquivos de contratos | Contratos | Contratações com contrato |
| --- | --- | --- |
| só 2025 | 313 | 151 de 681 (22%) |
| 2025 + 2026 | 914 | 264 de 681 (39%) |

- O arquivo anual traz os contratos pelo ano de alteração, não pelo da contratação, e os dois
  estão incompletos (param em 06/08/2025 e 10/07/2026). Por isso entram os dois anos.
- 21 contratos aparecem nos dois arquivos; vale a versão do arquivo mais recente.
- Uma contratação pode ter vários contratos (até 88): `contracts` é uma lista, sem limite.
- Todos os casamentos são de órgãos federais; o GDF não usa o Contratos.gov.br.
- Neste OCDS, cada adjudicação junta todos os itens de um fornecedor. Dos 914 contratos, 874
  têm exatamente uma adjudicação com o CNPJ do fornecedor, 35 não têm nenhuma e 5 têm mais de uma.
- As datas vêm como `2025-02-12` no arquivo de 2025 e `2025-02-12 00:00:00.0000000` no de 2026.
  O arquivo de 2025 tem 3 datas inválidas, como `20223-07-10`, nenhuma nos contratos que casam.

## Abordagens consideradas

1. **Nova task, um script Python (escolhida).** Lê o JSON de medicamentos e os CSVs de
   contratos e grava o JSON unido. Simples e isolada.
2. Estender a `itens-medicamentos-df` para já gravar com contratos. Descartada: misturaria o
   filtro com a junção e prenderia o filtro à coleta de contratos, que roda à parte.
3. Gerar `contracts` como releases separadas (uma release por contrato). Descartada: o pedido é
   um documento único, e o padrão do projeto é release compilada.

## Design

Task `tasks/contratos-medicamentos-df/`, com `src/junta_contratos.py`, `tests/` e `outputs/`.

```bash
python tasks/contratos-medicamentos-df/src/junta_contratos.py --ano 2025
```

**Entradas**, escolhidas pelo nome mais recente, como nas outras tasks:

- o `_contratacoes_medicamentos_df_{ano}.jsonl` mais recente de `itens-medicamentos-df/outputs/{ano}/`;
- o CSV mais recente de cada pasta `coleta-contratos/outputs/anual/{ano}/` existente.

Nada é fixo em 2025: `--ano` só escolhe o JSON de medicamentos, e os contratos de todos os
anos baixados entram sempre, qualquer que seja o ano pedido, porque o contrato de uma
contratação pode estar no arquivo de qualquer ano. Entre arquivos, o mesmo `id` de contrato
fica com a versão do ano mais recente.

**Chave:** `unidade_compra`(6) + `codigo_modalidade`(2) + número(5) + ano(4) de
`licitacao_numero` = `tender.id`, a mesma regra já validada.

**Mapeamento de cada linha do CSV para um item de `contracts[]`.** Segue a coluna "5. Contract"
da planilha de mapeamento do usuário ("2. Data Elements", linhas 125 a 162), que foi feita para a
API `1_consultarContratos`; aqui vale o campo equivalente do CSV.

| OCDS | CSV | Origem |
| --- | --- | --- |
| `id` | `id` | o CSV não tem `numeroControlePncpContrato` |
| `awardID` | `id` da única adjudicação com `suppliers[].id` = `BR-CNPJ-` + CNPJ sem pontuação; omitido se houver nenhuma ou mais de uma | regra deste design |
| `title` | `tipo` + `numero` (ex.: `Contrato 00038/2025`) | planilha |
| `description` | `objeto` + ` (processo {processo})` | planilha, sem `informacao_complementar` |
| `status` | `Ativo` → `active`, `Inativo` → `terminated` | regra deste design |
| `value` | `valor_global`, em BRL | planilha |
| `accumulatedValue` | `valor_acumulado`, em BRL (campo extra, fora do padrão OCDS) | planilha |
| `period` | `startDate` = `vigencia_inicio`, `endDate` = `vigencia_fim`, `durationInDays` = diferença em dias quando há as duas | planilha |
| `dateSigned` | `data_assinatura` | regra deste design |
| `milestones` | um por parcela (`num_parcelas`): `id` `parcela-{n}`, `title` `Parcela {n} de {N}`, `type` `payment`, `value` = `valor_parcela` em BRL | planilha |

Ficam de fora, de propósito: o que a planilha manda para `parties`, `tender`, `awards` e `date`
(a release já traz esses dados do OCDS de origem); `receitaDespesa` em `value` (é um indicador, e
vale "Despesa" em todos os 914); `documents` a partir do tipo (não há arquivo; o tipo já está no
título); `classification` pela categoria (fora do contrato OCDS, sem código no CSV, "Compras" em
907 de 914); e os campos que o CSV não tem (`numeroControlePncpContrato`,
`totalDespesasAcessorias`, `dataHoraExclusao`, `contratoExcluido`).

As datas viram `AAAA-MM-DDT00:00:00-03:00`: são datas do calendário de Brasília, e a planilha
pede não acrescentar `Z` por suposição. Data vazia ou inválida fica fora do contrato, sem
descartar o contrato; valor não numérico também fica fora. `num_parcelas` vazio, zero ou não
inteiro não gera `milestones`. Os contratos de cada contratação ficam ordenados por `id`.

**Saída:** `outputs/{ano}/{AAAAMMDD}_{HHMMSS}_contratacoes_contratos_medicamentos_df_{ano}.json`,
uma lista JSON com as mesmas 681 releases, na mesma ordem. A release só ganha a chave
`contracts` quando tem algum contrato; o resto fica como veio.

**Log** em `outputs/LOGS/`: arquivos de entrada, contratações com contrato, total de contratos,
contratos por caso de `awardID` (uma, nenhuma, várias) e datas inválidas ignoradas.

**Códigos de saída:** 0 gravado; 1 erro de leitura ou escrita; 2 entrada não encontrada ou
argumento inválido.

## Revisão 1 (2026-11-23): de acordo com o guia da OCP

O validador da OCP apontou 40 contratos sem `awardID`, e a leitura do guia do OCDS 1.1.5
mostrou dois desvios de modelo, que o usuário pediu para corrigir:

1. **Registro de preços é acordo-quadro.** O guia "Framework agreements" modela as compras
   feitas a partir da ata como processos de contratação próprios (segunda etapa), com `ocid`
   novo e `relatedProcesses` do tipo `framework` apontando para o pregão, e diz que o objeto
   `Contract` não serve para o acordo que só cria a estrutura de compra. Agora a release do
   pregão SRP fica como veio, e cada contrato vira uma release nova logo depois dela, com
   `tender.id` igual ao id da adjudicação da ata. Isso vale para 643 dos 914 contratos.
2. **Contrato sem vencedor identificado.** O guia "Awards and contracts" pede, quando só se
   conhece o contrato, preencher `awards.id` e `awards.suppliers`. O `awardID` não aceita
   `null`. Agora, fora do SRP, cria-se uma adjudicação `contrato-{id}` com o fornecedor.

A busca da adjudicação ganhou duas regras depois do CNPJ: raiz do CNPJ (filial) e nome,
para fornecedor estrangeiro. Decisões minhas: o sufixo `-contrato-{id}` no `ocid` com o
prefixo da fonte; o comprador procurado pela UASG nas parties das releases, com
`BR-UASG-{código}` quando não acha; `tender.id` do pregão quando a adjudicação da ata não é
identificável; e o `tag` `compiled` nas releases novas, como nas de origem.

Ficam para depois, se houver necessidade: contrato e empenho para o mesmo vencedor
(possível contagem dupla, 3 contratações) e os campos fora do padrão (`accumulatedValue`,
`milestones[].value`).

## Fica com quem implementa

Nomes internos, estrutura dos testes e formato das mensagens de log.
