"""Funções do mapeamento OCDS das contratações de medicamentos do DF.

Usadas por mapeia_ocds.py, em quatro etapas:

- filtro do DF: uf_do_comprador;
- filtro de medicamentos: carrega_catalogo e linhas_da_release, que monta a
  tabela de itens;
- contratos: carrega_contratos e junta, que liga os contratos do
  Contratos.gov.br às releases;
- pacote: pacote, que embrulha as releases no pacote de releases do OCDS.
"""

from __future__ import annotations

import csv
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

# : FILTRO DO DF ---------------------------------------------------------------

UF = "DF"
# Fica só o governo do DF: os órgãos federais e as entidades "Não se Aplica"
# (empresas públicas, Sistema S, consórcios) sediados no DF saem.
ESFERA = "Distrital"

def uf_do_comprador(release):
    """UF do comprador da release, ou None se ela não informar.

    Uma UF vazia ou que não seja texto conta como não informada. Levanta
    AttributeError se a release, o comprador ou uma parte não forem objetos.
    """
    id_comprador = (release.get("buyer") or {}).get("id")
    if id_comprador is None:
        return None
    for parte in release.get("parties") or []:
        if parte.get("id") == id_comprador:
            uf = (parte.get("address") or {}).get("region")
            return uf if isinstance(uf, str) and uf else None
    return None


def esfera_do_comprador(release):
    """Esfera do comprador (classificação BRA-ESFERA), ou None se ele não informar."""
    return classificacao(comprador(release), "BRA-ESFERA")


# : FILTRO DE MEDICAMENTOS -----------------------------------------------------

# Colunas da tabela de itens: uma linha por item de medicamento × adjudicação.
COLUNAS = [
    "ocid", "tender_id", "objeto",
    "comprador_cnpj", "comprador_nome", "comprador_esfera", "comprador_poder",
    "unidade_codigo", "unidade_nome",
    "item_id", "catmat_codigo", "nome_pdm", "descricao_item",
    "unidade_fornecimento", "quantidade", "valor_unitario_estimado", "ncm", "situacao_item",
    "award_id", "award_data", "fornecedor_documento", "fornecedor_nome",
    "quantidade_adjudicada", "valor_unitario_adjudicado", "situacao_adjudicacao",
]

def normaliza_codigo(valor):
    """Código CATMAT como texto sem zeros à esquerda, ou None se não houver."""
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, str) and valor.strip().isascii() and valor.strip().isdigit():
        return str(int(valor))
    return None


def carrega_catalogo(caminho):
    """Dicionário código -> nome do PDM. Levanta ValueError se o CSV não servir."""
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if not {"codigo_item", "nome_pdm"} <= set(leitor.fieldnames or []):
            raise ValueError("o catálogo não tem as colunas codigo_item e nome_pdm")
        catalogo = {}
        for linha in leitor:
            codigo = normaliza_codigo(linha["codigo_item"])
            if codigo:
                catalogo[codigo] = linha["nome_pdm"]
    if not catalogo:
        raise ValueError("o catálogo está vazio")
    return catalogo


def valor(objeto, *chaves):
    """Segue as chaves em dicionários aninhados; None se alguma faltar."""
    for chave in chaves:
        objeto = (objeto or {}).get(chave)
    return objeto


def comprador(release):
    """A parte com o mesmo id de buyer.id, ou {} se não houver."""
    id_comprador = valor(release, "buyer", "id")
    for parte in release.get("parties") or []:
        if id_comprador is not None and parte.get("id") == id_comprador:
            return parte
    return {}


def classificacao(parte, esquema):
    for item in valor(parte, "details", "classifications") or []:
        if item.get("scheme") == esquema:
            return item.get("description")
    return None


def documento(id_parte):
    """Tira o prefixo do esquema: BR-CNPJ-123 e BR-CPF-123 viram 123."""
    return re.sub(r"^BR-[A-Z]+-", "", id_parte or "")


