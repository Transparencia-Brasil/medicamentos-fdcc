# Filtro de medicamentos do DF: design

Data: 2026-11-05. Status: implementado e depois alterado.

> **Alteração de 2026-11-06:** a task `catalogo-medicamentos` (catálogo da
> classe 6505 pela API) foi apagada. O catálogo da API casava 485 itens de
> serviço (CATSER) cujo código coincide com o de um medicamento do CATMAT. O
> filtro passou a usar a lista de medicamentos `data/catmat/catmat.csv` (6.807
> códigos, fora do Git), comparando com o `catalogItemCode` do lote. A regra da
> NCM 3003/3004 e a coluna `criterio` saíram. A task também passou a gravar as
> releases inteiras dos processos com medicamento (`.jsonl` e `.json`), e o
> `run-medicamentos-df.sh`, na raiz, encadeia a coleta e o filtro. As seções
> abaixo descrevem o desenho original.

## Objetivo

Separar, nas contratações do Compras.gov.br (OCDS, publicação 157) com
comprador no DF, os itens que são medicamentos, e gravá-los numa tabela com uma
linha por item × adjudicação. Essa tabela vai ser a base do join com o CSV de
contratos do Contratos.gov.br (parte 2, com spec própria).

"DF" é o critério que o `filtra_df.py` já usa: todo comprador cuja parte em
`parties[]` tem `address.region == "DF"`, inclusive órgãos federais (decisão do
usuário: opção B, "tudo do DF").

## Contexto medido (dados de 2025)

- `_df.jsonl` de 2025: 18.717 processos, 108.109 itens.
- O código CATMAT do item está em `tender.items[].classification.id` (com
  `scheme` "CNBS") e em `tender.lots[].catalogItemCode`; os dois são iguais em
  100% dos itens. 99.414 itens (92%) têm código.
- A NCM (`lots[].ncmNbsCode`) está em só 8.882 lotes; 106 itens têm NCM
  3003/3004 sem código CATMAT.
- A classe 6505 ("Drogas e Medicamentos") não vem no JSON. A API
  `GET {COMPRAS_API_BASE_URL}/modulo-material/4_consultarItemMaterial?codigoClasse=6505`
  lista 12.409 itens (ativos e inativos), 25 páginas com `tamanhoPagina=500`.
  Resposta: `{"resultado": [...], "totalRegistros", "totalPaginas", "paginasRestantes"}`;
  cada item tem `codigoItem`, `codigoClasse`, `codigoPdm`, `nomePdm`,
  `descricaoItem`, `statusItem`, `codigo_ncm`, `dataHoraAtualizacao`.
- O `dicionario-medicamentos-ocds.csv` de `mapeamento-ocds` tem só 5.771
  códigos e não é usado.
- `awards[].items[].id` aponta para `tender.items[].id` em 100% dos casos; 550
  itens têm mais de uma adjudicação.

## Desenho

Duas tasks novas, cada uma com `src/`, `tests/`, `outputs/` (ignorado pelo Git,
com `.gitkeep`) e `README.md`, seguindo o padrão de `coleta-contratacoes`.

### Task 1: `tasks/catalogo-medicamentos/`

**`src/baixa_catalogo.py`**, só com a biblioteca padrão (`urllib`).

- Uso: `python baixa_catalogo.py SAIDA.csv`.
- Base da URL em `COMPRAS_API_BASE_URL`, com o padrão
  `https://dadosabertos.compras.gov.br`. O timeout vem de
  `API_TIMEOUT_SECONDS`, com o padrão 30. O Python lê só `os.environ`; quem lê
  o `.env` é o `.sh`, que exporta as variáveis.
- Paginação: `codigoClasse=6505&tamanhoPagina=500&pagina=N`, de 1 até o
  `totalPaginas` da primeira resposta.
- Sem novas tentativas: qualquer erro de rede, HTTP diferente de 200 ou JSON
  inválido encerra com código 1, e basta rodar de novo.
- Entram os itens ativos e os inativos (`statusItem` false), porque um processo
  antigo pode usar um código desativado depois.
- Verificações antes de gravar, que pegam uma paginação instável (se alguma
  falhar, código 1 e nada gravado):
  - o total de linhas é igual ao `totalRegistros` da primeira página;
  - o `codigoItem` não se repete.
- Saída: CSV em UTF-8 (sem BOM), com as colunas `codigo_item, codigo_pdm,
  nome_pdm, descricao_item, status_item, codigo_ncm, data_hora_atualizacao`,
  gravado via `{saida}.part` e renomeado no fim.
