"""Testes do run-coleta-arp.sh, sem acessar a rede.

Copiam o script para uma raiz temporária e apontam COLETOR_ARP_DIR para um
coletor falso, que registra os argumentos e grava os dois arquivos em
--pasta-saida. No Windows, usam o Bash do Git for Windows; sem Bash, os testes
são pulados.

Rodar da raiz do repositório:
    python -m unittest discover -s tasks/coleta-arp/tests -v
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]

# Recebe --ano ANO --pasta-saida PASTA, registra os argumentos e grava os dois ZIPs.
COLETOR_FALSO = """#!/usr/bin/env bash
echo "$*" > "$(dirname "$0")/argumentos.txt"
if [ -n "${FALHA_COLETOR:-}" ]; then echo "falha simulada" >&2; exit "$FALHA_COLETOR"; fi
mkdir -p "$4"
printf 'zip' > "$4/20261123_102915_atas_$2.csv.zip"
printf 'zip' > "$4/20261123_102915_atas_itens_$2.csv.zip"
echo "coletor falso: salvo"
"""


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
class TestRunColetaArp(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name) / "medicamentos-fdcc"
        script = self.raiz / "tasks" / "coleta-arp" / "src" / "run-coleta-arp.sh"
        script.parent.mkdir(parents=True)
        shutil.copy(TASK / "src" / "run-coleta-arp.sh", script)
        self.script = script
        self.coletor = Path(pasta.name) / "coletor-arp"
        wrapper = self.coletor / "src" / "coletores" / "run-coleta-arp.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text(COLETOR_FALSO, newline="\n")
        self.argumentos = wrapper.parent / "argumentos.txt"
        self.saidas = self.raiz / "tasks" / "coleta-arp" / "outputs"

    def roda(self, *argumentos, ambiente=None):
        env = {k: v for k, v in os.environ.items() if k != "COLETOR_ARP_DIR"}
        env.update(ambiente if ambiente is not None else {"COLETOR_ARP_DIR": self.coletor.as_posix()})
        return subprocess.run([BASH, self.script.as_posix(), *argumentos], env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_salva_os_dois_zips_na_pasta_do_ano_e_grava_log(self):
        processo = self.roda("--ano", "2025")
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertEqual(sorted(p.name for p in (self.saidas / "2025").iterdir()),
                         ["20261123_102915_atas_2025.csv.zip", "20261123_102915_atas_itens_2025.csv.zip"])
        self.assertEqual(self.argumentos.read_text().split(),
                         ["--ano", "2025", "--pasta-saida", "tasks/coleta-arp/outputs/2025"])
        logs = list((self.saidas / "LOGS").iterdir())
        self.assertEqual(len(logs), 1)
        self.assertRegex(logs[0].name, r"^run-coleta-arp-2025-\d{8}_\d{6}\.log$")
        log = logs[0].read_text(encoding="utf-8")
        self.assertIn("Commit do coletor:", log)
        self.assertIn("coletor falso: salvo", log)
        self.assertIn("código de saída 0", log)

    def test_aceita_ano_com_sinal_de_igual(self):
        processo = self.roda("--ano=2025")
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertTrue((self.saidas / "2025").is_dir())

    def test_le_caminho_relativo_do_env(self):
        (self.raiz / ".env").write_text("COLETOR_ARP_DIR=../coletor-arp\r\n")
        processo = self.roda("--ano", "2025", ambiente={})
        self.assertEqual(processo.returncode, 0, processo.stderr)

    def test_repassa_o_codigo_de_falha_do_coletor(self):
        processo = self.roda("--ano", "2030", ambiente={"COLETOR_ARP_DIR": self.coletor.as_posix(),
                                                         "FALHA_COLETOR": "2"})
        self.assertEqual(processo.returncode, 2)
        log = next((self.saidas / "LOGS").iterdir()).read_text(encoding="utf-8")
        self.assertIn("falha simulada", log)
        self.assertIn("código de saída 2", log)

    def test_recusa_argumentos_nao_aceitos_sem_chamar_o_coletor(self):
        for argumentos in (["--ano", "2025", "--pasta-saida", "x"], ["--ano", "2025", "--arquivo", "atas"],
                           ["--ano", "2025", "--mes", "07"]):
            with self.subTest(argumentos=argumentos):
                processo = self.roda(*argumentos)
                self.assertEqual(processo.returncode, 2)
                self.assertIn("não aceito", processo.stderr)
        self.assertFalse(self.argumentos.exists())

    def test_sem_coletor_configurado(self):
        processo = self.roda("--ano", "2025", ambiente={})
        self.assertEqual(processo.returncode, 2)
        self.assertIn("COLETOR_ARP_DIR", processo.stderr)

    def test_coletor_inexistente(self):
        processo = self.roda("--ano", "2025", ambiente={"COLETOR_ARP_DIR": "/nao/existe"})
        self.assertEqual(processo.returncode, 2)
        self.assertIn("coletor não encontrado", processo.stderr)


if __name__ == "__main__":
    unittest.main()
