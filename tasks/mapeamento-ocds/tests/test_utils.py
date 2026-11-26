"""Testes das funções do mapeamento OCDS (utils.py).

Rodar da raiz do repositório:
    python -m unittest discover -s tasks/mapeamento-ocds/tests -v
"""

import csv
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import utils  # noqa: E402

# : CONTRATOS ------------------------------------------------------------------

LINHA = {
    "id": "456014", "tipo": "Contrato", "numero": "00038/2025", "objeto": "VOLANESORSENA",
    "processo": "25000.154547/2025-11", "situacao": "Ativo", "valor_global": "100.0",
    "valor_acumulado": "60.0", "num_parcelas": "2", "valor_parcela": "50.0",
    "vigencia_inicio": "2025-02-12", "vigencia_fim": "2026-02-12", "data_assinatura": "2025-02-12",
    "fonecedor_cnpj_cpf_idgener": "25.210.463/0003-70",
    "unidade_compra": "250005", "codigo_modalidade": "05", "licitacao_numero": "90098/2025",
}


class TestConversao(unittest.TestCase):
    def test_chave_do_contrato(self):
        linha = {"unidade_compra": "153114", "codigo_modalidade": "5", "licitacao_numero": "00009/2022"}
        self.assertEqual(utils.chave_contrato(linha), "15311405000092022")
        for numero in ("", "SISPP", "9/22", None):
            self.assertIsNone(utils.chave_contrato({**linha, "licitacao_numero": numero}))
        self.assertIsNone(utils.chave_contrato({**linha, "unidade_compra": ""}))

    def test_data_ocds(self):
        self.assertEqual(utils.data_ocds("2025-02-12"), "2025-02-12T00:00:00-03:00")
        self.assertEqual(utils.data_ocds("2025-01-24 00:00:00.0000000"), "2025-01-24T00:00:00-03:00")
        for texto in (None, "", "20223-07-10", "2025-13-40"):
            self.assertIsNone(utils.data_ocds(texto))

    def test_acha_adjudicacao(self):
        multicare_llc = {"id": "BR-CNPJ-US12345", "name": "MULTICARE PHARMACEUTICALS LLC"}
        release = {"awards": [
            {"id": "1", "suppliers": [{"id": "BR-CNPJ-25210463000370", "name": "A"}]},
            {"id": "2", "suppliers": [{"id": "BR-CNPJ-11111111000111", "name": "B"}]},
            {"id": "3", "suppliers": [{"id": "BR-CNPJ-11111111000111", "name": "B"}]},
            {"id": "4", "suppliers": [{"id": "BR-CNPJ-32929819000710", "name": "C"}]},
            {"id": "5", "suppliers": [multicare_llc]},
            {"id": "6", "suppliers": [{"id": "BR-CNPJ-22222222000122", "name": "MULTICARE PHARMACEUTICALS LTDA"}]},
        ]}

        def acha(documento, nome=""):
            return utils.acha_adjudicacao(release, {"fonecedor_cnpj_cpf_idgener": documento, "fornecedor_nome": nome})

        self.assertEqual(acha("25.210.463/0003-70"), ("1", release["awards"][0]["suppliers"][0], "cnpj"))
        self.assertEqual(acha("11.111.111/0001-11"), (None, None, "varias"))
        # Filial: a raiz do CNPJ (8 dígitos) aponta para uma única adjudicação.
        self.assertEqual(acha("32.929.819/0004-77")[::2], ("4", "raiz"))
        # Estrangeiro: nome do contrato no início do nome do vencedor; havendo dois, vale o estrangeiro.
        self.assertEqual(acha("EX2500516", "MULTICARE PHARMACEUTICALS"), ("5", multicare_llc, "nome"))
        self.assertEqual(acha("EX2500516", "Multicare")[::2], ("5", "nome"))
        self.assertEqual(acha("EX2500592", "UNIPHAR"), (None, None, "nenhuma"))
        self.assertEqual(acha("99.999.999/0001-99"), (None, None, "nenhuma"))
        self.assertEqual(acha(""), (None, None, "nenhuma"))
        self.assertEqual(utils.acha_adjudicacao({}, {"fonecedor_cnpj_cpf_idgener": "25.210.463/0003-70"}),
                         (None, None, "nenhuma"))

    def test_eh_srp(self):
        self.assertTrue(utils.eh_srp({"tender": {"procurementMethodDetails": "modoDisputaId: 3; srp: true"}}))
        self.assertFalse(utils.eh_srp({"tender": {"procurementMethodDetails": "srp: false"}}))
        self.assertFalse(utils.eh_srp({"tender": {}}))

    def test_parte_fornecedor_do_csv(self):
        self.assertEqual(utils.parte_fornecedor({"fonecedor_cnpj_cpf_idgener": "25.210.463/0003-70",
                                                 "fornecedor_nome": "A"}),
                         {"id": "BR-CNPJ-25210463000370", "name": "A", "roles": ["supplier"],
                          "identifier": {"scheme": "BR-CNPJ", "id": "25210463000370", "legalName": "A"}})
        self.assertEqual(utils.parte_fornecedor({"fonecedor_cnpj_cpf_idgener": "EX2500592", "fornecedor_nome": "U"}),
                         {"id": "EX2500592", "name": "U", "roles": ["supplier"]})

    def test_contrato_ocds(self):
        self.assertEqual(utils.contrato_ocds(LINHA, "1"), {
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
        sem = utils.contrato_ocds({**LINHA, "situacao": "Inativo", "valor_global": "x", "valor_acumulado": "",
                                   "num_parcelas": "0", "vigencia_fim": "", "data_assinatura": ""}, None)
        self.assertEqual(sem["status"], "terminated")
        for chave in ("awardID", "value", "accumulatedValue", "dateSigned", "milestones"):
            self.assertNotIn(chave, sem)
        self.assertEqual(sem["period"], {"startDate": "2025-02-12T00:00:00-03:00"})

    def test_valor_nao_finito_fica_fora(self):
        # NaN e infinito virariam um JSON inválido.
        for texto in ("NaN", "inf", "-Infinity"):
            contrato = utils.contrato_ocds({**LINHA, "valor_global": texto, "valor_acumulado": texto,
                                            "valor_parcela": texto}, None)
            self.assertNotIn("value", contrato)
            self.assertNotIn("accumulatedValue", contrato)
            self.assertNotIn("value", contrato["milestones"][0])

    def test_contrato_ocds_campos_ausentes(self):
        # Parcela sem valor gera o marco sem value; processo vazio não entra na descrição.
        contrato = utils.contrato_ocds({**LINHA, "processo": "", "valor_parcela": "", "num_parcelas": "1",
                                        "situacao": "Outra"}, None)
        self.assertEqual(contrato["description"], "VOLANESORSENA")
        self.assertNotIn("status", contrato)
        self.assertEqual(contrato["milestones"], [{"id": "parcela-1", "title": "Parcela 1 de 1", "type": "payment"}])


COLUNAS = list(LINHA)
CHAVE = "25000505900982025"  # a chave de LINHA


def grava_csv(caminho, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)


COMPRADOR = {"id": "BR-CNPJ-00394544000185", "name": "MINISTERIO DA SAUDE", "roles": ["buyer", "procuringEntity"],
             "additionalIdentifiers": [{"id": "250005", "legalName": "DLOG"}]}
FORNECEDOR = {"id": "BR-CNPJ-25210463000370", "name": "F", "roles": ["tenderer", "supplier"]}


def release(tender_id, ocid, srp=False):
    return {"ocid": ocid, "id": f"{ocid}-2025-02-10T08:37:54-03:00", "date": "2025-02-10T08:37:54-03:00",
            "tag": ["compiled"], "initiationType": "tender", "language": "pt",
            "buyer": {"id": COMPRADOR["id"], "name": COMPRADOR["name"]},
            "parties": [COMPRADOR, FORNECEDOR],
            "tender": {"id": tender_id, "title": "Edital",
                       "procurementMethodDetails": f"modoDisputaId: 3; srp: {'true' if srp else 'false'}"},
            "awards": [{"id": "1", "suppliers": [{"id": FORNECEDOR["id"], "name": "F"}]}]}


class TestEntradas(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)

    def test_mais_recente(self):
        pasta = self.raiz / "2025"
        pasta.mkdir()
        for nome in ("20261103_170224_contratacoes_2025.jsonl", "20261104_164726_contratacoes_2025.jsonl",
                     "20261105_000000_contratacoes_2025_df.jsonl", "20261106_000000_contratacoes_2025.jsonl.gz"):
            (pasta / nome).write_text("")
        self.assertEqual(utils.mais_recente(pasta, "*_contratacoes_2025.jsonl"),
                         pasta / "20261104_164726_contratacoes_2025.jsonl")
        self.assertIsNone(utils.mais_recente(pasta, "*_contratacoes_2026.jsonl"))
        self.assertIsNone(utils.mais_recente(self.raiz / "nao-existe", "*"))

    def test_escolhe_csvs_de_contratos(self):
        anual = self.raiz / "anual"
        for caminho in ("2025/20261103_170224_contratos_anual_2025.csv",
                        "2025/20261116_165056_contratos_anual_2025.csv",
                        "2025/20261124_105947_itens_anual_2025.csv",
                        "2026/20261116_165056_contratos_anual_2026.csv"):
            grava_csv(anual / caminho, [])
        (anual / "2027").mkdir()
        # O arquivo de itens, mais novo, não pode ser tomado pelo de contratos.
        self.assertEqual(utils.csvs_de_contratos(anual), [
            anual / "2025" / "20261116_165056_contratos_anual_2025.csv",
            anual / "2026" / "20261116_165056_contratos_anual_2026.csv",
        ])
        self.assertEqual(utils.csvs_de_contratos(anual, "itens"),
                         [anual / "2025" / "20261124_105947_itens_anual_2025.csv"])
        self.assertEqual(utils.csvs_de_contratos(self.raiz / "nao-existe"), [])

    def test_carrega_contratos_ano_mais_recente_vence(self):
        anual = self.raiz / "anual"
        antigo, novo = anual / "2025" / "a.csv", anual / "2026" / "b.csv"
        grava_csv(antigo, [{**LINHA, "objeto": "antigo"},
                           {**LINHA, "id": "9", "licitacao_numero": "00001/2020"}])
        grava_csv(novo, [{**LINHA, "objeto": "novo"}, {**LINHA, "id": "7"}])
        contratos = utils.carrega_contratos([antigo, novo], {CHAVE})
        self.assertEqual(list(contratos), [CHAVE])
        self.assertEqual(sorted((l["id"], l["objeto"]) for l in contratos[CHAVE]),
                         [("456014", "novo"), ("7", "VOLANESORSENA")])

    def test_linha_sem_chave_nunca_entra(self):
        # Uma release sem tender.id põe None no conjunto de chaves; as linhas sem chave não podem casar com ela.
        caminho = self.raiz / "anual" / "2025" / "a.csv"
        grava_csv(caminho, [LINHA, {**LINHA, "id": "8", "licitacao_numero": "SISPP"}])
        self.assertEqual(list(utils.carrega_contratos([caminho], {CHAVE, None})), [CHAVE])


LINHA_UASG = {**LINHA, "unidade_codigo": "250005", "unidade_nome": "DLOG", "fornecedor_nome": "F",
              "data_publicacao": "2025-02-13"}


class TestJunta(unittest.TestCase):
    def test_sem_srp_contratos_entram_na_propria_release(self):
        com, sem = release(CHAVE, "ocds-1"), release("99999999999999999", "ocds-2")
        contratos = {CHAVE: [{**LINHA, "id": "10"}, {**LINHA, "id": "9"}]}
        resultado, contagem, _ = utils.junta([com, sem], contratos)
        self.assertEqual([r["ocid"] for r in resultado], ["ocds-1", "ocds-2"])
        self.assertEqual([c["id"] for c in resultado[0]["contracts"]], ["9", "10"])
        self.assertEqual(resultado[0]["contracts"][0]["awardID"], "1")
        self.assertEqual(resultado[0]["awards"], com["awards"])
        self.assertEqual(resultado[1], release("99999999999999999", "ocds-2"))
        self.assertNotIn("contracts", com)  # a release de entrada não é alterada
        self.assertEqual(contagem["contratacoes_com_contrato"], 1)
        self.assertEqual(contagem["contratos"], 2)
        self.assertEqual(contagem["cnpj"], 2)

    def test_fornecedor_fora_dos_vencedores_sai_do_pacote(self):
        # Erro de cadastro na fonte: a chave casa, mas a empresa não venceu a contratação.
        linha = {**LINHA, "fonecedor_cnpj_cpf_idgener": "18.284.407/0001-53", "fornecedor_nome": "CENTRO"}
        for srp in (False, True):
            with self.subTest(srp=srp):
                entrada = release(CHAVE, "ocds-1", srp=srp)
                resultado, contagem, descartados = utils.junta([entrada], {CHAVE: [linha]})
                self.assertEqual(resultado, [release(CHAVE, "ocds-1", srp=srp)])
                self.assertEqual(contagem["contratacoes_com_contrato"], 0)
                self.assertEqual(contagem["contratos"], 0)
                self.assertEqual(contagem["descartados_fornecedor"], 1)
                self.assertEqual(descartados, [{"tender_id": CHAVE, "contrato": "456014",
                                                "titulo": "Contrato 00038/2025", "fornecedor": "CENTRO",
                                                "motivo": "fornecedor fora dos vencedores"}])

    def test_sem_srp_fornecedor_em_duas_adjudicacoes_ganha_adjudicacao_criada(self):
        # Guia OCDS: com só o contrato, preencher awards.id e awards.suppliers.
        entrada = com_itens(release(CHAVE, "ocds-1"))
        resultado, contagem, descartados = utils.junta([entrada], {CHAVE: [LINHA]})
        saida = resultado[0]
        self.assertEqual(saida["contracts"][0]["awardID"], "contrato-456014")
        self.assertEqual(saida["awards"][:2], entrada["awards"])
        criada = saida["awards"][2]
        self.assertEqual(criada["id"], "contrato-456014")
        self.assertEqual(criada["suppliers"][0]["id"], FORNECEDOR["id"])
        self.assertIn("Contrato 00038/2025", criada["description"])
        self.assertEqual(len(entrada["awards"]), 2)
        self.assertEqual(contagem["varias"], 1)
        self.assertEqual(contagem["adjudicacoes_criadas"], 1)
        self.assertEqual(descartados, [])

    def test_srp_vira_processo_separado_ligado_a_ata(self):
        pai = release(CHAVE, "ocds-1", srp=True)
        resultado, contagem, _ = utils.junta([pai], {CHAVE: [LINHA_UASG]})
        self.assertEqual(len(resultado), 2)
        self.assertIs(resultado[0], pai)  # a release do pregão fica como veio, sem contracts
        self.assertNotIn("contracts", pai)
        compra = resultado[1]
        self.assertEqual(compra["ocid"], "ocds-1-contrato-456014")
        self.assertEqual(compra["date"], "2025-02-12T00:00:00-03:00")
        self.assertEqual(compra["id"], "ocds-1-contrato-456014-2025-02-12T00:00:00-03:00")
        self.assertEqual(compra["tag"], ["compiled"])
        self.assertEqual(compra["initiationType"], "tender")
        self.assertEqual(compra["relatedProcesses"], [{"id": "1", "relationship": ["framework"], "scheme": "ocid",
                                                       "identifier": "ocds-1", "title": "Edital"}])
        self.assertEqual(compra["tender"], {"id": "1"})  # o id da adjudicação da ata
        self.assertEqual(compra["buyer"], pai["buyer"])
        self.assertEqual(compra["parties"], [{**COMPRADOR, "roles": ["buyer"]}, {**FORNECEDOR, "roles": ["supplier"]}])
        self.assertEqual(compra["awards"], [{"id": "1", "date": "2025-02-12T00:00:00-03:00",
                                             "value": {"amount": 100.0, "currency": "BRL"},
                                             "suppliers": [{"id": FORNECEDOR["id"], "name": "F"}]}])
        self.assertEqual(compra["contracts"], [utils.contrato_ocds(LINHA_UASG, "1")])
        self.assertEqual(contagem["contratacoes_srp"], 1)
        self.assertEqual(contagem["compras_srp"], 1)
        self.assertEqual(contagem["cnpj"], 1)

    def test_srp_carona_e_fornecedor_em_duas_adjudicacoes_da_ata(self):
        # Outra UASG (carona) e fornecedor que venceu duas adjudicações da ata, sem itens para desempatar.
        linha = {**LINHA_UASG, "unidade_codigo": "160143", "unidade_nome": "HOSPITAL", "data_assinatura": ""}
        outro = release("16014305000012025", "ocds-9")
        outro["parties"] = [{**COMPRADOR, "id": "BR-CNPJ-07526557000100", "name": "COMANDO DO EXERCITO",
                             "additionalIdentifiers": [{"id": "160143", "legalName": "HOSPITAL"}]}]
        pai = com_itens(release(CHAVE, "ocds-1", srp=True))
        resultado, contagem, _ = utils.junta([pai, outro], {CHAVE: [linha]})
        compra = resultado[1]
        self.assertEqual(compra["date"], "2025-02-13T00:00:00-03:00")  # sem assinatura, vale a publicação
        self.assertEqual(compra["tender"], {"id": CHAVE})  # sem adjudicação da ata, o tender.id do pregão
        self.assertEqual(compra["buyer"], {"id": "BR-CNPJ-07526557000100", "name": "COMANDO DO EXERCITO"})
        self.assertEqual(compra["contracts"][0]["awardID"], "1")
        self.assertEqual(contagem["varias"], 1)

    def test_srp_comprador_desconhecido(self):
        linha = {**LINHA_UASG, "unidade_codigo": "999999", "unidade_nome": "UNIDADE X"}
        resultado, contagem, _ = utils.junta([release(CHAVE, "ocds-1", srp=True)], {CHAVE: [linha]})
        self.assertEqual(resultado[1]["buyer"], {"id": "BR-UASG-999999", "name": "UNIDADE X"})
        self.assertEqual(resultado[1]["parties"][0], {"id": "BR-UASG-999999", "name": "UNIDADE X", "roles": ["buyer"],
                                                      "additionalIdentifiers": [{"id": "999999",
                                                                                 "legalName": "UNIDADE X"}]})
        self.assertEqual(contagem["compradores_sem_cnpj"], 1)

    def test_junta_conta_datas_invalidas(self):
        linhas = [{**LINHA, "data_assinatura": "20223-07-10", "vigencia_fim": "2025-13-40"},
                  {**LINHA, "id": "2", "data_assinatura": ""}]  # vazia não é inválida
        _, contagem, _ = utils.junta([release(CHAVE, "ocds-1")], {CHAVE: linhas})
        self.assertEqual(contagem["datas_invalidas"], 2)


class TestPacote(unittest.TestCase):
    def test_pacote_de_releases(self):
        releases = [release(CHAVE, "ocds-1")]
        pacote = utils.pacote(releases, datetime(2026, 11, 23, 18, 30, 5))
        self.assertEqual(pacote["version"], "1.1")
        self.assertEqual(pacote["publishedDate"], "2026-11-23T18:30:05-03:00")
        self.assertEqual(pacote["publisher"]["name"], "Transparência Brasil")
        self.assertEqual(pacote["license"], "https://creativecommons.org/licenses/by/4.0/")
        self.assertTrue(pacote["uri"].startswith("https://github.com/Transparencia-Brasil/medicamentos-fdcc/"))
        self.assertTrue(pacote["publicationPolicy"].endswith("tasks/mapeamento-ocds/README.md"))
        # As extensões da fonte: sem elas, campos como tender.lots viram campos adicionais no validador.
        self.assertIn("https://raw.githubusercontent.com/open-contracting-extensions/ocds_lots_extension/v1.1.5/"
                      "extension.json", pacote["extensions"])
        self.assertEqual(len(pacote["extensions"]), 8)
        self.assertIs(pacote["releases"], releases)


# : ITENS DOS CONTRATOS --------------------------------------------------------

COLUNAS_ITEM = ["id", "contrato_id", "tipo_id", "tipo_material", "grupo_id", "catmatseritem_id",
                "descricao_complementar", "quantidade", "valorunitario", "valortotal", "numero_item_compra",
                "data_inicio_item"]
ITEM = {"id": "2651305", "contrato_id": "456014", "tipo_id": "Material", "tipo_material": "Consumo",
        "grupo_id": "GRUPO GENERICO MATERIAIS", "catmatseritem_id": "VOLANESORSENA",
        "descricao_complementar": "VOLANESORSENA 285 MG/ML", "quantidade": "2", "valorunitario": "50.0",
        "valortotal": "100.0", "numero_item_compra": "00003",
        "data_inicio_item": "{'date': '2025-05-14 07:41:09.000000', 'timezone_type': 3}"}


def grava_itens(caminho, linhas):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS_ITEM)
        escritor.writeheader()
        escritor.writerows(linhas)


def com_itens(release_):
    """A release com dois itens na licitação, o 00003 (com classificação) e o 00004, em adjudicações diferentes."""
    tid = release_["tender"]["id"]
    release_["tender"]["items"] = [
        {"id": tid + "00003", "classification": {"scheme": "CNBS", "id": "450001", "description": "VOLANESORSENA"}},
        {"id": tid + "00004", "classification": {"scheme": "CNBS", "id": "450002"}},
    ]
    release_["awards"] = [
        {"id": "1", "suppliers": [{"id": FORNECEDOR["id"], "name": "F"}], "items": [{"id": tid + "00003"}]},
        {"id": "2", "suppliers": [{"id": FORNECEDOR["id"], "name": "F"}], "items": [{"id": tid + "00004"}]},
    ]
    return release_


class TestItens(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)

    def test_carrega_itens_so_dos_contratos_pedidos_e_ano_mais_recente_vence(self):
        antigo, novo = self.raiz / "2025" / "a.csv", self.raiz / "2026" / "b.csv"
        grava_itens(antigo, [ITEM, {**ITEM, "id": "9", "contrato_id": "999"}])
        grava_itens(novo, [{**ITEM, "quantidade": "3"}, {**ITEM, "id": "7", "numero_item_compra": "00001"}])
        itens, repetidos = utils.carrega_itens([antigo, novo], {"456014"})
        self.assertEqual(list(itens), ["456014"])
        # Em ordem do número do item na compra; a versão de 2026 substitui a de 2025.
        self.assertEqual([(l["id"], l["quantidade"]) for l in itens["456014"]], [("7", "2"), ("2651305", "3")])
        self.assertEqual(repetidos, 0)

    def test_mesmo_item_da_compra_cadastrado_duas_vezes_fica_o_mais_recente(self):
        caminho = self.raiz / "2025" / "a.csv"
        recente = {**ITEM, "id": "2761450", "data_inicio_item": "{'date': '2025-06-23 15:06:53.000000'}"}
        grava_itens(caminho, [ITEM, recente])
        itens, repetidos = utils.carrega_itens([caminho], {"456014"})
        self.assertEqual([l["id"] for l in itens["456014"]], ["2761450"])
        self.assertEqual(repetidos, 1)

    def test_itens_ocds(self):
        tender = com_itens(release(CHAVE, "ocds-1"))["tender"]
        sem_numero = {**ITEM, "id": "88", "numero_item_compra": "", "catmatseritem_id": "", "valortotal": "x"}
        self.assertEqual(utils.itens_ocds([ITEM, sem_numero], tender), [
            {"id": CHAVE + "00003", "description": "VOLANESORSENA",
             "classification": {"scheme": "CNBS", "id": "450001", "description": "VOLANESORSENA"},
             "quantity": 2.0, "unit": {"value": {"amount": 50.0, "currency": "BRL"}},
             "totalValue": {"amount": 100.0, "currency": "BRL"}},
            # Sem número na compra, o id é o do item no CSV; sem nome, vale a descrição complementar.
            {"id": "item-88", "description": "VOLANESORSENA 285 MG/ML", "quantity": 2.0,
             "unit": {"value": {"amount": 50.0, "currency": "BRL"}}},
        ])

    def test_mesmo_fornecedor_em_varias_adjudicacoes_desempata_pelo_item(self):
        release_ = com_itens(release(CHAVE, "ocds-1"))
        linha = {"fonecedor_cnpj_cpf_idgener": "25.210.463/0003-70"}
        self.assertEqual(utils.acha_adjudicacao(release_, linha)[::2], (None, "varias"))
        self.assertEqual(utils.acha_adjudicacao(release_, linha, {CHAVE + "00004"})[::2], ("2", "item"))
        # Itens de duas adjudicações não desempatam.
        self.assertEqual(utils.acha_adjudicacao(release_, linha, {CHAVE + "00003", CHAVE + "00004"})[::2],
                         (None, "varias"))

    def test_junta_poe_os_itens_no_contrato_sem_srp_e_com_srp(self):
        for srp in (False, True):
            with self.subTest(srp=srp):
                entrada = com_itens(release(CHAVE, "ocds-1", srp=srp))
                resultado, contagem, _ = utils.junta([entrada], {CHAVE: [LINHA_UASG]}, {"456014": [ITEM]})
                contrato = resultado[-1]["contracts"][0]
                self.assertEqual([i["id"] for i in contrato["items"]], [CHAVE + "00003"])
                self.assertEqual(contagem["itens"], 1)
                self.assertEqual(contagem["contratos_com_itens"], 1)
                # O item desempata entre as duas adjudicações do mesmo fornecedor.
                self.assertEqual(contagem["item"], 1)
                if srp:
                    self.assertEqual(resultado[1]["tender"], {"id": "1"})
                else:
                    self.assertEqual(contrato["awardID"], "1")

    def test_regra_do_item_de_medicamento(self):
        # ITEM é o item 00003 da licitação; o contrato só entra se algum item dele for de medicamento.
        for medicamentos, itens, entra in (({CHAVE + "00003"}, {"456014": [ITEM]}, True),
                                           ({CHAVE + "00004"}, {"456014": [ITEM]}, False),
                                           ({CHAVE + "00003"}, {}, False),  # sem itens, não há como saber
                                           (None, {}, True)):  # sem a lista, a regra não se aplica
            with self.subTest(medicamentos=medicamentos, itens=itens):
                entrada = com_itens(release(CHAVE, "ocds-1"))
                resultado, contagem, descartados = utils.junta([entrada], {CHAVE: [LINHA_UASG]}, itens, medicamentos)
                self.assertEqual("contracts" in resultado[0], entra)
                self.assertEqual(contagem["contratos"], int(entra))
                self.assertEqual(contagem["descartados_item"], int(not entra))
                self.assertEqual([d["motivo"] for d in descartados], [] if entra else ["sem item de medicamento"])
                if not entra:
                    self.assertEqual(contagem["itens"], 0)

    def test_contrato_sem_itens_fica_sem_a_chave(self):
        resultado, contagem, _ = utils.junta([release(CHAVE, "ocds-1")], {CHAVE: [LINHA]}, {})
        self.assertNotIn("items", resultado[0]["contracts"][0])
        self.assertEqual(contagem["contratos_com_itens"], 0)


# : FILTRO DO DF ---------------------------------------------------------------

def processo_uf(uf_comprador, outras_partes=(), papeis=("buyer", "procuringEntity")):
    """Release mínima com o comprador na UF indicada (None = sem UF)."""
    comprador = {"id": "BR-CNPJ-1", "name": "ORGAO", "roles": list(papeis)}
    if uf_comprador is not None:
        comprador["address"] = {"region": uf_comprador, "locality": "CIDADE"}
    return {"ocid": "ocds-1", "buyer": {"id": "BR-CNPJ-1", "name": "ORGAO"},
            "parties": [*outras_partes, comprador]}


class TestUfDoComprador(unittest.TestCase):
    def test_uf_do_comprador(self):
        self.assertEqual(utils.uf_do_comprador(processo_uf("DF")), "DF")
        self.assertEqual(utils.uf_do_comprador(processo_uf("GO")), "GO")

    def test_sem_uf_ou_uf_vazia(self):
        self.assertIsNone(utils.uf_do_comprador(processo_uf(None)))
        self.assertIsNone(utils.uf_do_comprador(processo_uf("")))

    def test_outra_parte_no_df_nao_conta_se_o_comprador_e_de_fora(self):
        fornecedor = {"id": "BR-CNPJ-2", "roles": ["supplier"], "address": {"region": "DF"}}
        self.assertEqual(utils.uf_do_comprador(processo_uf("GO", outras_partes=[fornecedor])), "GO")

    def test_comprador_e_achado_pelo_id_e_nao_pelo_papel(self):
        outra = {"id": "BR-CNPJ-2", "roles": ["buyer"], "address": {"region": "GO"}}
        self.assertEqual(utils.uf_do_comprador(processo_uf("DF", outras_partes=[outra], papeis=["tenderer"])), "DF")

    def test_sem_buyer_nao_casa_com_parte_sem_id(self):
        self.assertIsNone(utils.uf_do_comprador({"buyer": None, "parties": [{"address": {"region": "DF"}}]}))

    def test_parte_que_nao_e_objeto_levanta_attribute_error(self):
        with self.assertRaises(AttributeError):
            utils.uf_do_comprador({"buyer": {"id": "x"}, "parties": ["x"]})



class TestEsferaDoComprador(unittest.TestCase):
    def test_esfera_do_comprador_e_nao_de_outra_parte(self):
        # Em processo(), uma parte Federal vem antes do comprador Distrital.
        self.assertEqual(utils.esfera_do_comprador(processo()), "Distrital")

    def test_outras_esferas(self):
        for esfera in ("Federal", "Não se Aplica"):
            release = processo()
            utils.comprador(release)["details"]["classifications"][0]["description"] = esfera
            with self.subTest(esfera=esfera):
                self.assertEqual(utils.esfera_do_comprador(release), esfera)

    def test_sem_classificacao_de_esfera(self):
        release = processo()
        del utils.comprador(release)["details"]
        self.assertIsNone(utils.esfera_do_comprador(release))
        self.assertIsNone(utils.esfera_do_comprador(processo_uf("DF")))


# : FILTRO DE MEDICAMENTOS -----------------------------------------------------

DIPIRONA = "267500"  # está no catálogo dos testes
FORA_DO_CATALOGO = "150000"
CATALOGO = {DIPIRONA: "DIPIRONA"}


def item(id_, codigo=None, ncm=None, com_lote=True):
    """Devolve (item, lote). O código vai em classification.id e no catalogItemCode do lote, como na fonte."""
    novo = {
        "id": id_,
        "unit": {"name": "COMPRIMIDO", "value": {"amount": 0.5, "currency": "BRL"}},
        "quantity": 1000.0,
        "classification": {"scheme": "CNBS"},
        "description": "DIPIRONA SÓDICA 500 MG",
    }
    if codigo is not None:
        novo["classification"]["id"] = codigo
    if not com_lote:
        return novo, None
    novo["relatedLot"] = f"lot-{id_}"
    lote = {"id": f"lot-{id_}", "statusDetails": "Homologado"}
    if codigo is not None:
        lote["catalogItemCode"] = codigo
    if ncm is not None:
        lote["ncmNbsCode"] = ncm
    return novo, lote


def award(id_, item_id, fornecedores=(("BR-CNPJ-11222333000144", "FARMA A"),)):
    return {
        "id": id_,
        "date": "2025-03-01T00:00:00Z",
        "value": {"amount": 99999.0, "currency": "BRL"},
        "suppliers": [{"id": doc, "name": nome} for doc, nome in fornecedores],
        "items": [{
            "id": item_id,
            "unit": {"name": "COMPRIMIDO", "value": {"amount": 0.45, "currency": "BRL"}},
            "quantity": 600.0,
            "relatedLot": f"lot-{item_id}",
            "statusDetails": "Homologado",
        }],
    }


def processo(*itens_e_lotes, awards=None, ocid="ocds-1"):
    comprador = {
        "id": "BR-CNPJ-00394700000108",
        "name": "SES DF",
        "identifier": {"id": "00394700000108", "scheme": "BR-CNPJ"},
        "address": {"region": "DF"},
        "details": {"classifications": [
            {"id": "BRA-ESFERA-D", "scheme": "BRA-ESFERA", "description": "Distrital"},
            {"id": "BRA-PODER-E", "scheme": "BRA-PODER", "description": "Executivo"},
        ]},
        "additionalIdentifiers": [{"id": "926119", "legalName": "SES DF UNIDADE"}],
    }
    # Outra parte antes do comprador, com esfera diferente: o comprador é achado pelo id.
    outra = {
        "id": "BR-CNPJ-99",
        "name": "OUTRO ORGAO",
        "identifier": {"id": "99"},
        "details": {"classifications": [{"scheme": "BRA-ESFERA", "description": "Federal"}]},
    }
    release = {
        "ocid": ocid,
        "date": "2025-01-09T13:33:27-03:00",
        "buyer": {"id": "BR-CNPJ-00394700000108", "name": "SES DF"},
        "parties": [outra, comprador],
        "tender": {
            "id": "92611905000012025",
            "description": "Aquisição de medicamentos",
            "items": [i for i, _ in itens_e_lotes],
            "lots": [l for _, l in itens_e_lotes if l is not None],
        },
    }
    if awards is not None:
        release["awards"] = awards
    return release


class TestCatalogo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.caminho = Path(tmp.name) / "catmat.csv"

    def test_carrega_catalogo_com_as_colunas_do_catmat(self):
        self.caminho.write_text(
            '"codigo_classe","nome_pdm","codigo_item","nome_item"\n'
            f'6505,"DIPIRONA",{DIPIRONA},"Dipirona"\n6505,"X",00123,"X"\n', encoding="utf-8")
        self.assertEqual(utils.carrega_catalogo(self.caminho), {DIPIRONA: "DIPIRONA", "123": "X"})

    def test_catalogo_sem_as_colunas_ou_vazio(self):
        for texto in ("codigo,nome\n1,X\n", "codigo_item,nome_pdm\n"):
            self.caminho.write_text(texto, encoding="utf-8")
            with self.subTest(texto=texto), self.assertRaises(ValueError):
                utils.carrega_catalogo(self.caminho)

    def test_normaliza_codigo(self):
        self.assertEqual(utils.normaliza_codigo("00267500"), DIPIRONA)
        self.assertEqual(utils.normaliza_codigo(267500), DIPIRONA)
        for valor in (None, True, "", "12a", "２６７"):
            self.assertIsNone(utils.normaliza_codigo(valor))


class TestLinhasDaRelease(unittest.TestCase):
    def linhas(self, release):
        return utils.linhas_da_release(release, CATALOGO)

    def test_item_do_catalogo_entra_e_os_demais_ficam_de_fora(self):
        linhas, itens = self.linhas(processo(item("i1", DIPIRONA), item("i2", FORA_DO_CATALOGO)))
        self.assertEqual([l["item_id"] for l in linhas], ["i1"])
        self.assertEqual((linhas[0]["catmat_codigo"], linhas[0]["nome_pdm"]), (DIPIRONA, "DIPIRONA"))
        self.assertEqual(itens, 1)

    def test_codigo_numerico_tambem_e_achado_no_catalogo(self):
        linhas, _ = self.linhas(processo(item("i1", int(DIPIRONA))))
        self.assertEqual([l["catmat_codigo"] for l in linhas], [DIPIRONA])

    def test_o_codigo_vem_do_catalog_item_code_do_lote(self):
        so_no_lote, lote1 = item("i1", DIPIRONA)
        del so_no_lote["classification"]["id"]
        so_na_classificacao, lote2 = item("i2", DIPIRONA)
        del lote2["catalogItemCode"]
        linhas, _ = self.linhas(processo((so_no_lote, lote1), (so_na_classificacao, lote2)))
        self.assertEqual([l["item_id"] for l in linhas], ["i1"])

    def test_item_sem_codigo_ou_sem_lote_fica_de_fora_mesmo_com_ncm_de_medicamento(self):
        for release in (processo(item("i1", ncm="30049099")), processo(item("i1", FORA_DO_CATALOGO, ncm="30049099")),
                        processo(item("i1", DIPIRONA, com_lote=False))):
            with self.subTest(release=release["tender"]["items"]):
                self.assertEqual(self.linhas(release), ([], 0))

    def test_item_sem_adjudicacao_sai_em_uma_linha_com_o_award_vazio(self):
        linhas, _ = self.linhas(processo(item("i1", DIPIRONA)))
        self.assertEqual(len(linhas), 1)
        self.assertNotIn("award_id", linhas[0])

    def test_item_com_duas_adjudicacoes_sai_em_duas_linhas(self):
        awards = [award("1", "i1"), award("2", "i1", fornecedores=(("BR-CNPJ-55666777000188", "FARMA B"),)),
                  award("3", "outro-item")]
        linhas, itens = self.linhas(processo(item("i1", DIPIRONA), awards=awards))
        self.assertEqual(
            [(l["award_id"], l["fornecedor_documento"], l["fornecedor_nome"]) for l in linhas],
            [("1", "11222333000144", "FARMA A"), ("2", "55666777000188", "FARMA B")],
        )
        self.assertEqual(itens, 1)

    def test_award_com_dois_fornecedores_junta_os_dois_e_tira_o_prefixo_do_cpf(self):
        fornecedores = (("BR-CNPJ-11222333000144", "FARMA A"), ("BR-CPF-12345678900", "FULANO"))
        linhas, _ = self.linhas(processo(item("i1", DIPIRONA), awards=[award("1", "i1", fornecedores)]))
        self.assertEqual((linhas[0]["fornecedor_documento"], linhas[0]["fornecedor_nome"]),
                         ("11222333000144 | 12345678900", "FARMA A | FULANO"))

    def test_linha_completa_com_processo_comprador_item_e_adjudicacao(self):
        linhas, _ = self.linhas(processo(item("i1", DIPIRONA, ncm="30049099"), awards=[award("1", "i1")]))
        self.assertEqual(list(linhas[0]), utils.COLUNAS)
        self.assertEqual(linhas[0], {
            "ocid": "ocds-1", "tender_id": "92611905000012025", "objeto": "Aquisição de medicamentos",
            "comprador_cnpj": "00394700000108", "comprador_nome": "SES DF",
            "comprador_esfera": "Distrital", "comprador_poder": "Executivo",
            "unidade_codigo": "926119", "unidade_nome": "SES DF UNIDADE",
            "item_id": "i1", "catmat_codigo": DIPIRONA, "nome_pdm": "DIPIRONA",
            "descricao_item": "DIPIRONA SÓDICA 500 MG", "unidade_fornecimento": "COMPRIMIDO",
            "quantidade": 1000.0, "valor_unitario_estimado": 0.5, "ncm": "30049099", "situacao_item": "Homologado",
            "award_id": "1", "award_data": "2025-03-01T00:00:00Z",
            "fornecedor_documento": "11222333000144", "fornecedor_nome": "FARMA A",
            "quantidade_adjudicada": 600.0, "valor_unitario_adjudicado": 0.45, "situacao_adjudicacao": "Homologado",
        })


if __name__ == "__main__":
    unittest.main()
