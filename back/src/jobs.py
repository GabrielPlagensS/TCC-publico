"""
Execução, em segundo plano, das buscas pedidas pela interface web.

Uma busca = coletar posts no X -> classificar com os modelos de IA -> resultado.
A interface consulta o progresso periodicamente (polling).

Só uma busca roda por vez: existe um único Brave/aba de coleta.
"""

from __future__ import annotations

import logging
import os
import threading
import uuid
from privacidade import minimizar, reduzir
from dataclasses import dataclass, field
from typing import Callable

from classificador import MODELOS_PADRAO, modelos_ativos, validar_modelos
from consultas import consultas_para

log = logging.getLogger(__name__)

# Como a barra de progresso é dividida entre as etapas.
PESO_COLETA = 60.0
PESO_CLASSIFICACAO = 38.0   # os 2% restantes são o fechamento

MAX_RECENTES = 5            # últimos textos mostrados na tela de carregamento
MAX_BUSCAS_GUARDADAS = 20
TAMANHO_LOTE = 16

ATIVOS = ("pendente", "coletando", "classificando")

# Quanto esperar a pessoa entrar na conta do X (primeira vez neste perfil).
LOGIN_ESPERA_S = int(os.getenv("LOGIN_ESPERA_S", "300"))


class Cancelado(Exception):
    """A pessoa cancelou a busca."""


class Ocupado(Exception):
    """Já existe uma busca em andamento."""


@dataclass
class Busca:
    id: str
    quantidade: int                       # posts por consulta
    categorias: list[str] = field(default_factory=lambda: ['racismo'])
    modelos: list[str] = field(default_factory=lambda: list(MODELOS_PADRAO))
    status: str = "pendente"              # pendente|coletando|classificando|concluida|erro|cancelada
    etapa: str = "Na fila"
    progresso: float = 0.0                # 0 a 100
    coletados: int = 0
    recentes: list[str] = field(default_factory=list)
    posts: list[dict] = field(default_factory=list)
    erro: str | None = None
    cancelar: threading.Event = field(default_factory=threading.Event, repr=False)


# ============================================================
# IMPLEMENTAÇÕES PADRÃO (trocáveis nos testes)
# ============================================================

AoPost = Callable[[dict, int, int, int], None]   # (registro, i_consulta, n_consultas, k_na_consulta)


def coletar_no_x(
    categorias: list[str],
    quantidade: int,
    cancelar: threading.Event,
    ao_post: AoPost,
    ao_etapa: Callable[[str], None] = lambda texto: None,
) -> list[dict]:
    """Coleta com o NavegadorX nas consultas das categorias pedidas (mais as neutras).
    `ao_etapa` mostra mensagens na tela de carregamento (ex.: esperando o login)."""

    from navegador import NavegadorX   # só aqui: não exige o Playwright para importar

    consultas = consultas_para(categorias)
    registros: list[dict] = []

    with NavegadorX() as x:

        if not x.fazer_login(
            interativo=False,
            esperar_segundos=LOGIN_ESPERA_S,
            ao_esperar=ao_etapa,
            cancelar=cancelar,
        ):
            if cancelar.is_set():
                raise Cancelado()

            raise RuntimeError(
                "O login no X não foi confirmado. Entre na sua conta do X na aba do "
                "navegador que o programa abriu e tente de novo."
            )

        ao_etapa("Coletando posts...")

        for indice, consulta in enumerate(consultas):

            if cancelar.is_set():
                raise Cancelado()

            na_consulta = [0]

            def ao_coletar(post: dict, _i=indice, _c=consulta, _k=na_consulta) -> None:
                if cancelar.is_set():
                    raise Cancelado()
                _k[0] += 1
                ao_post(
                    {"frase_busca": _c.frase, "categoria_busca": _c.categoria, **post},
                    _i, len(consultas), _k[0],
                )

            posts = x.buscar(
                consulta.query,
                quantidade,
                idioma=consulta.idioma,
                termos_obrigatorios=consulta.termos,
                ao_coletar=ao_coletar,
            )

            registros.extend(
                {"frase_busca": consulta.frase, "categoria_busca": consulta.categoria, **p}
                for p in posts
            )

    return registros


def classificar_em_lotes(
    textos: list[str],
    cancelar: threading.Event,
    ao_progresso: Callable[[int, int], None],
    modelos: list[str] | None = None,
) -> list[dict]:
    """Classifica em lotes pequenos (com os `modelos` escolhidos) para a barra andar."""

    from classificador import classificar_lote

    saidas: list[dict] = []

    for inicio in range(0, len(textos), TAMANHO_LOTE):

        if cancelar.is_set():
            raise Cancelado()

        saidas.extend(classificar_lote(textos[inicio:inicio + TAMANHO_LOTE], modelos=modelos))
        ao_progresso(len(saidas), len(textos))

    return saidas


def salvar_csv(posts: list[dict]) -> None:
    from exportar import salvar_resultados

    salvar_resultados(posts, nome_base="resultados_interface")


def _sem_repetidos(registros: list[dict]) -> list[dict]:
    from rotular import sem_repetidos

    return sem_repetidos(registros)


# ============================================================
# GERENCIADOR
# ============================================================

