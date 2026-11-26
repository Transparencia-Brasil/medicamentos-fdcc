# Contratos nas contratações de medicamentos do DF: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** gravar um JSON com as contratações de medicamentos do DF de um ano, cada uma com `contracts[]` vindo dos CSVs de contratos do Contratos.gov.br.

**Architecture:** uma task nova, `tasks/contratos-medicamentos-df/`, com um único script Python. Ele lê o `.jsonl` de medicamentos do ano pedido e os CSVs de contratos de todos os anos baixados, casa os dois pela chave de 17 dígitos e grava uma lista JSON e um log.

**Tech Stack:** Python 3.10+, só a biblioteca padrão (`csv`, `json`, `argparse`, `logging`), `unittest`.

**Spec:** `docs/superpowers/specs/2026-11-16-contratos-medicamentos-df-design.md`

## Global Constraints

- Sem dependências novas; mesmo estilo da `itens-medicamentos-df` (biblioteca padrão, testes que importam de `src` via `sys.path`).
- Nada fixo em 2025: `--ano` escolhe só o `.jsonl` de medicamentos; entram os CSVs de contratos de todas as pastas `tasks/coleta-contratos/outputs/anual/{ano}/`.
- Entre arquivos, o mesmo `id` de contrato fica com a versão da pasta de ano mais recente.
- A release só ganha a chave `contracts` se tiver contrato; o resto da release fica idêntico.
- Datas no formato `AAAA-MM-DDT00:00:00-03:00`; data vazia ou inválida é omitida, e o contrato continua.
- Mapeamento do contrato conforme a tabela do spec (coluna "5. Contract" da planilha do usuário); nada é gravado em `parties`, `tender`, `awards` ou `date`.
- Códigos de saída: 0 gravado; 1 erro de leitura ou escrita; 2 entrada não encontrada ou argumento inválido.

## Review Focus

- `licitacao_numero` vazio ou fora de `NNNNN/AAAA` (ex.: `SISPP`): a linha é ignorada, sem erro. Teste em `test_chave_do_contrato`.
- CNPJ com pontuação (`25.210.463/0003-70`) contra `BR-CNPJ-25210463000370`: tem de casar. Teste em `test_award_id`.
- Datas de 2026 com hora (`2025-01-24 00:00:00.0000000`) e inválidas (`20223-07-10`). Teste em `test_data_ocds`.
- Pasta de ano de contratos sem CSV, ou com vários CSVs: pula a pasta vazia e usa o mais recente pelo nome. Teste em `test_escolhe_csvs_de_contratos`.
- `valor_global` com valor não numérico: o contrato sai sem `value`, sem derrubar a execução. Teste em `test_contrato_ocds`.

---

### Task 1: conversão de uma linha de contrato

**Files:**
- Create: `tasks/contratos-medicamentos-df/src/junta_contratos.py`
- Create: `tasks/contratos-medicamentos-df/tests/test_junta_contratos.py`

**Interfaces:**
- Produces:
  - `chave_contrato(linha: dict[str, str]) -> str | None`
  - `data_ocds(texto: str | None) -> str | None`
  - `award_id(release: dict, cnpj: str) -> tuple[str | None, str]`: devolve o id e o caso, `"uma"`, `"nenhuma"` ou `"varias"`
  - `contrato_ocds(linha: dict[str, str], award: str | None) -> dict`

- [ ] **Step 1: Write the failing tests**