def colunas_da_adjudicacao(award, item_award):
    if award is None:
        return {}
    fornecedores = award.get("suppliers") or []
    return {
        "award_id": award.get("id"),
        "award_data": award.get("date"),
        "fornecedor_documento": " | ".join(documento(f.get("id")) for f in fornecedores),
        "fornecedor_nome": " | ".join(f.get("name") or "" for f in fornecedores),
        "quantidade_adjudicada": item_award.get("quantity"),
        "valor_unitario_adjudicado": valor(item_award, "unit", "value", "amount"),
        "situacao_adjudicacao": item_award.get("statusDetails"),
    }


def linhas_da_release(release, catalogo):
    """Linhas da tabela de itens de uma release e o número de itens de medicamento.

    Um item é medicamento quando o catalogItemCode do lote dele (o lote com o id
    igual ao relatedLot do item) está no catálogo. Cada item sai numa linha por
    adjudicação, ou numa linha só, com as colunas da adjudicação vazias.
    """
    tender = release.get("tender") or {}
    lotes = {lote.get("id"): lote for lote in tender.get("lots") or []}
    parte = comprador(release)
    unidade = (parte.get("additionalIdentifiers") or [{}])[0]
    processo = {
        "ocid": release.get("ocid"),
        "tender_id": tender.get("id"),
        "objeto": tender.get("description"),
        "comprador_cnpj": valor(parte, "identifier", "id"),
        "comprador_nome": parte.get("name"),
        "comprador_esfera": classificacao(parte, "BRA-ESFERA"),
        "comprador_poder": classificacao(parte, "BRA-PODER"),
        "unidade_codigo": unidade.get("id"),
        "unidade_nome": unidade.get("legalName"),
    }

    adjudicacoes = defaultdict(list)
    for award in release.get("awards") or []:
        for item_award in award.get("items") or []:
            adjudicacoes[item_award.get("id")].append((award, item_award))

    linhas, itens = [], 0
    for item in tender.get("items") or []:
        lote = lotes.get(item.get("relatedLot")) or {}
        codigo = normaliza_codigo(lote.get("catalogItemCode"))
        if codigo not in catalogo:
            continue
        itens += 1
        linha_item = processo | {
            "item_id": item.get("id"),
            "catmat_codigo": codigo,
            "nome_pdm": catalogo[codigo],
            "descricao_item": item.get("description"),
            "unidade_fornecimento": valor(item, "unit", "name"),
            "quantidade": item.get("quantity"),
            "valor_unitario_estimado": valor(item, "unit", "value", "amount"),
            "ncm": lote.get("ncmNbsCode"),
            "situacao_item": lote.get("statusDetails"),
        }
        for award, item_award in adjudicacoes.get(item.get("id")) or [(None, None)]:
            linhas.append(linha_item | colunas_da_adjudicacao(award, item_award))
    return linhas, itens


# : CONTRATOS ------------------------------------------------------------------

FUSO = "-03:00"  # datas do calendário de Brasília; a fonte não informa fuso
STATUS = {"Ativo": "active", "Inativo": "terminated"}
PADRAO_LICITACAO = re.compile(r"(\d{1,5})/(\d{4})")
COLUNAS_DATA = ("vigencia_inicio", "vigencia_fim", "data_assinatura")

# Metadados do pacote de releases (release package) do OCDS. Quem publica este
# arquivo derivado é a Transparência Brasil; a licença é a mesma da fonte.
URI_TASK = "https://github.com/Transparencia-Brasil/medicamentos-fdcc/tree/main/tasks/mapeamento-ocds"
POLITICA = "https://github.com/Transparencia-Brasil/medicamentos-fdcc/blob/main/tasks/mapeamento-ocds/README.md"
PUBLICADOR = {"name": "Transparência Brasil", "uri": "https://www.transparencia.org.br"}
LICENCA = "https://creativecommons.org/licenses/by/4.0/"
# As extensões declaradas pelo pacote da API OCDS do Compras.gov.br, de onde vêm as
# releases; sem elas, os campos que as releases usam (como tender.lots) viram
# campos adicionais no validador. A publicação 157 não traz o cabeçalho do pacote.
EXTENSOES = (
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_partyDetails_scale_extension/master/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_lots_extension/v1.1.5/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_subcontracting_extension/master/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_location_extension/master/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_organizationClassification_extension/master/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_sustainability_extension/master/extension.json",
    "https://raw.githubusercontent.com/open-contracting-extensions/ocds_otherRequirements_extension/master/extension.json",
    "https://gitlab.com/dncp-opendata/ocds_statusdetails_extension/-/raw/master/extension.json",
)