class GerenciadorBuscas:

    def __init__(
        self,
        coletar=coletar_no_x,
        classificar=classificar_em_lotes,
        salvar=salvar_csv,
        remover_repetidos=_sem_repetidos,
    ):
        self._coletar = coletar
        self._classificar = classificar
        self._salvar = salvar
        self._remover_repetidos = remover_repetidos

        self._buscas: dict[str, Busca] = {}
        self._trava = threading.RLock()
        self._thread = None

    # --------------------------------------------------------
    # API usada pelos endpoints
    # --------------------------------------------------------

    def iniciar(
        self,
        quantidade: int,
        categorias: list[str] | None = None,
        modelos: list[str] | None = None,
    ) -> Busca:
        """`modelos` inválidos levantam ValueError (a API responde 422)."""

        escolhidos = validar_modelos(modelos) if modelos else modelos_ativos()

        with self._trava:

            if self.ocupado():
                raise Ocupado("Já existe uma busca em andamento.")

            busca = Busca(
                id=uuid.uuid4().hex,
                quantidade=quantidade,
                categorias=list(dict.fromkeys(categorias or ['racismo'])),
                modelos=escolhidos,
            )
            self._buscas[busca.id] = busca

            # guarda só as mais recentes
            while len(self._buscas) > MAX_BUSCAS_GUARDADAS:
                self._buscas.pop(next(iter(self._buscas)))

            self._thread = threading.Thread(target=self._executar, args=(busca,), daemon=True)
            self._thread.start()

        return busca

    def obter(self, busca_id: str) -> dict | None:
        """Cópia segura do estado atual (os posts só vão quando concluída)."""

        with self._trava:

            busca = self._buscas.get(busca_id)

            if busca is None:
                return None

            return {
                "id": busca.id,
                "categorias": list(busca.categorias),
                "modelos": list(busca.modelos),
                "status": busca.status,
                "etapa": busca.etapa,
                "progresso": round(busca.progresso, 1),
                "coletados": busca.coletados,
                "recentes": list(busca.recentes),
                "posts": list(busca.posts) if busca.status == "concluida" else [],
                "erro": busca.erro,
            }

    def encerrar_sessao(self):
        with self._trava:
            for busca in self._buscas.values():
                busca.cancelar.set()
            self._buscas.clear()

    def ocupado(self):
        with self._trava:
            return self._thread is not None and self._thread.is_alive()

    def cancelar(self, busca_id: str) -> bool:

        with self._trava:
            busca = self._buscas.get(busca_id)

            if busca is None:
                return False

            if busca.status in ATIVOS:
                busca.cancelar.set()

            return True

    # --------------------------------------------------------
    # Execução (roda numa thread)
    # --------------------------------------------------------

    def _atualizar(self, busca: Busca, **campos) -> None:
        with self._trava:
            for nome, valor in campos.items():
                setattr(busca, nome, valor)

    def _ao_post(self, busca: Busca, registro: dict, i: int, n: int, k: int) -> None:

        fracao = min(k / busca.quantidade, 1.0)

        with self._trava:
            busca.coletados += 1
            busca.recentes = (busca.recentes + [reduzir(registro["texto"])[:200]])[-MAX_RECENTES:]
            busca.progresso = PESO_COLETA * (i + fracao) / n
            busca.etapa = f"Coletando: {registro['frase_busca']} ({i + 1}/{n})"

    def _executar(self, busca: Busca) -> None:

        try:
            self._atualizar(
                busca,
                status="coletando",
                etapa="Conectando ao navegador e verificando o login no X...",
            )

            registros = self._coletar(
                busca.categorias,
                busca.quantidade,
                busca.cancelar,
                lambda r, i, n, k: self._ao_post(busca, r, i, n, k),
                lambda texto: self._atualizar(busca, etapa=texto),
            )

            registros = self._remover_repetidos(registros)

            if not registros:
                raise RuntimeError(
                    "Nenhum post foi coletado. O X pode ter limitado a busca "
                    "ou as consultas não retornaram resultados."
                )

            self._atualizar(
                busca,
                status="classificando",
                progresso=PESO_COLETA,
                etapa="Carregando os modelos de IA (na primeira vez pode demorar vários minutos)...",
            )

            def ao_progresso(feitos: int, total: int) -> None:
                self._atualizar(
                    busca,
                    progresso=PESO_COLETA + PESO_CLASSIFICACAO * feitos / total,
                    etapa=f"Classificando com os modelos de IA ({feitos}/{total})",
                )

            previsoes = self._classificar(
                [r["texto"] for r in registros], busca.cancelar, ao_progresso, busca.modelos
            )

            if busca.cancelar.is_set():
                raise Cancelado()

            posts = [
                {
                    "id": i,
                    **{k: v for k, v in registro.items() if k != "lang"},
                    **previsao,
                }
                for i, (registro, previsao) in enumerate(zip(registros, previsoes), start=1)
            ]

            try:
                self._salvar(posts)
            except Exception:
                log.error("Não foi possível salvar os resultados em disco.")

            self._atualizar(
                busca,
                posts=[dict(minimizar(p), url=None, post_id=None) for p in posts],
                status="concluida",
                etapa="Concluído",
                progresso=100.0,
            )

        except Cancelado:
            self._atualizar(busca, status="cancelada", etapa="Busca cancelada")

        except Exception as erro:
            log.error("Falha na busca (%s)", type(erro).__name__)
            self._atualizar(busca, status="erro", etapa="Falhou", erro="Falha na busca. Verifique o login no X, a conexão e os modelos.")
