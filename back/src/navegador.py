"""
Coleta de posts do X com um navegador controlado pelo Playwright.

Usa um perfil dedicado em ~/.monitor-x/perfil. O login é manual.
NAVEGADOR_EXE seleciona o navegador. NAVEGADOR_OCULTO=1 oculta a janela.

Uso:

    import logging
    from navegador import NavegadorX

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with NavegadorX() as x:
        if x.fazer_login():
            posts = x.buscar("termo de busca", quantidade=50)

Cada post devolvido é um dict com as chaves "texto", "url" e "post_id".
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Callable
from urllib.parse import quote

from consultas import contem_termo, normalizar
from playwright.sync_api import (
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeout,
    sync_playwright,
)

log = logging.getLogger(__name__)


# ============================================================
# CONFIGURAÇÕES
# ============================================================

PERFIL_DIR = Path.home() / ".monitor-x" / "perfil"
NAVEGADOR_EXE = os.getenv("NAVEGADOR_EXE") or None
NAVEGADOR_OCULTO = os.getenv("NAVEGADOR_OCULTO", "") == "1"
VIEWPORT = {"width": 1280, "height": 900}

URL_HOME = "https://x.com/home"
URL_BUSCA = "https://x.com/search?q={q}&src=typed_query&f=live"

# O X mudou o data-testid dos posts: usa qualquer <article> da timeline.
SELETOR_POST = "article"
SELETOR_HOME = 'a[href="/home"]'

TIMEOUT_NAVEGACAO_MS = 30_000
TIMEOUT_LOGIN_MS = 15_000
TIMEOUT_PRIMEIRO_POST_MS = 15_000

PAUSA_ROLAGEM_MS = 2_000
PAUSA_ENTRE_BUSCAS_MS = 8_000
PIXELS_POR_ROLAGEM = 3_000

# Quantas rolagens seguidas sem nenhum post novo até desistir.
PACIENCIA_ROLAGENS = 3

_REGEX_ID_POST = re.compile(r"/status/(\d+)")

# Roda dentro do navegador, uma única vez para todos os posts visíveis
# (muito mais rápido do que uma chamada ao navegador por post).
# Lê só o texto do post em si, sem nome de usuário, horário e métricas.
_JS_EXTRAIR_POSTS = """
posts => posts.map(post => {
    // tweetText é o padrão; div[lang] é o plano B se o X trocar o data-testid.
    const corpo = post.querySelector('[data-testid="tweetText"]')
        || post.querySelector('div[lang]');
    const link = post.querySelector('a[href*="/status/"] time')?.closest('a');
    return {
        texto: corpo ? corpo.innerText.trim() : "",
        lang: corpo ? corpo.getAttribute('lang') : null,
        url: link ? link.href : null,
    };
})
"""


def _candidatos_brave() -> list[Path]:
    if sys.platform == "win32":
        bases = [os.getenv(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        return [
            Path(b) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"
            for b in bases if b
        ]

    if sys.platform == "darwin":
        return [Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")]

    return [Path(p) for p in (shutil.which("brave-browser"), shutil.which("brave")) if p]


def achar_navegador() -> str | None:
    """Caminho do navegador a abrir: NAVEGADOR_EXE, ou o Brave se instalado.
    None = usar o Chromium do Playwright (precisa de `playwright install chromium`)."""

    if NAVEGADOR_EXE:
        if not Path(NAVEGADOR_EXE).exists():
            raise FileNotFoundError(f"NAVEGADOR_EXE não existe: {NAVEGADOR_EXE}")
        return NAVEGADOR_EXE

    return next((str(p) for p in _candidatos_brave() if p.exists()), None)


class NavegadorX:
    """Abre o navegador dedicado e coleta posts da busca do X."""

    def __init__(self):
        self.playwright = sync_playwright().start()
        try:
            self._abrir_proprio()
        except Exception:
            self.playwright.stop()
            raise

    def _abrir_proprio(self) -> None:
        """Modo padrão: abre o navegador com perfil dedicado, sem porta TCP."""

        executavel = achar_navegador()
        PERFIL_DIR.mkdir(parents=True, exist_ok=True)

        log.info(
            "Abrindo o navegador (%s) com o perfil %s ...",
            executavel or "Chromium do Playwright",
            PERFIL_DIR,
        )

        try:
            self.context = self.playwright.chromium.launch_persistent_context(
                user_data_dir=str(PERFIL_DIR),
                executable_path=executavel,
                headless=NAVEGADOR_OCULTO,
                viewport=VIEWPORT,
            )

        except PlaywrightError as erro:
            texto = str(erro)

            if "Executable doesn't exist" in texto:
                raise RuntimeError(
                    "Nenhum navegador encontrado. Instale o Brave, ou rode "
                    "`playwright install chromium`, ou defina NAVEGADOR_EXE."
                ) from erro

            if any(t in texto for t in ("ProcessSingleton", "already in use", "Target page, context or browser has been closed")):
                raise RuntimeError(
                    f"O perfil {PERFIL_DIR} já está em uso. Feche a janela do navegador "
                    "do monitor e tente de novo."
                ) from erro

            raise


        # O contexto já abre com uma aba em branco: reaproveita em vez de deixar sobrar.
        self.pagina = self.context.pages[0] if self.context.pages else self.context.new_page()

        log.info("Navegador aberto.")

    # --------------------------------------------------------
    # Ciclo de vida
    # --------------------------------------------------------

    def __enter__(self) -> "NavegadorX":
        return self

    def __exit__(self, *_excecao) -> bool:
        self.fechar()
        return False  # não engole exceções

    def fechar(self) -> None:
        acoes = [("fechar navegador", self.context.close)]
        acoes.append(("parar Playwright", self.playwright.stop))

        for descricao, acao in acoes:
            try:
                acao()
            except Exception as erro:
                log.debug("Ao %s: %s", descricao, erro)

    # --------------------------------------------------------
    # Login
    # --------------------------------------------------------

    def _logado(self, timeout_ms: int | None = None) -> bool:
        """Considera logado se o menu lateral (link /home) aparece."""

        try:
            self.pagina.locator(SELETOR_HOME).first.wait_for(
                state="attached",
                timeout=TIMEOUT_LOGIN_MS if timeout_ms is None else timeout_ms,
            )
            return True
        except PlaywrightTimeout:
            return False

    def _aguardar_login(
        self,
        segundos: int,
        ao_esperar: Callable[[str], None] | None,
        cancelar: threading.Event | None,
    ) -> bool:
        """Espera a pessoa entrar na conta, na própria janela, sem recarregar a página."""

        fim = time.monotonic() + segundos

        while (restante := int(fim - time.monotonic())) > 0:

            if cancelar is not None and cancelar.is_set():
                return False

            if ao_esperar:
                ao_esperar(
                    "Entre na sua conta do X na aba do navegador que o programa abriu. "
                    f"Aguardando o login ({restante // 60}:{restante % 60:02d})..."
                )

            if self._logado(timeout_ms=1500):
                log.info("Login confirmado.")
                return True

            self.pagina.wait_for_timeout(500)

        log.error("Tempo esgotado esperando o login.")
        return False

    def fazer_login(
        self,
        interativo: bool = True,
        esperar_segundos: int = 0,
        ao_esperar: Callable[[str], None] | None = None,
        cancelar: threading.Event | None = None,
    ) -> bool:
        """
        Confirma que o X está logado. Se não estiver:
          interativo        pede o login no terminal (input) e confere;
          esperar_segundos  (servidor) espera a pessoa entrar na janela, avisando
                            por `ao_esperar`; `cancelar` interrompe a espera;
          nenhum dos dois   devolve False.
        """

        log.info("Verificando login do X...")

        try:
            self.pagina.goto(
                URL_HOME,
                wait_until="domcontentloaded",
                timeout=TIMEOUT_NAVEGACAO_MS,
            )

            if self._logado():
                log.info("Login confirmado.")
                return True

            log.warning("Este navegador não está logado no X.")

            if interativo:
                input("Entre na sua conta do X na aba do navegador e pressione ENTER...")

                if self._logado():
                    log.info("Login confirmado.")
                    return True

                log.error("Login não confirmado.")
                return False

            if esperar_segundos > 0:
                return self._aguardar_login(esperar_segundos, ao_esperar, cancelar)

            return False

        except PlaywrightError as erro:
            log.error("Erro ao verificar login: %s", type(erro).__name__)
            return False

    # --------------------------------------------------------
    # Busca
    # --------------------------------------------------------

    def _ler_posts_visiveis(self) -> list[dict]:
        try:
            return self.pagina.locator(SELETOR_POST).evaluate_all(
                _JS_EXTRAIR_POSTS
            )
        except PlaywrightError as erro:
            log.warning("Erro ao ler posts: %s", type(erro).__name__)
            return []

    def _esperar_resultados(self, termo: str) -> str:
        """Espera a busca mostrar posts e diz o que a página exibe de fato.
        Devolve: "posts", "vazio", "erro" ou "timeout"."""

        marcas_erro = ("something went wrong", "algo deu errado", "rate limit",
                       "limite de", "try again", "tentar novamente", "unusual activity")
        marcas_vazio = ("no results for", "nenhum resultado", "sem resultados")

        fim = time.monotonic() + TIMEOUT_PRIMEIRO_POST_MS / 1000
        estado = "timeout"
        texto = ""

        while time.monotonic() < fim:
            try:
                if self.pagina.locator(SELETOR_POST).count() > 0:
                    return "posts"
                texto = self.pagina.locator("main").first.inner_text(timeout=2000).lower()
            except PlaywrightError:
                texto = ""

            if any(m in texto for m in marcas_erro):
                estado = "erro"
                break
            if any(m in texto for m in marcas_vazio):
                estado = "vazio"
                break

            self.pagina.wait_for_timeout(500)

        log.warning("Busca sem posts (%s).", estado)
        return estado

    def buscar(
        self,
        termo: str,
        quantidade: int = 20,
        max_rolagens: int = 15,
        idioma: str | None = "pt",
        termos_obrigatorios: tuple[str, ...] | list[str] | None = None,
        ao_coletar: Callable[[dict], None] | None = None,
    ) -> list[dict]:
        """
        Busca `termo` (pode ser uma consulta pronta de consultas.montar_query)
        nos posts recentes e rola a página até juntar `quantidade` posts,
        até acabar o conteúdo ou até `max_rolagens`.

        Filtros locais, aplicados além dos operadores da consulta:
          idioma               descarta posts que o X marca em outro idioma
          termos_obrigatorios  exige que ao menos um apareça no texto do post
                               (a busca do X também casa bio e @ do autor)
          ao_coletar           chamado a cada post aceito (progresso na interface);
                               pode levantar exceção para interromper a busca
        """

        log.info("Buscando: %s", termo)

        # Pausa entre buscas seguidas: o X limita buscas em rajada.
        if getattr(self, "_ja_buscou", False):
            self.pagina.wait_for_timeout(PAUSA_ENTRE_BUSCAS_MS)
        self._ja_buscou = True

        self.pagina.bring_to_front()

        estado = "timeout"
        for tentativa in (1, 2):
            try:
                self.pagina.goto(
                    URL_BUSCA.format(q=quote(termo)),
                    wait_until="domcontentloaded",
                    timeout=TIMEOUT_NAVEGACAO_MS,
                )
            except (PlaywrightTimeout, PlaywrightError) as erro:
                log.error("Erro ao abrir a busca: %s", type(erro).__name__)
                return []

            estado = self._esperar_resultados(termo)

            if estado == "posts":
                break

            if tentativa == 1:
                log.info("Tentando de novo em 20 s...")
                self.pagina.wait_for_timeout(20_000)

        if estado != "posts":
            return []

        resultados: list[dict] = []
        vistos: set[str] = set()
        textos_vistos: set[str] = set()
        descartados = {"idioma": 0, "sem_termo": 0, "texto_repetido": 0}
        rolagens_sem_novidade = 0

        # O X remove da página os posts que saem da tela, então é preciso
        # coletar a cada rolagem em vez de só no final.
        for rodada in range(1, max_rolagens + 1):

            lidos = self._ler_posts_visiveis()
            novos = 0

            for bruto in lidos:

                texto = bruto["texto"]

                if not texto:
                    continue

                # O link do post identifica melhor que o texto
                # (mesma frase postada por contas diferentes não é duplicada).
                chave = bruto["url"] or texto

                if chave in vistos:
                    continue

                vistos.add(chave)

                # "und" = o X não conseguiu detectar (posts curtos): mantém.
                lang = bruto.get("lang")
                if idioma and lang and lang not in (idioma, "und"):
                    descartados["idioma"] += 1
                    continue

                if termos_obrigatorios and not contem_termo(
                    texto, termos_obrigatorios
                ):
                    descartados["sem_termo"] += 1
                    continue

                # Bots e campanhas repetem a mesma frase em contas diferentes.
                chave_texto = normalizar(texto)
                if chave_texto in textos_vistos:
                    descartados["texto_repetido"] += 1
                    continue
                textos_vistos.add(chave_texto)

                correspondencia = _REGEX_ID_POST.search(bruto["url"] or "")

                resultados.append({
                    "texto": texto,
                    "url": bruto["url"],
                    "post_id": correspondencia.group(1) if correspondencia else None,
                    "lang": lang,
                })
                novos += 1

                log.info("Posts coletados: %d/%d", len(resultados), quantidade)

                if ao_coletar:
                    ao_coletar(resultados[-1])

                if len(resultados) >= quantidade:
                    break

            if len(resultados) >= quantidade:
                break

            if novos > 0:
                rolagens_sem_novidade = 0
            else:
                rolagens_sem_novidade += 1

            if rolagens_sem_novidade >= PACIENCIA_ROLAGENS:
                log.info("Fim do conteúdo disponível.")
                break

            log.debug("Rolagem %d/%d", rodada, max_rolagens)

            self.pagina.mouse.wheel(0, PIXELS_POR_ROLAGEM)
            self.pagina.wait_for_timeout(PAUSA_ROLAGEM_MS)

        if not resultados:
            log.warning(
                "Nenhum texto extraído para %r. "
                "Se havia posts na tela, o seletor do X pode ter mudado.",
                termo,
            )

        if any(descartados.values()):
            log.info(
                "Descartados: %d de outro idioma, %d sem o termo no texto, "
                "%d repetidos.",
                descartados["idioma"],
                descartados["sem_termo"],
                descartados["texto_repetido"],
            )

        log.info("Total coletado para %r: %d", termo, len(resultados))

        return resultados


# ============================================================
# TESTE RÁPIDO:  python navegador.py "termo" -n 10
# ============================================================

def limpar_cookies():
    """Limita a limpeza ao perfil fixo do monitor, sem excluir arquivos pessoais."""
    if not PERFIL_DIR.exists():
        return
    if PERFIL_DIR.resolve() != PERFIL_DIR.absolute():
        raise RuntimeError("Perfil redirecionado.")
    with sync_playwright() as driver:
        contexto = driver.chromium.launch_persistent_context(
            user_data_dir=str(PERFIL_DIR), executable_path=achar_navegador(),
            headless=True, timeout=15000,
        )
        try:
            contexto.clear_cookies()
            if contexto.cookies():
                raise RuntimeError("Há cookies restantes no perfil.")
        finally:
            contexto.close()


if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description="Testa a coleta no X.")
    parser.add_argument("termo")
    parser.add_argument("-n", "--quantidade", type=int, default=10)
    args = parser.parse_args()

    with NavegadorX() as x:
        if x.fazer_login():
            x.buscar(args.termo, args.quantidade)
