"""Mapeia as contratações de medicamentos do DF para OCDS, com os contratos.

Uso, da raiz do repositório:
    python tasks/mapeamento-ocds/src/mapeia_ocds.py --ano 2025

Etapas, numa execução só:

1. lê o .jsonl completo mais recente da coleta de contratações do ano (uma
   release OCDS por linha) e fica com as releases cujo comprador está no DF e é
   da esfera Distrital (o governo do DF);
2. dessas, fica com as que têm algum item de medicamento, pela lista de
   data/catmat/catmat.csv, e monta a tabela de itens;
3. liga a elas os contratos do Contratos.gov.br, dos CSVs de todos os anos
   baixados pela coleta de contratos;
4. grava a tabela (CSV) e o pacote OCDS (JSON) em outputs/{ano}/ e o log, com o
   funil de cada etapa, em outputs/LOGS/.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# O utils.py ao lado deste script, mesmo que o Python seja chamado de outra pasta
# ou exista outro pacote chamado utils instalado.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import utils  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
CONTRATACOES = RAIZ / "tasks" / "coleta-contratacoes" / "outputs"
CATALOGO = RAIZ / "data" / "catmat" / "catmat.csv"
CONTRATOS = RAIZ / "tasks" / "coleta-contratos" / "outputs" / "anual"
SAIDAS = RAIZ / "tasks" / "mapeamento-ocds" / "outputs"


@dataclass
class Funil:
    """Quantos processos e itens sobram em cada etapa."""

    processos: int = 0
    itens: int = 0
    processos_df: int = 0
    itens_df: int = 0
    sem_uf: int = 0
    processos_distrital: int = 0
    itens_distrital: int = 0
    processos_med: int = 0
    itens_med: int = 0
    linhas: int = 0


def seleciona(entrada: Path, catalogo: dict[str, str]) -> tuple[list[dict], list[dict], Funil]:
    """Lê o .jsonl da coleta e separa as releases do governo do DF com medicamento.

    Returns:
        As releases com medicamento, na ordem do arquivo; as linhas da tabela de
        itens; e o funil.

    Raises:
        ValueError: Linha que não é JSON válido ou sem a estrutura de uma
            release, com o número da linha.
    """
    releases, tabela, funil = [], [], Funil()
    with open(entrada, "rb") as arquivo:
        for numero, linha in enumerate(arquivo, start=1):
            if not linha.strip():
                continue
            try:
                release = json.loads(linha)
            except ValueError as erro:
                raise ValueError(f"linha {numero} não é JSON válido: {erro}") from erro
            try:
                funil.processos += 1
                itens = len((release.get("tender") or {}).get("items") or [])
                funil.itens += itens
                uf = utils.uf_do_comprador(release)
                if uf is None:
                    funil.sem_uf += 1
                if uf != utils.UF:
                    continue
                funil.processos_df += 1
                funil.itens_df += itens
                if utils.esfera_do_comprador(release) != utils.ESFERA:
                    continue
                funil.processos_distrital += 1
                funil.itens_distrital += itens
                linhas, itens_med = utils.linhas_da_release(release, catalogo)
            except (AttributeError, TypeError) as erro:
                raise ValueError(f"linha {numero} não tem a estrutura de uma release OCDS: {erro}") from erro
            if linhas:
                funil.processos_med += 1
                funil.itens_med += itens_med
                funil.linhas += len(linhas)
                releases.append(release)
                tabela.extend(linhas)
    return releases, tabela, funil


def _grava(caminho: Path, escreve) -> None:
    """Grava por um .part, que só ganha o nome final no fim."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    parcial = caminho.with_name(caminho.name + ".part")
    try:
        with parcial.open("w", encoding="utf-8", newline="") as arquivo:
            escreve(arquivo)
        parcial.replace(caminho)
    finally:
        parcial.unlink(missing_ok=True)


