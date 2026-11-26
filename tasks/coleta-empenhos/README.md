# Coleta de empenhos (Portal da Transparência do DF)

Baixa o arquivo anual de despesa do Portal da Transparência do DF,
`Despesa_{ano}.zip`, e o salva em `outputs/`, exatamente como veio da fonte. O
ZIP traz as notas de empenho do GDF e as tabelas ligadas a elas (subelemento,
descrição dos itens, liquidações e pagamentos). Descompactar, recortar os
medicamentos e cruzar com as contratações fica para tasks seguintes.

A coleta em si é feita pelo repositório
[coletor-empenhos](https://github.com/Transparencia-Brasil/coletor-empenhos).
Esta task só o chama, define onde o arquivo será salvo e guarda o log.

## Pré-requisitos

1. Um clone local do `coletor-empenhos`, com o `.venv` dele criado e as
   dependências instaladas (ver o README daquele repositório).
2. A variável `COLETOR_EMPENHOS_DIR` no `.env` da raiz deste repositório,
   apontando para esse clone. Um caminho relativo é resolvido a partir da raiz
   deste repositório; uma variável definida no ambiente tem precedência.

```bash
COLETOR_EMPENHOS_DIR=../coletor-empenhos
```

## Como rodar

De qualquer pasta, informe o ano:

```bash
bash tasks/coleta-empenhos/src/run-coleta-empenhos.sh --ano 2025
```

O portal só publica a despesa por ano (de 2009 a 2026); não há coleta mensal. O
ano é validado pelo coletor: fora do formato de quatro dígitos, encerra com
código 2 antes de acessar a fonte. Este script aceita só `--ano` (também na forma
`--ano=2025`) e `--help`; o destino é definido pela task, por isso `--saida` não
é aceito.

## Saídas

Ficam em `outputs/`, que o Git ignora (exceto o `.gitkeep`):

```text
outputs/
├── {ano}/{AAAAMMDD}_{HHMMSS}_despesa_{ano}.zip
└── LOGS/run-coleta-empenhos-{ano}-{AAAAMMDD}_{HHMMSS}.log
```

A data e a hora no nome são as do início da execução. Cada execução gera um
arquivo novo, e nada é sobrescrito: as cópias se acumulam até serem removidas
manualmente.

O log registra o ano, o destino, o commit do `coletor-empenhos` usado (com aviso
se houver alterações locais nele) e toda a saída do coletor, inclusive o
`Last-Modified` do arquivo na fonte, que indica a versão dos dados.

## Códigos de saída

| Código | Situação |
| --- | --- |
| 0 | Arquivo salvo. |
| 1 | Falha de rede, HTTP diferente de 200 e 404, download incompleto, conteúdo que não é ZIP ou erro de escrita. |
| 2 | Argumento inválido ou não aceito, coletor não encontrado, ano não publicado (404) ou destino já existente. |

## Limites conhecidos

- **Só o GDF:** órgãos federais com sede no DF não estão no arquivo. A Secretaria
  de Saúde é a UG 170101.
- **Formato dos CSVs:** Latin-1, separador `¨` e aspas sem escape dentro do
  texto. O `pandas.read_csv` não os lê direto.

## Testes

```bash
python -m unittest discover -s tasks/coleta-empenhos/tests -v
```

Usam um coletor falso e não acessam a rede.