```python
def test_chave_do_contrato(self):
    linha = {"unidade_compra": "153114", "codigo_modalidade": "5", "licitacao_numero": "00009/2022"}
    self.assertEqual(junta.chave_contrato(linha), "15311405000092022")
    for numero in ("", "SISPP", "9/22"):
        self.assertIsNone(junta.chave_contrato({**linha, "licitacao_numero": numero}))

def test_data_ocds(self):
    self.assertEqual(junta.data_ocds("2025-02-12"), "2025-02-12T00:00:00-03:00")
    self.assertEqual(junta.data_ocds("2025-01-24 00:00:00.0000000"), "2025-01-24T00:00:00-03:00")
    for texto in (None, "", "20223-07-10", "2025-13-40"):
        self.assertIsNone(junta.data_ocds(texto))

def test_award_id(self):
    release = {"awards": [
        {"id": "1", "suppliers": [{"id": "BR-CNPJ-25210463000370"}]},
        {"id": "2", "suppliers": [{"id": "BR-CNPJ-11111111000111"}]},
        {"id": "3", "suppliers": [{"id": "BR-CNPJ-11111111000111"}]},
    ]}
    self.assertEqual(junta.award_id(release, "25.210.463/0003-70"), ("1", "uma"))
    self.assertEqual(junta.award_id(release, "11.111.111/0001-11"), (None, "varias"))
    self.assertEqual(junta.award_id(release, "99.999.999/0001-99"), (None, "nenhuma"))
    self.assertEqual(junta.award_id({}, "25.210.463/0003-70"), (None, "nenhuma"))

def test_contrato_ocds(self):
    linha = {"id": "456014", "tipo": "Contrato", "numero": "00038/2025", "objeto": "VOLANESORSENA",
             "processo": "25000.154547/2025-11", "situacao": "Ativo", "valor_global": "100.0",
             "valor_acumulado": "60.0", "num_parcelas": "2", "valor_parcela": "50.0",
             "vigencia_inicio": "2025-02-12", "vigencia_fim": "2026-02-12", "data_assinatura": "2025-02-12"}
    self.assertEqual(junta.contrato_ocds(linha, "1"), {
        "id": "456014", "awardID": "1", "title": "Contrato 00038/2025",
        "description": "VOLANESORSENA (processo 25000.154547/2025-11)", "status": "active",
        "value": {"amount": 100.0, "currency": "BRL"},
        "accumulatedValue": {"amount": 60.0, "currency": "BRL"},
        "period": {"startDate": "2025-02-12T00:00:00-03:00", "endDate": "2026-02-12T00:00:00-03:00",
                   "durationInDays": 365},
        "dateSigned": "2025-02-12T00:00:00-03:00",
        "milestones": [
            {"id": "parcela-1", "title": "Parcela 1 de 2", "type": "payment",
             "value": {"amount": 50.0, "currency": "BRL"}},
            {"id": "parcela-2", "title": "Parcela 2 de 2", "type": "payment",
             "value": {"amount": 50.0, "currency": "BRL"}}]})
    sem = junta.contrato_ocds({**linha, "situacao": "Inativo", "valor_global": "x", "valor_acumulado": "",
                               "num_parcelas": "0", "vigencia_fim": "", "data_assinatura": ""}, None)
    self.assertEqual(sem["status"], "terminated")
    for chave in ("awardID", "value", "accumulatedValue", "dateSigned", "milestones"):
        self.assertNotIn(chave, sem)
    self.assertEqual(sem["period"], {"startDate": "2025-02-12T00:00:00-03:00"})
```

- [ ] **Step 2: Run to verify they fail**

Run: `python -m unittest discover -s tasks/contratos-medicamentos-df/tests -v`
Expected: erro de import ou `AttributeError` (funções inexistentes).

- [ ] **Step 3: Implement the four functions in `junta_contratos.py`**

Chave: `unidade_compra.zfill(6) + codigo_modalidade.zfill(2) + número.zfill(5) + ano`, com `licitacao_numero` casando `^(\d{1,5})/(\d{4})$`. Data: pega os 10 primeiros caracteres e valida com `date.fromisoformat`. CNPJ: só os dígitos, comparados com `"BR-CNPJ-" + dígitos`. Chaves sem valor (awardID, value, datas, status desconhecido) ficam fora do dict.

- [ ] **Step 4: Run to verify they pass**

Run: `python -m unittest discover -s tasks/contratos-medicamentos-df/tests -v`
Expected: OK.

### Task 2: entradas, junção e saída

**Files:**
- Modify: `tasks/contratos-medicamentos-df/src/junta_contratos.py`
- Modify: `tasks/contratos-medicamentos-df/tests/test_junta_contratos.py`
- Create: `tasks/contratos-medicamentos-df/README.md`, `tasks/contratos-medicamentos-df/outputs/.gitkeep`
- Modify: `.gitignore` (bloco `# Contratos das contratações de medicamentos: saídas e logs`), `README.md` da raiz (uma frase sobre a task)

