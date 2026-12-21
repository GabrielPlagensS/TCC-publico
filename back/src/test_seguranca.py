import tempfile
import unittest
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from exportar import salvar_resultados
from privacidade import proteger, restaurar, reduzir
from revisao import preparar_teste


class Seguranca(unittest.TestCase):
    def test_expiracao_nao_renovada_por_consulta(self):
        from sessao import Sessao
        from jobs import Busca, GerenciadorBuscas

        tempo = [0]
        jobs = GerenciadorBuscas()
        busca = Busca("teste", 5)
        jobs._buscas[busca.id] = busca
        sessao = Sessao(jobs.encerrar_sessao, lambda: tempo[0])
        token, _ = sessao.entrar("Bearer " + sessao.chave)
        self.assertFalse(sessao.validar("Bearer " + sessao.chave))
        tempo[0] = 1799
        self.assertTrue(sessao.validar("Bearer " + token))
        tempo[0] = 1800
        self.assertFalse(sessao.validar("Bearer " + token))
        self.assertTrue(busca.cancelar.is_set())
        self.assertIsNone(jobs.obter(busca.id))

    def test_atividade_logout_e_troca(self):
        from sessao import Sessao

        tempo = [0]
        sessao = Sessao(lambda: None, lambda: tempo[0])
        primeiro, _ = sessao.entrar("Bearer " + sessao.chave)
        tempo[0] = 1700
        self.assertTrue(sessao.validar("Bearer " + primeiro, atividade=True))
        tempo[0] = 1801
        self.assertTrue(sessao.validar("Bearer " + primeiro))
        segundo, _ = sessao.entrar("Bearer " + sessao.chave)
        self.assertFalse(sessao.validar("Bearer " + primeiro))
        sessao.sair()
        self.assertFalse(sessao.validar("Bearer " + segundo))

    def test_bloqueio(self):
        from sessao import Sessao

        tempo = [0]
        sessao = Sessao(lambda: None, lambda: tempo[0])
        for _ in range(4):
            self.assertEqual(sessao.entrar("inválida"), (None, 0))
        self.assertEqual(sessao.entrar("inválida"), (None, 60))
        tempo[0] = 59
        self.assertEqual(sessao.entrar("Bearer " + sessao.chave), (None, 1))
        tempo[0] = 60
        self.assertTrue(sessao.entrar("Bearer " + sessao.chave)[0])

    def test_cookies_perfil_dedicado(self):
        import sys
        from unittest.mock import MagicMock, patch
        from importlib import import_module

        api = MagicMock()
        driver = api.sync_playwright.return_value.__enter__.return_value
        abrir = driver.chromium.launch_persistent_context
        contexto = abrir.return_value
        contexto.cookies.return_value = []
        with patch.dict(sys.modules, {"playwright.sync_api": api}):
            nav = import_module("navegador")
            with tempfile.TemporaryDirectory() as pasta, patch.object(nav, "PERFIL_DIR", Path(pasta)), \
                    patch.object(nav, "achar_navegador", return_value=None), \
                    patch.object(nav, "sync_playwright", api.sync_playwright):
                nav.limpar_cookies()
                self.assertEqual(abrir.call_args.kwargs["user_data_dir"], pasta)
                contexto.clear_cookies.assert_called_once()
                contexto.close.assert_called_once()
                contexto.cookies.return_value = [{"name": "teste"}]
                with self.assertRaises(RuntimeError):
                    nav.limpar_cookies()
                self.assertEqual(contexto.close.call_count, 2)

    def test_erro_interno(self):
        from jobs import Busca, GerenciadorBuscas

        def falhar(*args):
            raise RuntimeError("dado privado")

        busca = Busca("teste", 5)
        with self.assertLogs("jobs", level="ERROR") as logs:
            GerenciadorBuscas(coletar=falhar)._executar(busca)
        self.assertEqual(busca.status, "erro")
        self.assertNotIn("dado privado", busca.erro + str(logs.output))

    def test_planilhas(self):
        with tempfile.TemporaryDirectory() as pasta:
            dados = [{"texto": "=1+1", "url": "https://x.com/a", "post_id": "123"}]
            salvar_resultados(dados, pasta=pasta)
            csv = pd.read_csv(Path(pasta) / "resultados.csv")
            self.assertEqual(csv.columns.tolist(), ["texto"])
            self.assertEqual(csv.iloc[0, 0], "'=1+1")
            livro = load_workbook(Path(pasta) / "resultados.xlsx")
            self.assertEqual(livro.active["A2"].data_type, "s")
            livro.close()

    def test_formulas(self):
        for texto in ["+1", "-1", "@a", " =1", "\n=1", "\ttexto", "＝1"]:
            self.assertTrue(proteger(texto).startswith("'"))
            self.assertEqual(restaurar(proteger(texto)), texto)

    def test_contatos(self):
        for contato in ["@pessoa", "a@example.org", "https://x.com/a", "11999990000"]:
            self.assertEqual(reduzir(contato), "[oculto]")

    def test_revisao(self):
        with tempfile.TemporaryDirectory() as pasta:
            partes = [pd.DataFrame({"texto": [t], "label": [0]})
                      for t in ["Exemplo A", "Exemplo B", "Exemplo C"]]
            args = (*partes, Path(pasta), {"neutro": 1})
            with self.assertRaises(ValueError):
                preparar_teste(*args)
            arquivo = Path(pasta) / "revisao_teste.csv"
            revisao = pd.read_csv(arquivo)
            self.assertEqual(list(revisao), ["texto", "categoria"])
            revisao["categoria"] = "neutro"
            revisao.to_csv(arquivo, index=False)
            self.assertEqual(preparar_teste(*args).label.tolist(), [1])
            partes[2]["texto"] = "exemplo A! @nome"
            with self.assertRaisesRegex(ValueError, "repetidos"):
                preparar_teste(*args)


if __name__ == "__main__":
    unittest.main()