def chave_contrato(linha: dict[str, str]) -> str | None:
    """Monta o tender.id da compra do contrato, ou None se faltar uma parte.

    UASG (6 dígitos) + modalidade (2) + número (5) + ano (4), estes dois tirados
    de licitacao_numero no formato NNNNN/AAAA.
    """
    unidade = (linha.get("unidade_compra") or "").strip()
    modalidade = (linha.get("codigo_modalidade") or "").strip()
    numero = PADRAO_LICITACAO.fullmatch((linha.get("licitacao_numero") or "").strip())
    if not (unidade.isdigit() and modalidade.isdigit() and numero):
        return None
    return unidade.zfill(6) + modalidade.zfill(2) + numero[1].zfill(5) + numero[2]


def data_ocds(texto: str | None) -> str | None:
    """Converte 2025-02-12 (ou 2025-02-12 00:00:00.0000000) em 2025-02-12T00:00:00-03:00.

    Devolve None para texto vazio ou data inválida, como 20223-07-10.
    """
    try:
        dia = date.fromisoformat((texto or "")[:10])
    except ValueError:
        return None
    return f"{dia.isoformat()}T00:00:00{FUSO}"


def eh_srp(release: dict) -> bool:
    """Diz se a contratação é um registro de preços; a fonte só marca isso no texto de procurementMethodDetails."""
    return "srp: true" in ((release.get("tender") or {}).get("procurementMethodDetails") or "")


def _cnpj(linha: dict[str, str]) -> str | None:
    """O CNPJ do fornecedor do contrato, só dígitos, ou None se não for um CNPJ (estrangeiro, vazio)."""
    digitos = re.sub(r"\D", "", linha.get("fonecedor_cnpj_cpf_idgener") or "")
    return digitos if len(digitos) == 14 else None


def _nome(texto: str | None) -> str:
    """Nome em maiúsculas, sem acentos, espaços nem pontuação, para comparar fornecedores."""
    sem_acento = unicodedata.normalize("NFKD", (texto or "").upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]", "", sem_acento)


def acha_adjudicacao(release: dict, linha: dict[str, str],
                     itens: set[str] = frozenset()) -> tuple[str | None, dict | None, str]:
    """Acha a adjudicação da contratação de onde saiu o contrato, pelo fornecedor.

    As regras são tentadas nesta ordem, e cada uma só vale se apontar para uma
    única adjudicação:

    - "cnpj": o fornecedor da adjudicação é BR-CNPJ- + o CNPJ do contrato;
    - "raiz": nenhuma tem o CNPJ, mas uma tem a mesma raiz (8 dígitos), outra filial;
    - "nome": o contrato não tem CNPJ (fornecedor estrangeiro) e o nome dele é o
      início do nome do vencedor ("MULTICARE" e "MULTICARE PHARMACEUTICALS LLC").
      Se o nome casar com mais de um, vale o único sem CNPJ brasileiro.

    Quando o fornecedor está em mais de uma adjudicação, os itens do contrato
    (ids dos itens da licitação, em itens) desempatam: vale a única dessas
    adjudicações que tem algum desses itens, com a regra "item".

    Returns:
        O id da adjudicação, a referência ao fornecedor nela (id e nome) e a
        regra usada; ou None, None e "varias" (o mesmo fornecedor venceu mais de
        uma adjudicação) ou "nenhuma".
    """
    pares = [(award.get("id"), fornecedor) for award in release.get("awards") or []
             for fornecedor in award.get("suppliers") or []]
    itens_da_adjudicacao = {award.get("id"): {item.get("id") for item in award.get("items") or []}
                            for award in release.get("awards") or []}

    def unico(candidatos: list, caso: str) -> tuple[str | None, dict | None, str] | None:
        ids = {award for award, _ in candidatos}
        if len(ids) == 1:
            return candidatos[0][0], candidatos[0][1], caso
        if len(ids) > 1 and itens:
            com_item = [p for p in candidatos if itens_da_adjudicacao.get(p[0], set()) & set(itens)]
            if len({award for award, _ in com_item}) == 1:
                return com_item[0][0], com_item[0][1], "item"
        return (None, None, "varias") if ids else None

    cnpj = _cnpj(linha)
    if cnpj:
        achado = unico([p for p in pares if p[1].get("id") == "BR-CNPJ-" + cnpj], "cnpj")
        if achado is None:
            raiz = re.compile(rf"BR-CNPJ-{cnpj[:8]}[0-9]{{6}}")
            achado = unico([p for p in pares if raiz.fullmatch(p[1].get("id") or "")], "raiz")
        return achado or (None, None, "nenhuma")
    nome = _nome(linha.get("fornecedor_nome"))
    if not nome:
        return None, None, "nenhuma"
    candidatos = [p for p in pares if _nome(p[1].get("name")).startswith(nome)]
    if len({award for award, _ in candidatos}) > 1:
        candidatos = [p for p in candidatos if not re.fullmatch(r"BR-CNPJ-[0-9]{14}", p[1].get("id") or "")]
    return unico(candidatos, "nome") or (None, None, "nenhuma")


