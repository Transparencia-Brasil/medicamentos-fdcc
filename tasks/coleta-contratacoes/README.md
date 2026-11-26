# Coleta de contratações (OCDS · Compras.gov.br)

Baixa os arquivos anuais de contratações do Compras.gov.br em formato
[OCDS](https://standard.open-contracting.org/) (JSON) e os descompacta em
`outputs/`. Não filtra nem altera nada: a seleção do DF e dos medicamentos fica
na task [mapeamento-ocds](../mapeamento-ocds/README.md).

O download e a verificação de integridade são feitos pelo repositório
[coletor-contratacoes](https://github.com/Transparencia-Brasil/coletor-contratacoes).
Esta task chama o coletor uma vez por ano, descompacta o arquivo baixado e
guarda o log.

## Fonte

- [OCP Data Registry, publicação 157](https://data.open-contracting.org/en/publication/157):
  compras públicas do Governo Federal no sistema Compras.gov.br, publicadas pela
  SEGES/MGI, sob licença CC BY 4.0, atualizadas todo mês pela OCP.
- É a fonte oficial. Cobre as etapas de licitação e de adjudicação de todos os
  órgãos que usam o Compras.gov.br, do país todo, e traz **todos os itens
  comprados**, não só medicamentos.
- Há um arquivo `{ano}.jsonl.gz` por ano, de 2021 em diante, com um processo de
  contratação (release compilada OCDS) por linha.

O arquivo de 2025 tem 381 MB compactado e 4,56 GB descompactado, com 294.575
processos. O de 2026, em 04/11/2026, tinha 202.324 processos, 154 MB compactados
e 2,35 GB descompactados.

Para quem for tratar os dados, vale saber:

- Cada item traz o código do item no catálogo CATMAT em `classification.id`
  (com `scheme` "CNBS") e no `catalogItemCode` do lote, mas não a classe dele.
- O lote traz a NCM (`ncmNbsCode`), em só 8% dos lotes de 2025.
- A UF do comprador está em `address.region` da parte com o mesmo `id` de
  `buyer.id`. Em 2026, oito processos, todos do Comando da Marinha, vêm sem ela.

## Pré-requisitos

1. Um clone local do `coletor-contratacoes`, com o `.venv` dele criado e as
   dependências instaladas (ver o README daquele repositório).
2. A variável `COLETOR_CONTRATACOES_DIR` no `.env` da raiz deste repositório,
   apontando para esse clone. Um caminho relativo é resolvido a partir da raiz
   deste repositório; uma variável definida no ambiente tem precedência.
3. Espaço em disco: cada ano ocupa o `.gz` e o `.jsonl`, uns 5 GB em 2025. Para
   `--anos 2025 2026`, reserve uns 8 GB livres.

```bash
COLETOR_CONTRATACOES_DIR=../coletor-contratacoes
```

O script funciona no Git Bash e no WSL e usa o `gzip`, que vem com os dois. No
WSL, prefira o caminho relativo acima: um caminho no formato `C:\...` não é
entendido pelo Bash.

## Como rodar

De qualquer pasta:

```bash
# o ano atual
bash tasks/coleta-contratacoes/src/run-coleta-contratacoes.sh

# um ou mais anos
bash tasks/coleta-contratacoes/src/run-coleta-contratacoes.sh --anos 2025 2026
```

| Opção | Padrão | Para quê |
| --- | --- | --- |
| `--anos` | ano atual | Um ou mais anos, com quatro dígitos. |

Um ano que não tenha arquivo na fonte recebe 404 e termina com código 2, sem
impedir os demais. Este script aceita só `--anos` e `--help`. O destino é
definido pela task, por isso `--saida` não é aceito.

## Saídas

Ficam em `outputs/`, que o Git ignora (exceto o `.gitkeep`). Cada execução grava
arquivos novos, com a data e a hora no nome, e nada é sobrescrito: as coletas se
acumulam até serem removidas manualmente.

```text
outputs/
├── {ano}/
│   ├── {AAAAMMDD}_{HHMMSS}_contratacoes_{ano}.jsonl.gz
│   └── {AAAAMMDD}_{HHMMSS}_contratacoes_{ano}.jsonl
└── LOGS/run-coleta-contratacoes-{anos}-{AAAAMMDD}_{HHMMSS}.log
```

| Arquivo | Conteúdo |
| --- | --- |
| `.jsonl.gz` | O arquivo como foi publicado, verificado pelo coletor (`Content-Length` e CRC do gzip). O SHA-256 dele fica no log. |
| `.jsonl` | O mesmo conteúdo descompactado, com uma release compilada OCDS por linha. Passa por um `.part` e só ganha o nome final quando termina. |
| `LOGS/*.log` | Os anos pedidos, o commit do `coletor-contratacoes` usado (com aviso se houver alterações locais nele) e toda a saída do coletor, incluindo a URL final, que traz a versão da publicação, e o SHA-256. |

Com mais de 2 GB por ano, o `.jsonl` é pesado para abrir num editor. Para
inspecionar, prefira ler algumas linhas, por exemplo
`head -n 5 arquivo.jsonl > amostra.jsonl`.

## Códigos de saída

| Código | Situação |
| --- | --- |
| 0 | Todos os anos foram baixados e descompactados. |
| 1 | Algum ano falhou no download, na verificação de integridade ou na descompactação. |
| 2 | Argumento inválido ou não aceito, coletor não encontrado, ano não publicado (404) ou destino já existente. |

Com vários anos, o código final é o maior entre eles. O resultado de cada ano
fica no log, na linha `Ano {ano}: código {código}`.

## Limites conhecidos

- **Toda execução baixa os anos de novo:** um arquivo baixado antes não é
  reaproveitado.
- **Um ano com falha não interrompe os demais:** a coleta segue para o ano
  seguinte e termina com o maior código. Confira o log.
- **Uma interrupção (Ctrl-C) durante a descompactação** deixa o `.jsonl.part` em
  andamento, que pode passar de 2 GB, e o log sem a linha de fim. O `.jsonl` com o
  nome final nunca fica pela metade, e o `.part` pode ser apagado.

## Testes

Da raiz do repositório:

```bash
python -m unittest discover -s tasks/coleta-contratacoes/tests -v
```

Não acessam a rede. Usam um coletor falso para testar a coleta completa (o `.gz`
e o `.jsonl` gravados, sem nenhum recorte), a falha do coletor, que não deixa
`.jsonl`, e o ano inválido. Usam o Bash do Git for Windows no Windows e são
pulados se não houver Bash.
