"""Testes do run-coleta-contratacoes.sh, sem acessar a rede.

Copiam o script para uma raiz temporária, com um coletor falso (via
COLETOR_CONTRATACOES_DIR) que grava um .gz pequeno. No Windows, usam o Bash do
Git for Windows; sem Bash, os testes são pulados.

Rodar da raiz do repositório:
    python -m unittest discover -s tasks/coleta-contratacoes/tests -v
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]

COLETOR_FALSO = """#!/usr/bin/env bash
# Recebe --ano ANO --saida ARQUIVO e grava o fixture compactado em ARQUIVO.
if [ -n "${FALHA_COLETOR:-}" ]; then echo "falha simulada" >&2; exit "$FALHA_COLETOR"; fi
mkdir -p "$(dirname "$4")"
gzip -c "$(dirname "$0")/../../../fixture.jsonl" > "$4"
"""

FIXTURE = '{"ocid": "ocds-df"}\n{"ocid": "ocds-go"}\n'


def acha_bash():
    if os.name != "nt":
        return shutil.which("bash")
    # No Windows, o bash do PATH pode ser o do WSL; usa o do Git for Windows.
    git = shutil.which("git")
    if git:
        for pasta in Path(git).resolve().parents:
            candidato = pasta / "bin" / "bash.exe"
            if candidato.is_file():
                return str(candidato)
    return None


BASH = acha_bash()


@unittest.skipUnless(BASH, "Bash não encontrado")
class TestRunColeta(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)

        src = self.raiz / "tasks" / "coleta-contratacoes" / "src"
        src.mkdir(parents=True)
        shutil.copy(TASK / "src" / "run-coleta-contratacoes.sh", src)

        coletor = self.raiz / "coletor-falso"
        (coletor / "src" / "ETL" / "coletores").mkdir(parents=True)
        (coletor / "src" / "ETL" / "coletores" / "run-coleta-contratacoes.sh").write_bytes(COLETOR_FALSO.encode())
        (coletor / "fixture.jsonl").write_bytes(FIXTURE.encode())

    def roda(self, *anos, **ambiente_extra):
        ambiente = os.environ | {"COLETOR_CONTRATACOES_DIR": "coletor-falso"} | ambiente_extra
        return subprocess.run(
            [BASH, "tasks/coleta-contratacoes/src/run-coleta-contratacoes.sh", "--anos", *(anos or ("2026",))],
            cwd=self.raiz, env=ambiente, capture_output=True, text=True, encoding="utf-8",
        )

    def arquivos(self, padrao, ano="2026"):
        return sorted((self.raiz / "tasks" / "coleta-contratacoes" / "outputs" / ano).glob(padrao))

    def test_baixa_e_descompacta_sem_filtrar(self):
        resultado = self.roda()
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        self.assertEqual(len(self.arquivos("*_2026.jsonl.gz")), 1)
        (jsonl,) = self.arquivos("*_2026.jsonl")
        self.assertEqual(jsonl.read_text(encoding="utf-8"), FIXTURE)
        self.assertEqual(self.arquivos("*_df.*"), [])
        self.assertIn("Ano 2026: código 0", resultado.stdout)
        log = next((self.raiz / "tasks" / "coleta-contratacoes" / "outputs" / "LOGS").iterdir())
        self.assertIn("código de saída 0", log.read_text(encoding="utf-8"))

    def test_falha_no_coletor_nao_descompacta(self):
        resultado = self.roda(FALHA_COLETOR="2")
        self.assertEqual(resultado.returncode, 2)
        self.assertEqual(self.arquivos("*.jsonl"), [])
        self.assertIn("Ano 2026: código 2", resultado.stdout)

    def test_ano_invalido_sai_com_2(self):
        resultado = self.roda("26")
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("ano inválido", resultado.stderr)


if __name__ == "__main__":
    unittest.main()
