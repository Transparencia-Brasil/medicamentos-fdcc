# Ciclo da contratação: um caso real, etapa por etapa

Data: 2026-11-17. Status: aguardando aprovação.

## Intenção

O time quer entender o fluxo completo de uma contratação, do planejamento aos contratos e
empenhos, para depois identificar pontos de atenção (red flags) e indicadores. Basta um único
exemplo real, contado como uma linha do tempo e explicado etapa por etapa (decisão do usuário).

**Fora do escopo:** navegar por várias contratações, filtros, resumos de todos os casos, código
novo no repositório. **Anti-objetivo:** apresentar um ponto de atenção como prova de irregularidade.

## Abordagens consideradas

1. **Página HTML publicada como artefato (escolhida pelo usuário).** Linha do tempo e um cartão
   por etapa, com o dado real e o caminho de onde ele veio.
2. Slides: estáticos, sem o dado por trás.
3. Notebook: reprodutível, pouco didático.

Dentro da opção 1, a primeira versão previa um seletor com as 431 contratações; o usuário
preferiu um único caso.

## O caso

Pregão eletrônico para registro de preços nº 90113/2025 do Ministério da Saúde (UASG 250005,
DLOG), `ocid` `ocds-914jxj-25000505901132025`: 16 medicamentos de uso contínuo (alopurinol,
atenolol, sinvastatina, varfarina e outros). Escolhido por ter todas as etapas com dado e mais de
um contrato: 3 adjudicações, 3 atas, 2 contratos e 1 empenho. Alternativa considerada: o pregão
de captopril (`…01162025`), com 4 contratos, mas nenhum empenho.

| Data | Etapa | Dado |
| --- | --- | --- |
| 17/09/2025 | Edital publicado | `tender`: pregão, `srp: true`, modo Aberto-Fechado, Lei 14.133 art. 28, I |
| 17/09 a 30/09/2025 | Propostas | `tenderPeriod`: 13 dias; `bids` não existe na fonte |
| 11/11/2025 | Adjudicação | 3 de 16 itens, 3 fornecedores, R$ 18.080 |
| 02/12 e 09/12/2025 | Atas de registro de preço | 3 atas, vigência até 12/2026 (tabela de atas do PNCP) |
| 27/02/2026 | Contrato 00055/2026 | sinvastatina 10 mg, R$ 4.000 de uma ata de R$ 10.880 |
| 23/03/2026 | Empenho 2026NE000313 | varfarina 5 mg, R$ 612 de uma ata de R$ 1.200 |
| 08/04/2026 | Contrato 00101/2026 | atenolol 100 mg, R$ 2.988 de uma ata de R$ 6.000 |

## A página

- **Topo:** o caso em uma frase e a linha do tempo acima, com as datas em escala.
- **Uma seção por etapa,** na ordem do ciclo: Planejamento, Edital, Propostas e disputa,
  Adjudicação e homologação, Ata de registro de preço, Contratos e empenhos, Execução e
  pagamento. Cada seção tem quatro partes:
  1. **O que acontece nesta etapa,** em linguagem simples, com o artigo da Lei 14.133 quando ajudar;
  2. **O que o dado mostra neste caso,** com os valores reais e o caminho do campo
     (ex.: `tender.tenderPeriod.durationInDays`, `awards[].items[].unit.value`, coluna `data_assinatura` da tabela de atas);
  3. **Pontos de atenção:** o que chama atenção neste caso e o que valeria medir em outros;
  4. **O que o dado não mostra.**
- Etapas sem dado (Planejamento, Propostas, Execução e pagamento) aparecem com o motivo e com a
  fonte que teria o dado (PCA no PNCP; o OCDS desta fonte não traz `bids`; Portal da
  Transparência para pagamentos federais).
- **Fecho: "Como olhar outros casos",** uma tabela de indicadores candidatos por etapa,
  marcando quais dá para calcular com os dados que já temos e quais precisam de outra fonte.
- Links para a compra e as atas no PNCP, que abrem em nova aba.

Pontos de atenção que o caso já mostra, como perguntas: 13 dos 16 itens sem vencedor; 13 itens
com valor estimado zerado na fonte (pode ser orçamento sigiloso, art. 24, ou falta de dado);
preço adjudicado de 0 a 20% abaixo do estimado nos 3 itens; uso de 37% a 51% de cada ata até
agora; empenho no lugar do contrato para a varfarina (art. 95).

**Dados:** os do caso vão escritos na própria página, tirados de
`tasks/contratos-medicamentos-df/outputs/2025/20261116_171045_…json` e de
`tasks/analise-arp/docs/inputs/atas_2025.csv`, com essa origem citada no rodapé.

**Onde fica:** `tasks/ciclo-contratacao/docs/ciclo-contratacao.html` no repositório (para
versionar), publicado como artefato privado. Sem bibliotecas externas; claro e escuro; legível no
celular.

## Revisão 2 (2026-11-17): narrativa que termina no mapa de fluxo

O usuário não gostou do primeiro desenho (linha do tempo em faixas e sete cartões iguais). Dois
designers propuseram conceitos diferentes, e o usuário escolheu combiná-los:

1. **"Sobraram três" (narrativa).** O texto rola em cenas e um gráfico fixo muda de estado: os
   16 remédios em linhas; no edital, 13 com estimativa R$ 0,00; no resultado, 13 linhas se apagam
   e ficam os 3 vencedores com preço estimado → adjudicado; nas atas, 3 barras cheias; nas compras,
   as barras mostram o uso (37%, 51%, 50%). Uma barra fixa no topo mostra itens (16 → 3), valor
   adjudicado e valor comprado. Etapas sem dado são "cenas que faltam", hachuradas. Cada ponto de
   atenção é uma pergunta numerada, no momento em que o dado aparece.
2. **"Onde o pregão vaza" (mapa de fluxo).** Penúltima cena: um diagrama da esquerda para a
   direita (Edital → Propostas → Resultado → Atas → Compra), uma faixa por medicamento, espessura
   proporcional a R$ ou a itens (chave). Saem por baixo, em cinza hachurado: 13 itens sem vencedor
   (em R$, um contorno vazio "R$ ?"), R$ 1.300 de desconto e R$ 10.480 de saldo das atas, cortado
   em 10/07/2026. Clicar num nó abre um painel com a etapa, o artigo da lei, os valores, o campo de
   origem e a pergunta.
3. **Fecho:** "Caderno de perguntas" (a tabela "Como olhar outros casos") e as fontes.

Decisões de implementação (minhas): a mesma cor para cada medicamento na narrativa e no mapa; o
mapa em SVG feito à mão, rolando para o lado no celular em vez de girar; sem "seguir o
comprimido", porque contratos e empenhos não trazem quantidade.

**Ajuste de tom (2026-11-17, pedido do usuário):** linguagem profissional. Os títulos de efeito
("Sobraram três", "Onde o pregão vaza", "cena que falta") viraram títulos descritivos no formato
etapa + fato ("Resultado: 3 de 16 itens adjudicados", "Fluxo de valores e itens por etapa",
"Etapa sem dados"); "remédio" virou "item" ou "medicamento". O desenho não mudou.

## Fica com quem implementa

Visual, textos de explicação e a ordem dos pontos de atenção dentro de cada etapa.