- Imprime um resumo: total de registros, páginas e linhas gravadas.
- Códigos de saída: 0 gravado; 1 rede, API ou verificação; 2 argumentos
  inválidos ou saída já existente.

**`src/run-catalogo-medicamentos.sh`**

- Roda a partir da raiz do repositório. Escolhe o Python como o
  `run-coleta-contratacoes.sh` (`.venv` da raiz, depois `python3` e `python`,
  versão 3.10 ou superior).
- Lê `COMPRAS_API_BASE_URL` e `API_TIMEOUT_SECONDS` do `.env` da raiz, do mesmo
  jeito que o `run-coleta-contratacoes.sh` lê o `COLETOR_CONTRATACOES_DIR`, e as
  exporta. O ambiente tem precedência.
- Grava em `outputs/{AAAAMMDD_HHMMSS}_catmat_6505.csv`.
- Log em `outputs/LOGS/run-catalogo-medicamentos-{AAAAMMDD_HHMMSS}.log`, com o
  início, a URL base, a saída do script e o fim com o código.
- Aceita só `--help`.

### Task 2: `tasks/itens-medicamentos-df/`

**`src/filtra_medicamentos.py`**, só com a biblioteca padrão.

- Uso: `python filtra_medicamentos.py ENTRADA_df.jsonl CATALOGO.csv SAIDA.csv`.
- Lê o catálogo num dicionário `codigo_item -> nome_pdm`. Se faltar a coluna
  `codigo_item` ou `nome_pdm`, ou se o catálogo estiver vazio, código 1.
- Códigos CATMAT comparados sempre como texto normalizado: `str(int(valor))`
  dos dois lados (catálogo e `classification.id`). Um valor ausente, vazio ou
  não numérico conta como "sem código".
- Para cada release, e para cada item de `tender.items`:
  - acha o lote pelo `relatedLot`. Se o item não tiver `relatedLot`, ou se o
    lote não for achado, as colunas que vêm do lote ficam vazias e o item segue.
  - o código vem de `classification.id` (igual ao `catalogItemCode` do lote em
    100% dos itens de 2025).
  - `criterio = "catmat_6505"` se o código está no catálogo; senão,
    `criterio = "ncm_3003_3004"` se o item não tem código e a NCM do lote
    começa com 3003 ou 3004; senão o item é ignorado.
  - as adjudicações do item são os pares (award, award item) com
    `award_item.id == item.id`. Sai uma linha por par, ou uma linha com as
    colunas de adjudicação vazias se não houver nenhum.
- Colunas, nesta ordem:

| Coluna | Origem |
| --- | --- |
| `ocid` | `ocid` |
| `tender_id` | `tender.id` (17 dígitos: UASG + modalidade + número + ano) |
| `objeto` | `tender.description` |
| `comprador_cnpj` | `parties[comprador].identifier.id` |
| `comprador_nome` | `parties[comprador].name` |
| `comprador_esfera` | `parties[comprador].details.classifications` com `scheme` BRA-ESFERA → `description` |
| `comprador_poder` | `parties[comprador].details.classifications` com `scheme` BRA-PODER → `description` |
| `unidade_codigo` | `parties[comprador].additionalIdentifiers[0].id` |
| `unidade_nome` | `parties[comprador].additionalIdentifiers[0].legalName` |
| `item_id` | `item.id` |
| `criterio` | `catmat_6505` ou `ncm_3003_3004` |
| `catmat_codigo` | código do item (vazio no critério NCM) |
| `nome_pdm` | catálogo (vazio no critério NCM) |
| `descricao_item` | `item.description` |
| `unidade_fornecimento` | `item.unit.name` |
| `quantidade` | `item.quantity` |
| `valor_unitario_estimado` | `item.unit.value.amount` |
| `ncm` | `lot.ncmNbsCode` |
| `situacao_item` | `lot.statusDetails` |
| `award_id` | `award.id` |
| `award_data` | `award.date` |
| `fornecedor_documento` | `award.suppliers[].id` sem o prefixo `BR-{esquema}-` (CNPJ ou CPF) |
| `fornecedor_nome` | `award.suppliers[].name` |
| `quantidade_adjudicada` | `award_item.quantity` |
| `valor_unitario_adjudicado` | `award_item.unit.value.amount` |
| `situacao_adjudicacao` | `award_item.statusDetails` |

  - O comprador é a parte com o mesmo `id` de `buyer.id`, como no
    `filtra_df.py`.
  - O `award.value` não é atribuído ao item, porque soma todos os itens da
    adjudicação.
  - As duas colunas do fornecedor juntam todos os fornecedores do award, na
    ordem em que vêm, separados por " | ". Com um fornecedor só, que é o caso
    comum, fica só o valor.
  - Um campo ausente fica vazio no CSV.