def parte_fornecedor(linha: dict[str, str]) -> dict:
    """O fornecedor do contrato como Organization, só com o que o CSV traz.

    Com CNPJ, o id segue o da fonte (BR-CNPJ-{dígitos}); sem CNPJ (estrangeiro),
    o id é o identificador genérico do Contratos.gov.br, como EX2500592.
    """
    nome = (linha.get("fornecedor_nome") or "").strip()
    cnpj = _cnpj(linha)
    if cnpj:
        return {"id": f"BR-CNPJ-{cnpj}", "name": nome, "roles": ["supplier"],
                "identifier": {"scheme": "BR-CNPJ", "id": cnpj, "legalName": nome}}
    return {"id": (linha.get("fonecedor_cnpj_cpf_idgener") or "").strip(), "name": nome, "roles": ["supplier"]}


def _com_papel(parte: dict, papel: str) -> dict:
    """Cópia da Organization só com o papel pedido."""
    return {**parte, "roles": [papel]}


def _valor(texto: str | None) -> dict | None:
    try:
        numero = float(texto)
    except (TypeError, ValueError):
        return None
    # NaN e infinito são aceitos pelo float(), mas gravariam um JSON inválido.
    return {"amount": numero, "currency": "BRL"} if math.isfinite(numero) else None


def _parcelas(linha: dict[str, str]) -> list[dict]:
    """Um marco de pagamento por parcela, com o valor da parcela quando houver."""
    try:
        total = int(linha.get("num_parcelas") or "")
    except ValueError:
        return []
    valor = _valor(linha.get("valor_parcela"))
    marcos = []
    for n in range(1, total + 1):
        marco = {"id": f"parcela-{n}", "title": f"Parcela {n} de {total}", "type": "payment"}
        if valor:
            marco["value"] = dict(valor)
        marcos.append(marco)
    return marcos


def _numero(texto: str | None) -> float | None:
    try:
        numero = float(texto)
    except (TypeError, ValueError):
        return None
    return numero if math.isfinite(numero) else None


def id_item(tender: dict, linha_item: dict[str, str]) -> str:
    """O id do item do contrato: o do item da licitação (tender.id + número do item na compra, 5 dígitos).

    Sem número na compra, item-{id do item no CSV}.
    """
    numero = (linha_item.get("numero_item_compra") or "").strip()
    if numero.isascii() and numero.isdigit():
        return f"{tender.get('id')}{numero.zfill(5)}"
    return f"item-{linha_item['id']}"


def itens_ocds(linhas_item: list[dict[str, str]], tender: dict) -> list[dict]:
    """Converte os itens de um contrato (CSV de itens) em contracts[].items do OCDS.

    Segue a planilha de mapeamento (item de contratos): id = item da licitação,
    description = catmatseritem_id (que traz o nome, não o código), quantity,
    unit.value = valorunitario e totalValue = valortotal. O CSV não traz o
    código do item; a classification vem do item da licitação com o mesmo id.
    """
    classificacoes = {item.get("id"): item.get("classification") for item in tender.get("items") or []}
    itens = []
    for linha in linhas_item:
        item = {"id": id_item(tender, linha)}
        descricao = (linha.get("catmatseritem_id") or "").strip() or (linha.get("descricao_complementar") or "").strip()
        if descricao:
            item["description"] = descricao
        if classificacoes.get(item["id"]):
            item["classification"] = dict(classificacoes[item["id"]])
        quantidade = _numero(linha.get("quantidade"))
        if quantidade is not None:
            item["quantity"] = quantidade
        unitario = _valor(linha.get("valorunitario"))
        if unitario:
            item["unit"] = {"value": unitario}
        total = _valor(linha.get("valortotal"))
        if total:
            item["totalValue"] = total
        itens.append(item)
    return itens


