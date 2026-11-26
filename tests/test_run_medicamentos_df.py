"""Testes do run-medicamentos-df.sh, o script da raiz que encadeia as tasks.

O script da coleta e o do mapeamento são trocados por versões falsas, que só
anotam a chamada num arquivo e saem com o código pedido. No Windows, usam o Bash do Git
for Windows; sem Bash, os testes são pulados.

Rodar da raiz do repositório:
    python -m unittest discover -s tests -v
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

# Anota "{nome} {argumentos}" em chamadas.txt e sai com o código da variável
# FALHA_{NOME}, ou, na coleta, com 1 se o ano for o de FALHA_COLETA_ANO.
SCRIPT_FALSO = """#!/usr/bin/env bash
echo "{nome} $*" >> chamadas.txt
if [ "{nome}" = "coleta" ] && [ "${{2:-}}" = "${{FALHA_COLETA_ANO:-}}" ]; then exit 1; fi
exit "${{{variavel}:-0}}"
"""

# O mapeamento é chamado pelo Python que o orquestrador escolhe.
MAPEAMENTO_FALSO = """import os, sys
with open("chamadas.txt", "a", encoding="utf-8") as arquivo:
    arquivo.write("mapeamento " + " ".join(sys.argv[1:]) + "\\n")
sys.exit(int(os.environ.get("FALHA_MAPEAMENTO", "0")))
"""

COLETA = "tasks/coleta-contratacoes/src/run-coleta-contratacoes.sh"
MAPEAMENTO = "tasks/mapeamento-ocds/src/mapeia_ocds.py"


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
class TestRunMedicamentosDf(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        shutil.copy(RAIZ / "run-medicamentos-df.sh", self.raiz)
        for caminho, texto in ((COLETA, SCRIPT_FALSO.format(nome="coleta", variavel="FALHA_COLETA")),
                               (MAPEAMENTO, MAPEAMENTO_FALSO)):
            destino = self.raiz / caminho
            destino.parent.mkdir(parents=True)
            destino.write_text(texto, encoding="utf-8")

    def roda(self, *argumentos, **ambiente_extra):
        # Roda de outra pasta, para provar que o script vai sozinho para a raiz.
        return subprocess.run(
            [BASH, str(self.raiz / "run-medicamentos-df.sh"), *argumentos],
            cwd=self.raiz / "tasks", env=os.environ | ambiente_extra,
            capture_output=True, text=True, encoding="utf-8",
        )

    def chamadas(self):
        arquivo = self.raiz / "chamadas.txt"
        return arquivo.read_text(encoding="utf-8").splitlines() if arquivo.exists() else []

    def test_roda_coleta_e_filtro_de_cada_ano(self):
        resultado = self.roda("--anos", "2026", "2025")
        self.assertEqual(resultado.returncode, 0, resultado.stdout + resultado.stderr)
        self.assertEqual(self.chamadas(), [
            "coleta --anos 2025",
            "mapeamento --ano 2025",
            "coleta --anos 2026",
            "mapeamento --ano 2026",
        ])
        self.assertIn("Ano 2025: coleta 0, mapeamento 0", resultado.stdout)
        self.assertIn("Ano 2026: coleta 0, mapeamento 0", resultado.stdout)

    def test_coleta_com_falha_pula_o_filtro_do_ano_e_os_demais_seguem(self):
        resultado = self.roda("--anos", "2025", "2026", FALHA_COLETA_ANO="2025")
        self.assertEqual(resultado.returncode, 1)
        self.assertEqual(self.chamadas(), [
            "coleta --anos 2025",
            "coleta --anos 2026",
            "mapeamento --ano 2026",
        ])
        self.assertIn("Ano 2025: coleta 1, mapeamento pulado", resultado.stdout)

    def test_codigo_final_e_o_maior_entre_os_passos(self):
        resultado = self.roda("--anos", "2025", FALHA_MAPEAMENTO="2")
        self.assertEqual(resultado.returncode, 2)
        self.assertIn("Ano 2025: coleta 0, mapeamento 2", resultado.stdout)

    def test_codigo_inesperado_do_mapeamento_vira_1(self):
        resultado = self.roda("--anos", "2025", FALHA_MAPEAMENTO="49")
        self.assertEqual(resultado.returncode, 1)
        self.assertIn("Ano 2025: coleta 0, mapeamento 1", resultado.stdout)

    def test_ano_invalido_sai_com_2_sem_rodar_nada(self):
        resultado = self.roda("--anos", "25")
        self.assertEqual(resultado.returncode, 2)
        self.assertEqual(self.chamadas(), [])

    def test_argumento_nao_aceito_sai_com_2(self):
        resultado = self.roda("--saida", "x")
        self.assertEqual(resultado.returncode, 2)
        self.assertEqual(self.chamadas(), [])


if __name__ == "__main__":
    unittest.main()