- Saída: CSV em UTF-8 (sem BOM), gravado via `{saida}.part`.
- Linha que não é JSON válido, ou sem a estrutura de release: `ValueError` com
  o número da linha, código 1 e nada gravado.
- Imprime um resumo: processos lidos, itens de medicamento por critério e
  linhas gravadas.
- Códigos de saída: 0 gravado; 1 dados inválidos ou erro de leitura e escrita;
  2 argumentos inválidos, entrada inexistente ou saída já existente.

**`src/run-itens-medicamentos-df.sh`**

- Uso: `--anos ANO ...`, com o ano atual como padrão. Valida os anos como o
  `run-coleta-contratacoes.sh`.
- O catálogo é o `*_catmat_6505.csv` mais recente em
  `tasks/catalogo-medicamentos/outputs/`. Se não houver, código 2.
- Para cada ano, a entrada é o `*_contratacoes_{ano}_df.jsonl` mais recente em
  `tasks/coleta-contratacoes/outputs/{ano}/`. "Mais recente" é pelo nome, que
  começa com a data e a hora. Se não houver, o ano termina com código 2 e os
  demais seguem.
- Grava em `outputs/{ano}/{AAAAMMDD_HHMMSS}_itens_medicamentos_df_{ano}.csv`.
- Log em `outputs/LOGS/run-itens-medicamentos-df-{anos}-{AAAAMMDD_HHMMSS}.log`,
  com os arquivos de entrada usados, a saída do script e
  `Ano {ano}: código {c}`.
- O código final é o maior entre os anos; um código do Python acima de 2 vira 1.

## Testes

`unittest`, sem rede, com dados pequenos montados no próprio teste.

- `tasks/catalogo-medicamentos/tests/`:
  - paginação, com `urlopen` substituído por respostas falsas;
  - falha num erro HTTP;
  - falha quando o total não bate com `totalRegistros` ou quando um código se
    repete;
  - conteúdo e colunas do CSV;
  - o `.part` não sobra depois de uma falha;
  - códigos de saída.
- `tasks/itens-medicamentos-df/tests/`:
  - item pelo CATMAT, com o código numérico ou em texto; item pela NCM sem
    código; item com NCM 3004 mas com código fora do catálogo, que fica de
    fora; item que não é medicamento; item sem lote;
  - item com 0, 1 e 2 adjudicações; award com 2 fornecedores; fornecedor CPF;
  - comprador escolhido pelo `id`; esfera e poder;
  - linha inválida, catálogo inválido e códigos de saída.
- Testes dos `.sh`, com o padrão de `test_run_coleta.py`, pulados se não
  houver Bash:
  - `run-catalogo-medicamentos.sh`: só o caso feliz (CSV, log e código 0),
    com um Python falso;
  - `run-itens-medicamentos-df.sh`: a escolha do arquivo mais recente, a falta
    de catálogo ou de `_df.jsonl`, o log e os códigos.

## Documentação

- Um README em cada task nova: objetivo, fonte, pré-requisitos, como rodar,
  saídas, códigos de saída, limites conhecidos e testes.
- No README de `coleta-contratacoes`:
  - trocar "A seleção dos medicamentos ainda vai ser definida" e o limite "Ainda
    não há seleção de medicamentos" por um ponteiro para
    `itens-medicamentos-df`;
  - corrigir a nota sobre o CATMAT: o código está em `classification.id` (com
    `scheme` "CNBS") e em `lots[].catalogItemCode`; a classe vem do catálogo.

## Ponto a verificar na implementação

No exemplo inspecionado, `award_item.unit.value.amount` vinha 0,0. Antes de
fechar a task 2, medir nos itens de medicamento de 2025 em quantos esse valor
e o `valor_unitario_estimado` são maiores que zero. Se a maioria vier zerada,
registrar em "Limites conhecidos" e avisar o usuário, já que isso afeta a
análise de preços. O desenho não muda.

## Fora do escopo

- O join com o CSV de contratos (parte 2). A chave já está identificada:
  `tender_id` = `unidade_compra`(6) + `codigo_modalidade`(2) + número(5) +
  ano(4) de `licitacao_numero`, e ela confere com `informacao_complementar` em
  99,98% dos contratos de 2025.
- O uso do `dicionario-medicamentos-ocds.csv`, de outras classes CATMAT (por
  exemplo, a 6510, de materiais cirúrgicos) e de busca por texto na descrição.
