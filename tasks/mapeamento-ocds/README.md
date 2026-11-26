# Mapeamento OCDS das contratações de medicamentos do DF

Parte das contratações do país inteiro, em OCDS, e chega a um único arquivo com
as contratações de medicamentos do governo do DF e os contratos delas, no padrão
da Open Contracting Partnership (OCDS 1.1.5). Tudo roda num comando, em quatro
etapas:

1. **DF:** fica com os processos cujo comprador está no DF e é da esfera
   Distrital;
2. **Medicamentos:** desses, fica com os que têm algum item de medicamento e
   monta uma tabela de itens;
3. **Contratos:** liga a eles os contratos e empenhos do Contratos.gov.br;
4. **Pacote OCDS:** grava o resultado como pacote de releases, que passa no
   validador da OCP.

As tasks `coleta-*` só baixam os dados; toda a manipulação fica aqui. As funções
estão em [`src/utils.py`](src/utils.py) e o comando, em
[`src/mapeia_ocds.py`](src/mapeia_ocds.py).

## Como rodar

```bash
python tasks/mapeamento-ocds/src/mapeia_ocds.py --ano 2025
```

Normalmente ele roda pelo [`run-medicamentos-df.sh`](../../run-medicamentos-df.sh),
da raiz, logo depois da coleta de contratações de cada ano. Antes, é preciso ter:

- a coleta de contratações do ano, da task
  [coleta-contratacoes](../coleta-contratacoes/README.md): é lido o
  `*_contratacoes_{ano}.jsonl` mais recente;
- os contratos e os itens dos contratos, da task
  [coleta-contratos](../coleta-contratos/README.md) (`--arquivo contratos` e
  `--arquivo itens`): é lido o `*_contratos_anual_*.csv` e o `*_itens_anual_*.csv`
  mais recentes de cada pasta `outputs/anual/{ano}/`, de todos os anos baixados,
  qualquer que seja o ano pedido, porque o contrato de uma contratação de 2025
  pode estar no arquivo de 2026. Se o mesmo contrato ou item (`id`) estiver em
  mais de um ano, vale o do ano mais recente. Sem os itens, o comando roda e
  avisa no log, e os contratos ficam sem `items`;
- a lista de medicamentos do CATMAT em `data/catmat/catmat.csv`, extraída do
  banco de medicamentos da Transparência Brasil. **Fica fora do Git**: é preciso
  copiá-la para esse caminho.

"Mais recente" é pelo nome do arquivo, que começa com a data e a hora da coleta.
Os arquivos usados ficam no log. Python 3.10 ou superior, só com a biblioteca
padrão. Em 2025, o `.jsonl` tem 4,56 GB e a execução leva cerca de um minuto.

## 1. DF

Fica o processo cujo comprador atende a duas condições:

1. `address.region == "DF"`;
2. a classificação de esquema `BRA-ESFERA` em `details.classifications` tem
   `description == "Distrital"`.

O comprador é a parte de `parties[]` com o mesmo `id` de `buyer.id`; outras
partes, como um fornecedor de Brasília, não contam.

- A UF é a da unidade que fez a compra, não a da sede do órgão.
- A esfera separa o governo do DF dos demais compradores sediados no DF. Saem os
  órgãos federais (esfera "Federal"), como o Ministério da Saúde, e as entidades
  que a fonte classifica como "Não se Aplica": empresas públicas, Sistema S e
  consórcios. Entre essas estão três empresas do GDF, a CAESB, o Metrô DF e a
  Emater-DF, que também ficam de fora. A Emater-DF aparece como "Distrital" num
  processo e como "Não se Aplica" em outro; vale o que a fonte declara em cada
  processo.
- Processo sem UF do comprador fica de fora, e o log mostra quantos foram.

## 2. Medicamentos

Um item é medicamento quando o `catalogItemCode` do lote dele (o lote com o `id`
igual ao `relatedLot` do item) está no `codigo_item` do `catmat.csv`. Os códigos
são comparados como texto sem zeros à esquerda. Um item sem lote ou sem código
fica de fora. O processo entra se tiver pelo menos um item de medicamento, e
entra **inteiro**, com os outros itens, lotes e adjudicações.

**Nem todo item tem código.** Em 2025, 1.615 dos 13.854 itens do governo do DF
(12%) vêm sem `catalogItemCode` e sem descrição, por isso não há como saber o que
são.

### Tabela de itens

Uma linha por item de medicamento e adjudicação. Um item adjudicado a dois
fornecedores sai em duas linhas; um item sem adjudicação sai numa linha só, com
as colunas da adjudicação vazias.