**Interfaces:**
- Consumes: as quatro funções da Task 1.
- Produces:
  - `csvs_de_contratos(pasta_anual: Path) -> list[Path]`: o CSV mais recente (pelo nome) de cada subpasta de ano, em ordem crescente de ano
  - `carrega_contratos(csvs: list[Path], chaves: set[str]) -> dict[str, list[dict[str, str]]]`: linhas por chave; arquivos posteriores substituem o mesmo `id`
  - `junta(releases: list[dict], contratos: dict[str, list[dict]]) -> tuple[list[dict], Counter]`: o Counter traz `contratacoes_com_contrato`, `contratos`, `uma`, `nenhuma`, `varias`
  - `main(argv: list[str] | None = None) -> int`, com `--ano` (4 dígitos) e constantes `RAIZ`, `ENTRADAS = RAIZ / "tasks/itens-medicamentos-df/outputs"`, `CONTRATOS = RAIZ / "tasks/coleta-contratos/outputs/anual"`, `SAIDAS = RAIZ / "tasks/contratos-medicamentos-df/outputs"`, que os testes trocam por pastas temporárias

- [ ] **Step 1: Write the failing tests**

- `test_escolhe_csvs_de_contratos`: pastas `2025/` (dois CSVs, `20261103_…` e `20261116_…`), `2026/` (um CSV) e `2027/` vazia → `[2025/20261116_…, 2026/…]`.
- `test_carrega_contratos_ano_mais_recente_vence`: o mesmo `id` em 2025 (objeto `"antigo"`) e 2026 (objeto `"novo"`) → uma linha, com `"novo"`; linha com chave fora de `chaves` não entra.
- `test_junta`: duas releases, uma com dois contratos e outra sem → a primeira ganha `contracts` com dois itens ordenados por `id`; a segunda continua igual (`assertEqual` com a original, sem a chave `contracts`); a ordem das releases é mantida; o Counter fica com `contratacoes_com_contrato == 1` e `contratos == 2`.
- `test_main_grava_json_e_log`: monta em pasta temporária um `.jsonl` com duas releases e um CSV de contratos; `main(["--ano", "2025"])` devolve 0, grava `outputs/2025/*_contratacoes_contratos_medicamentos_df_2025.json` (lista com 2 releases) e um log em `outputs/LOGS/` que cita os arquivos de entrada e as contagens.
- `test_main_sem_entrada`: sem `.jsonl` do ano, ou sem nenhum CSV de contratos → devolve 2 e não grava saída.

- [ ] **Step 2: Run to verify they fail**

Run: `python -m unittest discover -s tasks/contratos-medicamentos-df/tests -v`
Expected: os testes novos falham com `AttributeError`; os da Task 1 continuam passando.

- [ ] **Step 3: Implement**

`csv.DictReader` com `encoding="utf-8"` e `newline=""`, lido em streaming, guardando só as linhas cuja chave está entre os `tender.id` do ano. Entrada de medicamentos: o `*_contratacoes_medicamentos_df_{ano}.jsonl` mais recente pelo nome. A saída é gravada num `.part` e renomeada no fim, com `json.dump(..., ensure_ascii=False, indent=2)`. O log vai para a saída padrão e para `outputs/LOGS/junta-contratos-{ano}-{AAAAMMDD_HHMMSS}.log`. README da task no formato dos outros: entradas, regra, saídas, números de 2025, limites (só federais; `awardID` omitido nos casos `nenhuma` e `varias`) e testes.

- [ ] **Step 4: Run to verify they pass**

Run: `python -m unittest discover -s tasks/contratos-medicamentos-df/tests -v`
Expected: OK.

- [ ] **Step 5: Run com os dados reais de 2025**

Run: `python tasks/contratos-medicamentos-df/src/junta_contratos.py --ano 2025`
Expected: código 0; o log mostra 681 releases, 264 com contrato, 914 contratos, e `awardID` uma 874, nenhuma 35, várias 5.

- [ ] **Step 6: Run all project tests**

Run: `python -m unittest discover -s tests` e o `discover` de cada task com testes (`coleta-contratacoes`, `itens-medicamentos-df`, `coleta-empenhos`, `contratos-medicamentos-df`).
Expected: todos OK.

Sem commit: o usuário não pediu commit neste repositório, e a branch tem outras alterações pendentes.