def grava_tabela(caminho: Path, linhas: list[dict]) -> None:
    def escreve(arquivo):
        escritor = csv.DictWriter(arquivo, fieldnames=utils.COLUNAS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(linhas)
    _grava(caminho, escreve)


def grava_json(caminho: Path, objeto: dict) -> None:
    _grava(caminho, lambda arquivo: json.dump(objeto, arquivo, ensure_ascii=False, indent=2))


def _pct(parte: int, todo: int) -> str:
    return f"{100 * parte / todo:.1f}%".replace(".", ",") if todo else "-"


def _ano(texto: str) -> str:
    if not re.fullmatch(r"[0-9]{4}", texto):
        raise argparse.ArgumentTypeError(f"ano inválido: {texto!r}; use quatro dígitos, como 2025")
    return texto


def main(argv: list[str] | None = None) -> int:
    """Roda as etapas para o ano pedido e devolve o código de saída.

    0 gravado; 1 dado inválido ou erro de leitura ou escrita; 2 entrada não
    encontrada. Argumento inválido encerra pelo argparse, também com código 2.
    """
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ano", required=True, type=_ano, help="Ano das contratações, como 2025.")
    ano = parser.parse_args(argv).ano

    momento = datetime.now()
    agora = f"{momento:%Y%m%d_%H%M%S}"
    mensagens = []

    def registra(mensagem: str) -> None:
        print(mensagem, flush=True)
        mensagens.append(mensagem)

    codigo = 1
    try:
        entrada = utils.mais_recente(CONTRATACOES / ano, f"*_contratacoes_{ano}.jsonl")
        csvs = utils.csvs_de_contratos(CONTRATOS)
        faltando = [mensagem for falta, mensagem in (
            (entrada is None, f"nenhum *_contratacoes_{ano}.jsonl em {CONTRATACOES / ano}; rode a coleta de contratações"),
            (not CATALOGO.is_file(), f"{CATALOGO} não encontrado; ele fica fora do Git, veja o README"),
            (not csvs, f"nenhum CSV de contratos em {CONTRATOS}/{{ano}}/; rode a coleta de contratos"),
        ) if falta]
        if faltando:
            for mensagem in faltando:
                registra(f"Erro: {mensagem}.")
            codigo = 2
            return codigo
        csvs_itens = utils.csvs_de_contratos(CONTRATOS, "itens")
        registra(f"Contratações: {entrada}")
        registra(f"Catálogo: {CATALOGO}")
        for caminho in csvs:
            registra(f"Contratos: {caminho}")
        for caminho in csvs_itens:
            registra(f"Itens dos contratos: {caminho}")
        if not csvs_itens:
            registra(f"Aviso: nenhum CSV de itens em {CONTRATOS}/{{ano}}/; os contratos ficam sem itens. "
                     "Baixe-os com a coleta de contratos, --arquivo itens.")

        releases, tabela, funil = seleciona(entrada, utils.carrega_catalogo(CATALOGO))
        registra("")
        registra(f"Brasil: {funil.processos} processos, {funil.itens} itens")
        registra(f"DF: {funil.processos_df} processos ({_pct(funil.processos_df, funil.processos)}), "
                 f"{funil.itens_df} itens ({_pct(funil.itens_df, funil.itens)}); "
                 f"sem UF do comprador: {funil.sem_uf}")
        registra(f"Esfera {utils.ESFERA}: {funil.processos_distrital} processos "
                 f"({_pct(funil.processos_distrital, funil.processos_df)} dos do DF), "
                 f"{funil.itens_distrital} itens ({_pct(funil.itens_distrital, funil.itens_df)})")
        registra(f"Medicamentos: {funil.processos_med} processos "
                 f"({_pct(funil.processos_med, funil.processos_distrital)} dos da esfera {utils.ESFERA}), "
                 f"{funil.itens_med} itens ({_pct(funil.itens_med, funil.itens_distrital)}), "
                 f"{funil.linhas} linhas na tabela de itens")

        contratos = utils.carrega_contratos(csvs, {(r.get("tender") or {}).get("id") for r in releases})
        itens, repetidos = utils.carrega_itens(csvs_itens, {l["id"] for ls in contratos.values() for l in ls})
        # A regra do item de medicamento só vale com o CSV de itens; sem ele, não há como aplicá-la.
        medicamentos = {linha["item_id"] for linha in tabela} if csvs_itens else None
        resultado, contagem, descartados = utils.junta(releases, contratos, itens, medicamentos)
        registra(f"Com contrato: {contagem['contratacoes_com_contrato']} processos, {contagem['contratos']} contratos")
        registra(f"Contratos descartados: fornecedor fora dos vencedores {contagem['descartados_fornecedor']}, "
                 f"sem item de medicamento {contagem['descartados_item']}"
                 + ("" if medicamentos is not None else " (regra não aplicada: sem o CSV de itens)"))
        for d in descartados:
            registra(f"  {d['tender_id']}: {d['titulo']} (id {d['contrato']}), {d['fornecedor']}: {d['motivo']}")
        registra(f"Itens dos contratos: {contagem['itens']}, em {contagem['contratos_com_itens']} contratos; "
                 f"cadastros repetidos do mesmo item deixados de fora: {repetidos}")
        registra(f"Registros de preços com contrato: {contagem['contratacoes_srp']}; "
                 f"compras deles gravadas como processos próprios: {contagem['compras_srp']}")
        registra(f"Adjudicação do fornecedor achada por CNPJ {contagem['cnpj']}, raiz do CNPJ {contagem['raiz']}, "
                 f"nome {contagem['nome']}, item do contrato (desempate) {contagem['item']}; "
                 f"não achada (o fornecedor venceu mais de uma): {contagem['varias']}")
        registra(f"Adjudicações criadas (contratos sem registro de preços): {contagem['adjudicacoes_criadas']}")
        registra(f"Compradores sem CNPJ (BR-UASG-): {contagem['compradores_sem_cnpj']}")
        registra(f"Datas inválidas ignoradas: {contagem['datas_invalidas']}")
        registra(f"Releases no pacote: {len(resultado)}")

        tabela_saida = SAIDAS / ano / f"{agora}_itens_medicamentos_df_{ano}.csv"
        pacote_saida = SAIDAS / ano / f"{agora}_contratacoes_contratos_medicamentos_df_{ano}.json"
        grava_tabela(tabela_saida, tabela)
        grava_json(pacote_saida, utils.pacote(resultado, momento))
        registra("")
        registra(f"Tabela de itens: {tabela_saida}")
        registra(f"Pacote OCDS: {pacote_saida}")
        codigo = 0
        return codigo
    except (OSError, ValueError, csv.Error) as erro:
        registra(f"Erro: {erro}")
        return 1
    finally:
        registra(f"Código de saída: {codigo}")
        try:
            log = SAIDAS / "LOGS" / f"mapeia-ocds-{ano}-{agora}.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text("\n".join(mensagens) + "\n", encoding="utf-8")
        except OSError as erro:
            print(f"Aviso: log não gravado: {erro}", file=sys.stderr)


if __name__ == "__main__":
    # No Windows, a saída padrão seria cp1252, e os acentos sairiam quebrados.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