| Coluna | Origem na release OCDS |
| --- | --- |
| `ocid` | `ocid` |
| `tender_id` | `tender.id`, a chave de 17 dígitos (UASG + modalidade + número + ano) |
| `objeto` | `tender.description` |
| `comprador_cnpj`, `comprador_nome` | parte com o mesmo `id` de `buyer.id`: `identifier.id` e `name` |
| `comprador_esfera`, `comprador_poder` | `details.classifications` do comprador, esquemas `BRA-ESFERA` e `BRA-PODER` |
| `unidade_codigo`, `unidade_nome` | `additionalIdentifiers[0]` do comprador (a UASG) |
| `item_id` | `tender.items[].id` |
| `catmat_codigo` | `catalogItemCode` do lote do item |
| `nome_pdm` | `nome_pdm` do `catmat.csv` |
| `descricao_item` | `description` do item |
| `unidade_fornecimento` | `unit.name` do item |
| `quantidade`, `valor_unitario_estimado` | `quantity` e `unit.value.amount` do item |
| `ncm`, `situacao_item` | `ncmNbsCode` e `statusDetails` do lote do item |
| `award_id`, `award_data` | `awards[].id` e `date` |
| `fornecedor_documento`, `fornecedor_nome` | `awards[].suppliers[]`: o CNPJ ou o CPF sem o prefixo `BR-CNPJ-`/`BR-CPF-`, e o nome; vários fornecedores são separados por " \| " |
| `quantidade_adjudicada`, `valor_unitario_adjudicado`, `situacao_adjudicacao` | `quantity`, `unit.value.amount` e `statusDetails` do item dentro da adjudicação |

## 3. Contratos

Um contrato pertence à contratação cujo `tender.id` é igual à chave de 17
dígitos montada do CSV: `unidade_compra` (6) + `codigo_modalidade` (2) + número
(5) e ano (4) de `licitacao_numero`. Uma contratação pode ter vários contratos.

A chave depende do número da licitação que o órgão informou ao cadastrar o
contrato, e às vezes ele está errado: em 2025, um contrato de concurso público
apontava para uma compra de álcool 70%. Por isso, o contrato só entra se passar
por duas regras; o que não passa sai do pacote e fica listado no log, com a
contratação, o número, o fornecedor e o motivo:

1. **Fornecedor:** o fornecedor do contrato tem de estar entre os vencedores da
   contratação, achado pelas regras abaixo.
2. **Item de medicamento:** pelo menos um item do contrato tem de ser um item de
   medicamento da licitação (ids iguais, ver "Itens do contrato"). Um contrato
   sem itens no CSV de itens não passa. Sem nenhum CSV de itens, a regra não é
   aplicada, e o log avisa.

A adjudicação de onde saiu o contrato é achada pelo fornecedor, com estas regras,
nesta ordem; cada uma só vale se apontar para uma única adjudicação:

1. **CNPJ:** o fornecedor da adjudicação (`suppliers[].id`) é `BR-CNPJ-` + o CNPJ
   do contrato sem pontuação.
2. **Raiz do CNPJ:** outra filial da mesma empresa (os 8 primeiros dígitos).
3. **Nome:** para fornecedor estrangeiro, que no CSV tem um código genérico (como
   `EX2500516`) e não CNPJ, o nome do contrato é o início do nome do vencedor
   ("MULTICARE PHARMACEUTICALS" e "MULTICARE PHARMACEUTICALS LLC"). Se casar com
   mais de um, vale o único sem CNPJ brasileiro.

Quando o fornecedor venceu mais de uma adjudicação, os **itens do contrato**
desempatam: vale a única dessas adjudicações que tem algum dos itens do contrato.
Se os itens estiverem em mais de uma, o contrato entra, mas sem adjudicação
identificada. Se o fornecedor não estiver em nenhuma, o contrato sai (regra 1).

Os contratos entram de um de dois jeitos, como pede o guia do OCDS:

- **Contratação sem registro de preços:** os contratos vão para `contracts[]` da
  própria release, e o `awardID` é o `id` da adjudicação achada. Quando ela não é
  identificável (o fornecedor venceu mais de uma, e os itens não desempatam), a
  release ganha uma adjudicação nova, com `id`
  `contrato-{id do contrato}`, o fornecedor e uma descrição dizendo que foi
  criada a partir do contrato. É o que o guia "Awards and contracts" pede quando
  só se conhece o contrato; o `awardID` não aceita `null`.
- **Registro de preços (SRP):** o guia "Framework agreements" trata o SRP como
  acordo-quadro, em que cada compra feita a partir da ata é um processo de
  contratação próprio. A release do pregão fica exatamente como veio, e cada
  contrato ou empenho vira uma release nova, logo depois dela:

