# Mapeamento OCDS: a manipulação dos dados numa task só

Data: 2026-11-24. Status: aprovado pelo usuário.

## Intenção

Havia mais scripts de manipulação do que o necessário, espalhados por três tasks: o filtro do
DF e a conversão para JSON dentro da `coleta-contratacoes`, o filtro de medicamentos na
`itens-medicamentos-df` e a junção dos contratos na `contratos-medicamentos-df`. O usuário
queria tudo na task `mapeamento-ocds`, com as funções num `utils.py`. As tasks `coleta-*`
passam a só baixar dados, como os coletores.

## Desenho

```
tasks/mapeamento-ocds/
├── src/utils.py         funções: filtro do DF, filtro de medicamentos, junção dos contratos, pacote OCDS
├── src/mapeia_ocds.py   um comando, --ano: DF → medicamentos → contratos → pacote OCDS
├── tests/
├── outputs/{ano}/       tabela de itens (CSV) e pacote final (JSON)
└── README.md
```

- `mapeia_ocds.py --ano 2025` lê o `.jsonl` completo mais recente da coleta de contratações,
  o `data/catmat/catmat.csv` e os CSVs de contratos, numa passada só pelo `.jsonl`: conta o
  funil (processos e itens no país, no DF e de medicamento), monta a tabela de itens e guarda
  as releases com medicamento. Depois junta os contratos e grava o pacote OCDS.
- Saem os arquivos intermediários (`_df.jsonl`, `_df.json`, `_contratacoes_medicamentos_df`):
  nada os lia além do passo seguinte. Ficam a tabela de itens e o pacote final.
- A `coleta-contratacoes` só baixa e descompacta. O orquestrador roda a coleta e, se der
  certo, o mapeamento.
- As regras de negócio não mudam: o resultado de 2025 tem de sair igual ao das tasks antigas
  (tabela de itens e releases do pacote).
- O script antigo `mapeamento-compras-ocds.py` (projeto da cesta de preços) é apagado, a
  pedido do usuário.

## Revisão 1 (2026-11-24): itens dos contratos

A pedido do usuário, os contratos ganharam `items`, vindos do CSV anual de itens do
Contratos.gov.br (`comprasnet-contratos-anual-itens-{ano}.csv`). O `coletor-contratos`
ganhou `--arquivo contratos|itens`, e a task `coleta-contratos` repassa a opção.

- Campos pela seção "item de contratos" da planilha de mapeamento: `id` = `tender.id` +
  número do item na compra (o mesmo id do item da licitação), `description`, `quantity`,
  `unit.value` e `totalValue`. O CSV não traz o código do item; a `classification` vem do
  item da licitação com o mesmo id.
- O mesmo item da compra cadastrado duas vezes no mesmo contrato (idênticos, só a data
  de inclusão muda) fica só com o cadastro mais recente.
- Quando o fornecedor venceu mais de uma adjudicação, os itens do contrato desempatam.
- Em 2025: 3.293 itens em 912 dos 914 contratos; o desempate resolveu 3 dos 5 casos de
  "várias adjudicações".

## Revisão 2 (2026-11-24): só o governo do DF

A pedido do usuário, o filtro do DF passou a exigir, além de `address.region == "DF"`,
a esfera `Distrital` (`BRA-ESFERA` em `details.classifications` do comprador). Saem os
órgãos federais e as entidades "Não se Aplica" (empresas públicas, Sistema S,
consórcios), inclusive CAESB, Metrô DF e Emater-DF quando vêm assim; o usuário escolheu
seguir o que a fonte declara, sem lista manual de empresas do GDF.

- O funil ganhou a etapa "Esfera Distrital", entre DF e Medicamentos.
- Em 2025: 2.786 processos distritais, 158 com medicamento, só 1 com contrato (Polícia
  Civil do DF, 2 contratos). O GDF quase não usa o Contratos.gov.br.

## Revisão 3 (2026-11-24): o contrato tem de ser da contratação

Um contrato de concurso público (Cebraspe) entrou na compra de álcool 70% da Polícia Civil
do DF porque o número da licitação estava errado no Contratos.gov.br. A pedido do usuário,
o contrato só entra se:

1. o fornecedor estiver entre os vencedores da contratação (CNPJ, raiz, nome ou desempate
   pelos itens). Antes, o contrato sem vencedor ganhava uma adjudicação criada; agora sai.
   A adjudicação criada fica só para o fornecedor que venceu mais de uma, sem desempate;
2. algum item do contrato for item de medicamento da licitação. Sem o CSV de itens, a
   regra não se aplica.

Os descartados vão para o log, com o motivo. Em 2025: o contrato do Cebraspe sai; fica o
Empenho 2025NE001973 (3E, álcool etílico).

## Fica com quem implementa

Nomes internos, mensagens de log e a organização dos testes.
