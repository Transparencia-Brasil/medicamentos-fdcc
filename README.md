
# Repositório modelo da Transparência Brasil para análise de dados

![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)

## Objetivo

Chegar às contratações de medicamentos do governo do Distrito Federal (comprador
no DF e da esfera Distrital), a partir das contratações do Compras.gov.br em OCDS, e juntá-las aos contratos do
Contratos.gov.br. O diagrama [`fluxo-medicamentos-df.excalidraw`](fluxo-medicamentos-df.excalidraw)
mostra o caminho, do dado bruto ao arquivo final.

## Replicação

As tasks `coleta-*` só baixam dados, cada uma de uma fonte. Toda a manipulação
fica na task [mapeamento-ocds](tasks/mapeamento-ocds/README.md).

Antes, copie a lista de medicamentos do CATMAT, extraída do banco de
medicamentos, para `data/catmat/catmat.csv` (ela fica fora do Git) e baixe os
contratos e os itens dos contratos com a task
[coleta-contratos](tasks/coleta-contratos/README.md), que roda à parte
(`--arquivo contratos` e `--arquivo itens`). Depois, um comando roda o resto na
ordem certa:

```bash
bash run-medicamentos-df.sh --anos 2025 2026
```

Para cada ano:

1. [coleta-contratacoes](tasks/coleta-contratacoes/README.md): baixa as
   contratações do país, em OCDS;
2. [mapeamento-ocds](tasks/mapeamento-ocds/README.md): separa as do governo do
   DF (esfera Distrital) e, delas,
   as que têm medicamento, liga os contratos e grava uma tabela de itens (CSV) e
   o pacote OCDS (JSON), só se a coleta do ano terminou com código 0.

O script termina com um resumo por ano e sai com o maior código entre os
passos. Cada task também pode rodar sozinha e grava seu próprio log.

As tasks [coleta-empenhos](tasks/coleta-empenhos/README.md), que baixa os
empenhos do GDF do Portal da Transparência do DF, e
[coleta-arp](tasks/coleta-arp/README.md), que baixa as atas de registro de preços
e os itens das atas do Compras.gov.br, também rodam à parte; os dados delas ainda
não são ligados aos demais.

Os testes do `run-medicamentos-df.sh` ficam em `tests/`:

```bash
python -m unittest discover -s tests -v
```

## Responsável

Deixar o link para o perfil no git do responsável principal pelo projeto.

---

## repo-template-tb

A estrutura de pastas proposta nesse repositório segue o conceito de modularização.

* Modularizar o código significa dividir um programa em partes menores e independentes, chamadas módulos. Cada módulo é responsável por uma função específica ou conjunto de funcionalidades relacionadas. Essa abordagem de design de software facilita a manutenção, o desenvolvimento e a compreensão do código, pois torna o programa mais organizado e coeso.

* No nosso caso, os módulos são as tasks. "Tasks should be small enough to understand easily, without having to trace too many different scripts. Transparency is facilitated by standard task naming and task organization so that any analyst can assist any project, with minimal time learning where each piece should be."

### Organização do repositório

* Setup: Contém arquivos que definem configurações no projeto. Além do setup para o R pode conter um arquivo yaml também que defina macros do projeto, entre outros exemplos que se mostrem necessários.

* Tasks

  * Pastas para execução de tarefas específicas.

  * Cada pasta `task` possui necessariamente a pasta `src` e a pasta `outputs`. Ela utiliza o código em `src` para executar a tarefa e salvar o objeto modificado em `outputs`.

  * A pasta `inputs` não é obrigatória, pois a tarefa pode puxar dados de uma outra tarefa executada anteriormente ou puxar dados da pasta `data`.

  * A pasta `tmp` não é obrigatória, mas pode ser útil dependendo da tarefa executada.

  * Cada pasta `task` pode conter subpastas que executam tasks menores, conforme a necessidade do projeto. Por exemplo, uma pasta que executa a task `data wrangling` pode ser composta por subpastas como `clean`, `filter`, `join`. Nesse caso, a pasta de cada subtarefa também conterá as pastas `src` e `outputs`.

* Data

  * Dados que vieram de fora do projeto, não foram processados por scripts nossos. Esses dados podem ser usados em diferentes tasks do projeto.

  * Crie subdiretórios dentro de `/data` a fim de facilitar a organização. Por exemplo, se o projeto usa um arquivo de mapa dos estados brasileiros, use uma pasta `source` para armazenar tais arquivos.

  * Cada pasta `source` contém necessariamente um arquivo `info.md` indicando a fonte do arquivo. Isso é essencial já que os arquivos em `data` não são criados pelo projeto.

* Docs: coloque o html de versões para publicação em `docs/` e eles estarão disponíveis na página do projeto que terá endereço em <https://transparencia-brasil.github.io/nome-do-projeto/>. A pasta contém templates para arquivos `rmd` e `qmd` para facilitar.

```text#
.
├── setup              -> Contém arquivos que definem configurações, dependências, e macros no projeto.
├── data/              -> Armeza dados de uma fonte externa que não foi processada por script do projeto
│   ├── source1
│   └── source2
├── tasks/
│   ├── task1/         -> Executa uma tarefa específica
│   │   ├── inputs     -> Não é obrigatório
│   │   ├── outputs    -> Objeto resultado da execução da tarefa
│   │   ├── src        -> Códigos que executam a tarefa
│   │   └── tmp        -> Não é obrigatório
│   ├── task2/
│   │   ├── inputs
│   │   ├── outputs
│   │   ├── src
│   │   └── tmp
├── docs               -> Contém html de relatórios para que fiquem disponíveis no github.io
├── project.rproj      -> Indica a raiz do projeto e informações prévias
├── .gitignore         -> Arquivos ou extensões a serem ignoradas no envio ao GitHub
├── LICENSE            -> Licença utilizada para o repositório
└── README             -> Info sobre o projeto e guia para sua replicação
```

### Dicas para desenvolver

* Não é aconselhável numerar arquivos e pastas, pois conforme o projeto acontece pode ser necessário criar um script ou pasta no meio de outros e será preciso renumerar todos os subsequentes. Isso pode ser trabalhoso em projetos grandes além de gerar quebras em comandos de source dentro de scripts.

* Lembre sempre de refatorar o seu código antes de todo commit, pois cada código precisará ser revisado por outras pessoas do time. Refatorar inclui fazer melhorias específicas no código existente, tornando-o mais legível, mais eficiente e mais fácil de manter, sem alterar sua funcionalidade.

#### Referências

<https://github.com/vm-wylbur/pdp-poc>

<https://web.stanford.edu/~gentzkow/research/CodeAndData.pdf>

<https://hrdag.org/2016/06/14/the-task-is-a-quantum-of-workflow/>

<https://www.amazon.com.br/Software-Engineering-Data-Scientists-Notebooks/dp/1098136209>

[![Transparência Brasil](https://www.transparencia.org.br/img/logos/logo-tb.svg)](https://www.transparencia.org.br/)

[![Creative Commons BY 4.0](https://licensebuttons.net/l/by/4.0/88x31.png)](https://creativecommons.org/licenses/by/4.0/)