| Campo | Valor |
| --- | --- |
| `ocid` | `{ocid do pregão}-contrato-{id do contrato}` |
| `id` e `date` | `{ocid}-{date}`; `date` é a data de assinatura, ou a de publicação, ou a da release do pregão |
| `tag`, `initiationType` | `compiled` e `tender`, como as releases de origem |
| `relatedProcesses` | uma ligação `framework`, `scheme` `ocid`, ao `ocid` do pregão |
| `tender.id` | o `id` da adjudicação da ata achada pelas regras acima; se não achada, o `tender.id` do pregão |
| `buyer` e `parties` | o comprador é a UASG que assinou o contrato, que pode não ser a do pregão (participante ou carona), e o fornecedor; os dois copiados das releases quando aparecem nelas |
| `awards` | uma adjudicação `1`, com o fornecedor, o valor e a data de assinatura do contrato |
| `contracts` | o contrato, com `awardID` `1` e os itens, com os ids dos itens do pregão |

O comprador é procurado pela UASG nas `parties` de todas as releases. Se não
aparece, o CSV não traz o CNPJ do órgão, e o id fica `BR-UASG-{código}`.

### Campos do contrato

Seguem a coluna "5. Contract" da planilha de mapeamento OCDS (aba "2. Data
Elements", linhas 125 a 162), feita para a API `1_consultarContratos`; aqui vale
o campo equivalente do CSV.

| OCDS | CSV |
| --- | --- |
| `id` | `id` |
| `awardID` | regras acima |
| `title` | `tipo` + `numero`, como `Contrato 00038/2025` ou `Empenho 2025NE000381` |
| `description` | `objeto` + `(processo …)` |
| `status` | `Ativo` → `active`, `Inativo` → `terminated` |
| `value` | `valor_global` (BRL) |
| `accumulatedValue` | `valor_acumulado` (BRL); campo extra, fora do padrão OCDS |
| `period` | `vigencia_inicio`, `vigencia_fim` e a duração em dias |
| `dateSigned` | `data_assinatura` |
| `milestones` | uma parcela de pagamento (`type` `payment`) por `num_parcelas`, com `valor_parcela` |
| `items` | os itens do contrato, do CSV de itens (abaixo) |

As datas ficam como `AAAA-MM-DDT00:00:00-03:00`: a fonte só traz o dia, que é do
calendário de Brasília. Data ou valor vazio ou inválido é omitido, sem descartar
o contrato.

### Itens do contrato

O CSV de itens tem uma linha por item de contrato, ligada ao contrato por
`contrato_id`. Os campos seguem a seção "item de contratos" da mesma planilha,
feita para a API `2_consultarContratosItem`:

| OCDS | CSV |
| --- | --- |
| `items[].id` | `tender.id` + `numero_item_compra` (5 dígitos), o mesmo id do item na licitação, como na planilha (o item 00007 da compra 25000505900982025 é `2500050590098202500007`) |
| `items[].description` | `catmatseritem_id`, que, apesar do nome, traz o nome do item, e não o código |
| `items[].classification` | copiada do item da licitação com o mesmo id, porque o CSV não traz o código do item |
| `items[].quantity` | `quantidade` |
| `items[].unit.value` | `valorunitario` (BRL) |
| `items[].totalValue` | `valortotal` (BRL); campo extra, fora do padrão OCDS |

Às vezes a fonte tem o mesmo item da compra cadastrado duas vezes no mesmo
contrato, com a mesma quantidade e os mesmos valores e só a data de inclusão
diferente. Fica só o cadastro mais recente, para o item não contar em dobro (o
OCDS também exige `id` único entre os itens do contrato).

## 4. Pacote OCDS

O JSON é um pacote de releases (*release package*), como o OCDS exige para
publicar:

| Campo | Valor |
| --- | --- |
| `uri` | a pasta desta task no GitHub |
| `version` | `1.1` |
| `publishedDate` | o momento da geração, no horário de Brasília |
| `publisher` | Transparência Brasil, que publica este arquivo derivado |
| `license` | CC BY 4.0, a mesma da fonte |
| `publicationPolicy` | este README |
| `extensions` | as 8 extensões declaradas pelo pacote da API OCDS do Compras.gov.br, de onde vêm as releases; a publicação 157 traz só as releases, sem esse cabeçalho |
| `releases` | as releases com medicamento, na ordem da coleta, mais as compras de SRP |

## Saídas

Ficam em `outputs/`, que o Git ignora (exceto o `.gitkeep`). Cada execução grava
arquivos novos, com a data e a hora no nome, e nada é sobrescrito.

```text
outputs/
├── {ano}/{AAAAMMDD}_{HHMMSS}_itens_medicamentos_df_{ano}.csv
├── {ano}/{AAAAMMDD}_{HHMMSS}_contratacoes_contratos_medicamentos_df_{ano}.json
└── LOGS/mapeia-ocds-{ano}-{AAAAMMDD}_{HHMMSS}.log
```

Os arquivos são UTF-8 e passam por um `.part`, que só ganha o nome final no fim.
O log traz os arquivos de entrada, o funil (processos e itens no país, no DF, na
esfera Distrital e de medicamento), os contratos ligados, os descartados e o motivo de cada um, por
qual regra a adjudicação de cada um foi achada, as adjudicações criadas, os compradores sem CNPJ e o total de releases.

Códigos de saída: 0 gravado; 1 linha inválida no `.jsonl`, catálogo sem as
colunas `codigo_item` e `nome_pdm` ou erro de leitura ou escrita; 2 entrada não
encontrada ou ano inválido.

## Números de 2025

| Etapa | Processos | Itens |
| --- | --- | --- |
| Brasil | 294.575 | 2.712.986 |
| DF | 18.717 (6,4%) | 108.109 (4,0%) |
| Esfera Distrital | 2.786 (14,9% dos do DF) | 13.854 (12,8% dos do DF) |
| Medicamentos | 158 (5,7% dos distritais) | 1.492 (10,8% dos distritais) |

A tabela de itens tem 1.495 linhas. A Secretaria de Saúde responde por 135 das
158 contratações; 106 delas são registros de preços.

Com os arquivos de contratos de 2025 e 2026, **só 1 das 158 contratações tem
contrato**: a compra de álcool 70% da Polícia Civil do DF (dispensa com
disputa 92601506000292025, pela Lei 14.133, art. 75, II), com o **Empenho 2025NE001973**, de
R$ 16.410, da 3E Serviços Integrados, que venceu o item. As outras 157 seguem no
arquivo, sem contrato. O pacote tem 158 releases.

Um segundo contrato tinha a mesma chave e foi descartado: o Contrato 00076/2025,
de R$ 4,76 milhões, com o Cebraspe, para o concurso de delegado da Polícia Civil.
O Cebraspe não venceu a compra do álcool; o contrato aponta para a licitação
errada no Contratos.gov.br. Validado contra o schema do OCDS 1.1.5: nenhum erro,
todo `awardID` aponta para uma adjudicação da mesma release, e todo comprador e
fornecedor citado está em `parties`.

## Limites

- **Quase nenhum contrato do GDF.** A Secretaria de Saúde e os demais órgãos do
  GDF não registram contratos no Contratos.gov.br, que é a fonte federal. Das 158
  contratações, só 1 tem contrato: a da Polícia Civil do DF, que é custeada pela
  União e usa os sistemas federais. Os empenhos do GDF, baixados pela task
  [coleta-empenhos](../coleta-empenhos/README.md), ainda não são ligados.
- **Empresas do GDF ficam de fora.** CAESB, Metrô DF e Emater-DF vêm com esfera
  "Não se Aplica" em parte dos processos (4 contratações de medicamento em 2025).
- **A fonte de contratos parou.** Os arquivos anuais param em 06/08/2025 (2025) e
  10/07/2026 (2026); contratos posteriores não entram.
- **"Medicamento" é a classe 6505 do catálogo:** inclui vacinas, soros, contrastes
  e antissépticos. Para um recorte mais estreito, filtre a tabela pelo `nome_pdm`.
- **O código CATMAT e o valor estimado são os informados pelo órgão.** Vale
  conferir valores muito altos.
- **O `ocid` das compras de SRP usa o prefixo do Compras.gov.br** (`ocds-914jxj`),
  com o sufixo `-contrato-{id}`, que não colide com os da fonte. Para publicar o
  arquivo como dado da Transparência Brasil, o certo é registrar um prefixo
  próprio na OCP.
- **Comprador sem CNPJ nas compras de SRP:** uma unidade que compra por ata de um
  pregão do recorte e não aparece em nenhuma release fica com o id
  `BR-UASG-{código}`. Em 2025, com o filtro da esfera Distrital, não há compras de
  SRP com contrato.
- **O SRP é reconhecido pelo texto `srp: true`** em
  `tender.procurementMethodDetails`, porque a fonte não preenche
  `tender.techniques.hasFrameworkAgreement`.

## Testes

```bash
python -m unittest discover -s tasks/mapeamento-ocds/tests -v
```

Usam arquivos pequenos montados no próprio teste e não acessam a rede. Cobrem o
filtro do DF e da esfera Distrital, o filtro de medicamentos e a tabela de itens, a busca da
adjudicação pelas três regras e o desempate pelos itens, o descarte do contrato
com fornecedor fora dos vencedores ou sem item de medicamento, os contratos com e sem
registro de preços, os itens dos contratos (ano mais recente, cadastro repetido,
id e classificação vindos da licitação), a adjudicação criada, o comprador sem
CNPJ, o pacote OCDS e o comando de ponta a ponta: arquivo mais recente, funil no
log, entradas ausentes, CSV de itens ausente e linha inválida.