def contrato_ocds(linha: dict[str, str], award: str | None, itens: list[dict] | None = None) -> dict:
    """Converte uma linha do CSV de contratos num item de contracts[] do OCDS.

    itens são os contracts[].items já convertidos (itens_ocds). Campos sem
    valor, ou com valor inválido, ficam fora do dict.
    """
    contrato = {"id": linha["id"]}
    if award:
        contrato["awardID"] = award
    contrato["title"] = f"{linha.get('tipo', '')} {linha.get('numero', '')}".strip()
    descricao = (linha.get("objeto") or "").strip()
    if (linha.get("processo") or "").strip():
        descricao = f"{descricao} (processo {linha['processo'].strip()})".strip()
    if descricao:
        contrato["description"] = descricao
    if itens:
        contrato["items"] = itens
    if linha.get("situacao") in STATUS:
        contrato["status"] = STATUS[linha["situacao"]]
    for chave, coluna in (("value", "valor_global"), ("accumulatedValue", "valor_acumulado")):
        valor = _valor(linha.get(coluna))
        if valor:
            contrato[chave] = valor
    inicio, fim = data_ocds(linha.get("vigencia_inicio")), data_ocds(linha.get("vigencia_fim"))
    periodo = {chave: data for chave, data in (("startDate", inicio), ("endDate", fim)) if data}
    if inicio and fim:
        periodo["durationInDays"] = (date.fromisoformat(fim[:10]) - date.fromisoformat(inicio[:10])).days
    if periodo:
        contrato["period"] = periodo
    assinatura = data_ocds(linha.get("data_assinatura"))
    if assinatura:
        contrato["dateSigned"] = assinatura
    marcos = _parcelas(linha)
    if marcos:
        contrato["milestones"] = marcos
    return contrato


def csvs_de_contratos(pasta_anual: Path, tipo: str = "contratos") -> list[Path]:
    """O CSV anual mais recente do tipo (contratos ou itens) de cada pasta de ano, do ano mais antigo ao mais novo.

    "Mais recente" é pelo nome, que começa com data e hora: {AAAAMMDD_HHMMSS}_{tipo}_anual_{ano}.csv.
    """
    if not pasta_anual.is_dir():
        return []
    csvs = []
    for pasta in sorted(p for p in pasta_anual.iterdir() if p.is_dir()):
        arquivos = sorted(pasta.glob(f"*_{tipo}_anual_*.csv"))
        if arquivos:
            csvs.append(arquivos[-1])
    return csvs


def _momento_item(linha: dict[str, str]) -> str:
    """A data e hora de data_inicio_item, que vem como texto de um dicionário PHP: "{'date': '2025-05-14 07:41:09...'"."""
    achado = re.search(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}", linha.get("data_inicio_item") or "")
    return achado.group(0) if achado else ""


def carrega_itens(csvs: list[Path], contratos: set[str]) -> tuple[dict[str, list[dict[str, str]]], int]:
    """Itens dos contratos pedidos, agrupados pelo id do contrato.

    Os arquivos são lidos na ordem dada; o mesmo id de item num arquivo
    posterior substitui o anterior. Se o mesmo item da compra
    (numero_item_compra) aparece mais de uma vez no mesmo contrato, fica só o
    cadastro mais recente (data_inicio_item, depois o id): na fonte, são o mesmo
    item cadastrado de novo, com a mesma quantidade e os mesmos valores.

    Returns:
        Os itens de cada contrato, em ordem do número do item na compra, e
        quantos cadastros repetidos foram deixados de fora.
    """
    por_id = {}
    for caminho in csvs:
        with caminho.open(encoding="utf-8", newline="") as arquivo:
            for linha in csv.DictReader(arquivo):
                if linha.get("contrato_id") in contratos:
                    por_id[linha["id"]] = linha
    por_item, repetidos = {}, 0
    for linha in por_id.values():
        numero = (linha.get("numero_item_compra") or "").strip()
        chave = (linha["contrato_id"], numero.zfill(5) if numero else "id-" + linha["id"])
        atual = por_item.get(chave)
        if atual is not None:
            repetidos += 1
            if (_momento_item(atual), _ordem_id(atual)) >= (_momento_item(linha), _ordem_id(linha)):
                continue
        por_item[chave] = linha
    itens = {}
    for (contrato, numero), linha in sorted(por_item.items()):
        itens.setdefault(contrato, []).append(linha)
    return itens, repetidos


