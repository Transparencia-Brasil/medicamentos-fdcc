# Coleta de atas de registro de preços (Compras.gov.br)

Baixa os dois arquivos anuais de atas de registro de preços (ARP) do repositório
de dados abertos da SEGES, `atas_{ano}.csv.zip` e `atas_itens_{ano}.csv.zip`, e
os salva em `outputs/`, exatamente como vieram da fonte. Descompactar, recortar
os medicamentos do DF e ligar as atas às contratações, aos contratos e aos
empenhos fica para tasks seguintes.

A coleta em si é feita pelo repositório
[coletor-arp](https://github.com/Transparencia-Brasil/coletor-arp). Esta task só
o chama, define onde os arquivos serão salvos e guarda o log.

## Pré-requisitos

1. Um clone local do `coletor-arp`, com o `.venv` dele criado e as dependências
   instaladas (ver o README daquele repositório).
2. A variável `COLETOR_ARP_DIR` no `.env` da raiz deste repositório, apontando
   para esse clone. Um caminho relativo é resolvido a partir da raiz deste
   repositório; uma variável definida no ambiente tem precedência.

```bash
COLETOR_ARP_DIR=../coletor-arp
```

## Como rodar

De qualquer pasta, informe o ano:

```bash
bash tasks/coleta-arp/src/run-coleta-arp.sh --ano 2025
```

A fonte só publica arquivos anuais (de 2023 a 2026); não há coleta mensal nem
diária. O ano é validado pelo coletor: fora do formato de quatro dígitos,
encerra com código 2 antes de acessar a fonte. Este script aceita só `--ano`
(também na forma `--ano=2025`) e `--help`. Ele sempre baixa os dois arquivos, e
a pasta de destino é definida pela task, por isso `--arquivo` e `--pasta-saida`
não são aceitos.

## Saídas

Ficam em `outputs/`, que o Git ignora (exceto o `.gitkeep`):

```text
outputs/
├── {ano}/{AAAAMMDD}_{HHMMSS}_atas_{ano}.csv.zip
├── {ano}/{AAAAMMDD}_{HHMMSS}_atas_itens_{ano}.csv.zip
└── LOGS/run-coleta-arp-{ano}-{AAAAMMDD}_{HHMMSS}.log
```

A data e a hora no nome dos ZIPs são as do início do download. Cada execução
gera arquivos novos, e nada é sobrescrito: as cópias se acumulam até serem
removidas manualmente.

O log registra o ano, a pasta de destino, o commit do `coletor-arp` usado (com
aviso se houver alterações locais nele) e toda a saída do coletor, inclusive o
`Last-Modified` de cada arquivo na fonte, que indica a versão dos dados.

## O que vem nos arquivos

Cada ZIP traz um único CSV, em UTF-8 com BOM, separado por `;` e com os nomes
das colunas na primeira linha. Em 2025 (coleta de 23/11/2026, versão da fonte de
10/10/2026), o `atas_2025.csv` tem 110 MB e o `atas_itens_2025.csv`, 630 MB.

Colunas que servirão para ligar as atas ao que já temos:

- `id_compra`, nos dois arquivos: igual ao `tender.id` de 17 dígitos das
  contratações em OCDS;
- `numero_ata_registro_preco`, nos dois arquivos: liga cada item à sua ata;
- `codigo_item`, nos itens: o código CATMAT, comparável ao `catmat.csv`;
- `ni_fornecedor`, nos itens: o CNPJ (ou CPF) do fornecedor da ata.

O arquivo de um ano reúne as atas cujo número termina nesse ano (como
`00204/2025`), não as assinadas nele. O ano corrente é republicado toda semana, e
anos anteriores podem ser corrigidos pela fonte.

## Códigos de saída

| Código | Situação |
| --- | --- |
| 0 | Os dois arquivos foram salvos. |
| 1 | Falha de rede, HTTP diferente de 200 e 404, download incompleto, conteúdo que não é ZIP ou erro de escrita. Se a falha for no segundo arquivo, o primeiro fica salvo. |
| 2 | Argumento inválido ou não aceito, coletor não encontrado, ano não publicado (404) ou destino já existente. |

## Testes

```bash
python -m unittest discover -s tasks/coleta-arp/tests -v
```

Usam um coletor falso e não acessam a rede.
