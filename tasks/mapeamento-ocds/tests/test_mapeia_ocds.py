"""Testes do comando do mapeamento (mapeia_ocds.py), com arquivos pequenos.

Rodar da raiz do repositório:
    python -m unittest discover -s tasks/mapeamento-ocds/tests -v
"""

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import mapeia_ocds  # noqa: E402
from test_utils import COLUNAS as COLUNAS_CONTRATO  # noqa: E402
from test_utils import DIPIRONA, FORA_DO_CATALOGO, ITEM, LINHA, award, grava_itens, item, processo  # noqa: E402


def release_uf(ocid, uf, *itens_e_lotes, esfera="Distrital"):
    """Um processo com medicamento (ou não, conforme os itens) e comprador na UF e na esfera dadas."""
    release = processo(*itens_e_lotes, ocid=ocid)
    for parte in release["parties"]:
        if parte["id"] == release["buyer"]["id"]:
            if uf is None:
                del parte["address"]
            else:
                parte["address"]["region"] = uf
            parte["details"]["classifications"][0]["description"] = esfera
    return release


def grava_jsonl(caminho, *releases):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in releases), encoding="utf-8")


class TestSeleciona(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.entrada = Path(tmp.name) / "contratacoes_2025.jsonl"

    def test_funil_df_e_medicamentos(self):
        grava_jsonl(
            self.entrada,
            release_uf("ocds-df-med", "DF", item("i1", DIPIRONA), item("i2", FORA_DO_CATALOGO)),
            release_uf("ocds-df-sem", "DF", item("i3", FORA_DO_CATALOGO)),
            release_uf("ocds-go-med", "GO", item("i4", DIPIRONA)),
            release_uf("ocds-sem-uf", None, item("i5", DIPIRONA)),
            release_uf("ocds-df-federal", "DF", item("i6", DIPIRONA), esfera="Federal"),
            release_uf("ocds-df-nsa", "DF", item("i7", DIPIRONA), item("i8", DIPIRONA), esfera="Não se Aplica"),
        )
        releases, tabela, funil = mapeia_ocds.seleciona(self.entrada, {DIPIRONA: "DIPIRONA"})
        self.assertEqual([r["ocid"] for r in releases], ["ocds-df-med"])
        self.assertEqual([l["item_id"] for l in tabela], ["i1"])
        self.assertEqual(funil, mapeia_ocds.Funil(processos=6, itens=8, processos_df=4, itens_df=6, sem_uf=1,
                                                  processos_distrital=2, itens_distrital=3,
                                                  processos_med=1, itens_med=1, linhas=1))

    def test_linha_invalida_ou_sem_estrutura_levanta_value_error_com_o_numero(self):
        for conteudo, numero in ((json.dumps(processo()) + "\n{quebrado\n", 2), ("\n[1, 2]\n", 2)):
            self.entrada.write_text(conteudo, encoding="utf-8")
            with self.subTest(conteudo=conteudo), self.assertRaises(ValueError) as erro:
                mapeia_ocds.seleciona(self.entrada, {DIPIRONA: "DIPIRONA"})
            self.assertIn(f"linha {numero}", str(erro.exception))


ITEM_DA_LICITACAO = "9261190500001202500001"  # tender.id da release de teste + item 00001


class TestMain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        for nome, caminho in (("CONTRATACOES", "contratacoes"), ("CATALOGO", "catmat.csv"),
                              ("CONTRATOS", "anual"), ("SAIDAS", "saidas")):
            contexto = patch.object(mapeia_ocds, nome, self.raiz / caminho)
            contexto.start()
            self.addCleanup(contexto.stop)

    def prepara(self, jsonl=True, catalogo=True, contratos=True, itens=True):
        if jsonl:
            pasta = self.raiz / "contratacoes" / "2025"
            # Um .jsonl antigo, que não deve ser lido, e o _df.jsonl de coletas antigas, que também não.
            grava_jsonl(pasta / "20261001_000000_contratacoes_2025.jsonl", release_uf("ocds-antigo", "DF", item("i9", DIPIRONA)))
            grava_jsonl(pasta / "20261104_164726_contratacoes_2025.jsonl",
                        self.com_vencedor(release_uf("ocds-1", "DF", item(ITEM_DA_LICITACAO, DIPIRONA))),
                        release_uf("ocds-2", "GO", item("i2", DIPIRONA)))
            grava_jsonl(pasta / "20261104_164726_contratacoes_2025_df.jsonl", release_uf("ocds-x", "DF", item("i8", DIPIRONA)))
        if catalogo:
            (self.raiz / "catmat.csv").write_text(f"codigo_item,nome_pdm\n{DIPIRONA},DIPIRONA\n", encoding="utf-8")
        if contratos:
            caminho = self.raiz / "anual" / "2026" / "20261116_165056_contratos_anual_2026.csv"
            caminho.parent.mkdir(parents=True)
            linha = {**LINHA, "unidade_compra": "926119", "licitacao_numero": "00001/2025",
                     "fonecedor_cnpj_cpf_idgener": "11.222.333/0001-44"}
            # A mesma chave, mas de uma empresa que não venceu: sai do pacote e fica no log.
            fora = {**linha, "id": "456015", "fonecedor_cnpj_cpf_idgener": "99.999.999/0001-99",
                    "fornecedor_nome": "OUTRA"}
            with caminho.open("w", encoding="utf-8", newline="") as arquivo:
                escritor = csv.DictWriter(arquivo, fieldnames=[*COLUNAS_CONTRATO, "fornecedor_nome"])
                escritor.writeheader()
                escritor.writerows([linha, fora])
        if itens:
            # Mais novo que o CSV de contratos, na mesma pasta: não pode ser tomado por ele.
            grava_itens(self.raiz / "anual" / "2026" / "20261124_105953_itens_anual_2026.csv",
                        [{**ITEM, "numero_item_compra": "00001"}])

    @staticmethod
    def com_vencedor(release):
        release["awards"] = [award("1", ITEM_DA_LICITACAO)]  # vencedor: CNPJ 11.222.333/0001-44
        return release

    def executa(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return mapeia_ocds.main(list(argv) or ["--ano", "2025"])

    def saidas(self):
        pasta = self.raiz / "saidas" / "2025"
        return sorted(pasta.iterdir()) if pasta.exists() else []

    def log(self):
        return next((self.raiz / "saidas" / "LOGS").iterdir()).read_text(encoding="utf-8")

    def test_grava_tabela_pacote_e_log_com_o_funil(self):
        self.prepara()
        self.assertEqual(self.executa(), 0)
        pacote, tabela = self.saidas()  # em ordem alfabética
        self.assertRegex(tabela.name, r"^\d{8}_\d{6}_itens_medicamentos_df_2025\.csv$")
        self.assertRegex(pacote.name, r"^\d{8}_\d{6}_contratacoes_contratos_medicamentos_df_2025\.json$")
        with tabela.open(encoding="utf-8", newline="") as arquivo:
            self.assertEqual([l["ocid"] for l in csv.DictReader(arquivo)], ["ocds-1"])
        gravado = json.loads(pacote.read_text(encoding="utf-8"))
        self.assertEqual(gravado["version"], "1.1")
        (release,) = gravado["releases"]
        self.assertEqual(release["ocid"], "ocds-1")
        self.assertEqual([c["id"] for c in release["contracts"]], ["456014"])
        self.assertEqual([i["id"] for i in release["contracts"][0]["items"]], ["9261190500001202500001"])
        log = self.log()
        self.assertIn("20261104_164726_contratacoes_2025.jsonl", log)
        self.assertIn("20261124_105953_itens_anual_2026.csv", log)
        self.assertIn("Brasil: 2 processos, 2 itens", log)
        self.assertIn("DF: 1 processos (50,0%), 1 itens (50,0%)", log)
        self.assertIn("Esfera Distrital: 1 processos (100,0% dos do DF), 1 itens (100,0%)", log)
        self.assertIn("Medicamentos: 1 processos", log)
        self.assertIn("Com contrato: 1 processos, 1 contratos", log)
        self.assertIn("Itens dos contratos: 1, em 1 contratos", log)
        self.assertIn("Contratos descartados: fornecedor fora dos vencedores 1, sem item de medicamento 0", log)
        self.assertIn("92611905000012025: Contrato 00038/2025 (id 456015), OUTRA: fornecedor fora dos vencedores",
                      log)
        self.assertIn("Código de saída: 0", log)

    def test_sem_csv_de_itens_grava_com_aviso(self):
        self.prepara(itens=False)
        self.assertEqual(self.executa(), 0)
        pacote, _ = self.saidas()
        (release,) = json.loads(pacote.read_text(encoding="utf-8"))["releases"]
        self.assertNotIn("items", release["contracts"][0])
        self.assertIn("Aviso: nenhum CSV de itens", self.log())

    def test_entrada_ausente_sai_com_2_sem_gravar(self):
        for faltando in ("jsonl", "catalogo", "contratos"):
            with self.subTest(faltando=faltando):
                self.setUp()
                self.prepara(**{faltando: False})
                self.assertEqual(self.executa(), 2)
                self.assertEqual(self.saidas(), [])
                self.assertIn("Código de saída: 2", self.log())

    def test_linha_invalida_sai_com_1_sem_gravar(self):
        self.prepara()
        (self.raiz / "contratacoes" / "2025" / "20261104_164726_contratacoes_2025.jsonl").write_text(
            "{quebrado\n", encoding="utf-8")
        self.assertEqual(self.executa(), 1)
        self.assertEqual(self.saidas(), [])
        self.assertIn("linha 1", self.log())

    def test_ano_invalido(self):
        with patch("sys.stderr"), self.assertRaises(SystemExit) as erro:
            mapeia_ocds.main(["--ano", "25"])
        self.assertEqual(erro.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