def carrega_contratos(csvs: list[Path], chaves: set[str]) -> dict[str, list[dict[str, str]]]:
    """Linhas de contrato cuja chave está em chaves, agrupadas por chave.

    Os arquivos são lidos na ordem dada; o mesmo id de contrato num arquivo
    posterior substitui o anterior.
    """
    por_id = {}
    for caminho in csvs:
        with caminho.open(encoding="utf-8", newline="") as arquivo:
            for linha in csv.DictReader(arquivo):
                chave = chave_contrato(linha)
                if chave is not None and chave in chaves:
                    por_id[linha["id"]] = (chave, linha)
                else:
                    por_id.pop(linha["id"], None)
    contratos = {}
    for chave, linha in por_id.values():
        contratos.setdefault(chave, []).append(linha)
    return contratos


def _ordem_id(linha: dict) -> tuple[int, str]:
    return len(linha["id"]), linha["id"]


def compradores_por_uasg(releases: list[dict]) -> dict[str, dict]:
    """Organization de comprador de cada UASG, achada nas parties de todas as releases.

    A UASG fica em additionalIdentifiers da parte com o papel buyer; vale a primeira achada.
    """
    compradores = {}
    for release in releases:
        for parte in release.get("parties") or []:
            if "buyer" in (parte.get("roles") or []):
                for identificador in parte.get("additionalIdentifiers") or []:
                    compradores.setdefault(identificador.get("id"), parte)
    return compradores


def parte_comprador(linha: dict[str, str], compradores: dict[str, dict]) -> tuple[dict, bool]:
    """O comprador do contrato (a UASG que o assinou) como Organization.

    Returns:
        A parte, com o papel buyer, e se ela foi achada nas releases. Quando não
        é, o id é BR-UASG-{código}, porque o CSV não traz o CNPJ do órgão.
    """
    uasg = (linha.get("unidade_codigo") or "").strip()
    if uasg in compradores:
        return _com_papel(compradores[uasg], "buyer"), True
    nome = (linha.get("unidade_nome") or "").strip()
    return {"id": f"BR-UASG-{uasg}", "name": nome, "roles": ["buyer"],
            "additionalIdentifiers": [{"id": uasg, "legalName": nome}]}, False


def _fornecedor(release: dict, linha: dict[str, str], referencia: dict | None) -> dict:
    """A parte do fornecedor: a da release, se a referência ou o CNPJ a acharem; senão, a do CSV."""
    do_csv = parte_fornecedor(linha)
    alvo = (referencia or {}).get("id") or do_csv["id"]
    for parte in release.get("parties") or []:
        if parte.get("id") == alvo:
            return _com_papel(parte, "supplier")
    return do_csv


def _itens_do_contrato(release: dict, linha: dict[str, str], itens: dict[str, list[dict]],
                       contagem: Counter) -> list[dict]:
    """Os contracts[].items do contrato, ids pelo tender da release de origem, contando-os."""
    convertidos = itens_ocds(itens.get(linha["id"]) or [], release.get("tender") or {})
    contagem["itens"] += len(convertidos)
    contagem["contratos_com_itens"] += bool(convertidos)
    return convertidos


def release_compra_srp(pai: dict, linha: dict[str, str], compradores: dict[str, dict],
                       contagem: Counter, itens: dict[str, list[dict]] | None = None) -> dict:
    """Uma compra feita a partir de um registro de preços, como processo de contratação próprio.

    Segue o guia de acordos-quadro do OCDS (segunda etapa sem disputa): ocid novo,
    ligação ao pregão em relatedProcesses ("framework"), tender.id igual ao id da
    adjudicação da ata, uma adjudicação para o fornecedor e o contrato ligado a ela.
    Os itens do contrato têm os ids dos itens do pregão.
    """
    ocid = f"{pai['ocid']}-contrato-{linha['id']}"
    itens_contrato = _itens_do_contrato(pai, linha, itens or {}, contagem)
    contrato = contrato_ocds(linha, "1", itens_contrato)
    data = contrato.get("dateSigned") or data_ocds(linha.get("data_publicacao")) or pai.get("date")
    award_pai, referencia, caso = acha_adjudicacao(pai, linha, {item["id"] for item in itens_contrato})
    contagem[caso] += 1
    comprador, achado = parte_comprador(linha, compradores)
    contagem["compradores_sem_cnpj"] += not achado
    fornecedor = _fornecedor(pai, linha, referencia)
    processo = {"id": "1", "relationship": ["framework"], "scheme": "ocid", "identifier": pai["ocid"]}
    if (pai.get("tender") or {}).get("title"):
        processo["title"] = pai["tender"]["title"]
    award = {"id": "1"}
    if contrato.get("dateSigned"):
        award["date"] = contrato["dateSigned"]
    if "value" in contrato:
        award["value"] = contrato["value"]
    award["suppliers"] = [{"id": fornecedor["id"], "name": fornecedor.get("name", "")}]
    release = {"ocid": ocid, "id": f"{ocid}-{data}", "date": data, "tag": ["compiled"],
               "initiationType": "tender"}
    if pai.get("language"):
        release["language"] = pai["language"]
    release.update({
        "relatedProcesses": [processo],
        "buyer": {"id": comprador["id"], "name": comprador.get("name", "")},
        "parties": [comprador, fornecedor],
        # Sem a adjudicação da ata, o tender.id fica o do pregão de origem.
        "tender": {"id": award_pai or (pai.get("tender") or {}).get("id")},
        "awards": [award],
        "contracts": [contrato],
    })
    return release


def _cria_adjudicacao(release: dict, linha: dict[str, str]) -> str:
    """Acrescenta à release uma adjudicação só com id e fornecedor, para o contrato apontar.

    É o que o guia de awards e contracts do OCDS pede quando só se conhece o
    contrato: preencher awards.id e awards.suppliers. O fornecedor entra em
    parties se ainda não estiver lá.
    """
    fornecedor = parte_fornecedor(linha)
    ids = {parte.get("id") for parte in release["parties"]}
    if fornecedor["id"] not in ids:
        release["parties"].append(fornecedor)
    award_id = f"contrato-{linha['id']}"
    titulo = f"{linha.get('tipo', '')} {linha.get('numero', '')}".strip()
    release["awards"].append({
        "id": award_id,
        "description": f"Adjudicação criada a partir do {titulo}: a fonte não indica de qual "
                       "adjudicação desta contratação o contrato decorre.",
        "suppliers": [{"id": fornecedor["id"], "name": fornecedor["name"]}],
    })
    return award_id


def _motivo_para_descartar(release: dict, linha: dict[str, str], itens: dict[str, list[dict]],
                           medicamentos: set[str] | None) -> str | None:
    """Por que o contrato não pertence à contratação, ou None se pertence.

    - "fornecedor fora dos vencedores": nenhuma adjudicação é do fornecedor do
      contrato. É erro de cadastro na fonte: o contrato aponta para a licitação
      errada, e a chave casa por acaso.
    - "sem item de medicamento": nenhum item do contrato é um item de medicamento
      da licitação (ids em medicamentos). Sem a lista, a regra não se aplica.
    """
    tender = release.get("tender") or {}
    ids_itens = {id_item(tender, item) for item in itens.get(linha["id"]) or []}
    if acha_adjudicacao(release, linha, ids_itens)[2] == "nenhuma":
        return "fornecedor fora dos vencedores"
    if medicamentos is not None and not ids_itens & medicamentos:
        return "sem item de medicamento"
    return None


def junta(releases: list[dict], contratos: dict[str, list[dict]],
          itens: dict[str, list[dict]] | None = None,
          medicamentos: set[str] | None = None) -> tuple[list[dict], Counter, list[dict]]:
    """Liga os contratos às contratações, sem alterar as releases de entrada.

    Só entra o contrato cujo fornecedor venceu alguma adjudicação da contratação
    e, se medicamentos for dado, que tenha algum item de medicamento; os outros
    saem e vão para a lista de descartados (_motivo_para_descartar).

    Contratação sem registro de preços: os contratos entram em contracts[] da
    própria release, ligados por awardID à adjudicação do fornecedor, ou a uma
    adjudicação criada quando o fornecedor venceu mais de uma e os itens não
    desempatam.

    Registro de preços (SRP): a release do pregão fica como veio, e cada contrato
    vira uma release nova logo depois dela (release_compra_srp).

    itens são as linhas do CSV de itens por id de contrato (carrega_itens); viram
    contracts[].items e desempatam o vencedor quando o fornecedor tem mais de
    uma adjudicação. medicamentos são os ids dos itens de medicamento das
    licitações (tender.items[].id).

    Returns:
        As releases, a contagem e os contratos descartados (tender_id, contrato,
        titulo, fornecedor, motivo).
    """
    itens = itens or {}
    contagem = Counter()
    descartados = []
    compradores = compradores_por_uasg(releases)
    resultado = []
    for release in releases:
        tender_id = (release.get("tender") or {}).get("id")
        linhas = []
        for linha in sorted(contratos.get(tender_id) or [], key=_ordem_id):
            motivo = _motivo_para_descartar(release, linha, itens, medicamentos)
            if motivo is None:
                linhas.append(linha)
                continue
            contagem["descartados_fornecedor" if motivo.startswith("fornecedor") else "descartados_item"] += 1
            descartados.append({"tender_id": tender_id, "contrato": linha["id"],
                                "titulo": f"{linha.get('tipo', '')} {linha.get('numero', '')}".strip(),
                                "fornecedor": linha.get("fornecedor_nome", ""), "motivo": motivo})
        if not linhas:
            resultado.append(release)
            continue
        contagem["contratacoes_com_contrato"] += 1
        contagem["contratos"] += len(linhas)
        contagem["datas_invalidas"] += sum(
            1 for linha in linhas for coluna in COLUNAS_DATA
            if (linha.get(coluna) or "").strip() and data_ocds(linha[coluna]) is None)
        if eh_srp(release):
            contagem["contratacoes_srp"] += 1
            contagem["compras_srp"] += len(linhas)
            resultado.append(release)
            resultado.extend(release_compra_srp(release, linha, compradores, contagem, itens) for linha in linhas)
            continue
        nova = {**release, "awards": list(release.get("awards") or []),
                "parties": list(release.get("parties") or [])}
        contratos_ocds = []
        for linha in linhas:
            itens_contrato = _itens_do_contrato(release, linha, itens, contagem)
            award, _, caso = acha_adjudicacao(release, linha, {item["id"] for item in itens_contrato})
            contagem[caso] += 1
            if award is None:
                award = _cria_adjudicacao(nova, linha)
                contagem["adjudicacoes_criadas"] += 1
            contratos_ocds.append(contrato_ocds(linha, award, itens_contrato))
        nova["contracts"] = contratos_ocds
        resultado.append(nova)
    return resultado, contagem, descartados


def pacote(releases: list[dict], momento: datetime) -> dict:
    """Embrulha as releases no pacote (release package) que o OCDS exige para publicação.

    publishedDate é o momento da geração, no horário de Brasília.
    """
    return {
        "uri": URI_TASK,
        "version": "1.1",
        "publishedDate": f"{momento:%Y-%m-%dT%H:%M:%S}{FUSO}",
        "publisher": dict(PUBLICADOR),
        "license": LICENCA,
        "publicationPolicy": POLITICA,
        "extensions": list(EXTENSOES),
        "releases": releases,
    }


# : ARQUIVOS -------------------------------------------------------------------

def mais_recente(pasta: Path, padrao: str) -> Path | None:
    """O arquivo mais recente da pasta que casa com o padrão, ou None.

    "Mais recente" é pelo nome, que começa com a data e a hora da coleta.
    """
    arquivos = sorted(pasta.glob(padrao)) if pasta.is_dir() else []
    return arquivos[-1] if arquivos else None
