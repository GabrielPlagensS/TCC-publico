"""
Montagem de consultas precisas para a busca do X e filtro local dos resultados.

Por que isto existe: a busca do X é aproximada. Um termo solto devolve
retweets, outros idiomas, notícias SOBRE racismo (em vez de posts racistas)
e posts em que o termo só aparece na bio ou no @ do autor. A precisão vem de:

  1. operadores na própria consulta (idioma, sem retweets, exclusões);
  2. conferir localmente se o termo aparece de fato no texto do post.

Uso:

    from consultas import CONSULTAS_RACISMO

    for c in CONSULTAS_RACISMO:
        posts = x.buscar(c.query, 50, idioma=c.idioma, termos_obrigatorios=c.termos)
        # c.frase  -> coluna "frase_busca"
        # c.categoria -> coluna "categoria_busca"
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


# ============================================================
# NORMALIZAÇÃO
# ============================================================

def normalizar(texto: str) -> str:
    """Minúscula, sem acento, sem pontuação repetida e espaços colapsados."""

    texto = unicodedata.normalize("NFKD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^\w\s@#]", " ", texto)

    return " ".join(texto.split())


def contem_termo(texto: str, termos: tuple[str, ...] | list[str]) -> bool:
    """
    True se algum termo aparece no texto como palavra/expressão inteira
    (ignorando acentos e maiúsculas). "preto" não casa com "pretexto".
    """

    alvo = normalizar(texto)

    return any(
        re.search(rf"(?<!\w){re.escape(normalizar(termo))}(?!\w)", alvo)
        for termo in termos
    )


# ============================================================
# CONSTRUÇÃO DA CONSULTA
# ============================================================

# Palavras de quem FALA SOBRE racismo (notícia, denúncia, campanha).
# Excluí-las tira o ruído "jornalístico" e deixa mais posts que SÃO racistas.
# Contrapartida: some também post racista que cite essas palavras.
# Se o seu recall cair demais, esvazie esta lista.
EXCLUSOES_META = (
    "racismo",
    "antirracista",
    "antirracismo",
    "denúncia",
    "denuncia",
    "crime",
    "injúria",
    "preso",
    "condenado",
    "STF",
    "campanha",
)

# Palavras de quem FALA SOBRE cada tema, por categoria buscada. As consultas
# neutras (negativos difíceis) não excluem nada: precisam poder citar o tema.
EXCLUSOES_POR_CATEGORIA = {
    "racismo": EXCLUSOES_META,
    "misoginia": (
        "misoginia", "machismo", "feminicídio", "feminicidio",
        "denúncia", "denuncia", "crime", "preso", "condenado", "campanha",
    ),
    "capacitismo": (
        "capacitismo", "inclusão", "inclusao", "acessibilidade",
        "denúncia", "denuncia", "crime", "campanha",
    ),
    "intolerância religiosa": (
        "intolerância religiosa", "intolerancia religiosa", "liberdade religiosa",
        "denúncia", "denuncia", "crime", "campanha",
    ),
}


def _aspas_se_preciso(termo: str) -> str:
    return f'"{termo}"' if " " in termo else termo


def montar_query(
    termos: tuple[str, ...] | list[str],
    *,
    idioma: str | None = "pt",
    excluir: tuple[str, ...] = EXCLUSOES_META,
    sem_retweets: bool = True,
    sem_respostas: bool = False,
    sem_links: bool = True,
    desde: str | None = None,      # "2026-01-01"
    ate: str | None = None,
) -> str:
    """
    Monta uma consulta do X.

    termos         qualquer um deles (OR). Frases com espaço viram "frase exata".
    sem_links      posts com link costumam ser notícia/propaganda, não opinião.
    sem_respostas  útil se quiser só posts "raiz"; por padrão mantém respostas,
                   onde boa parte do discurso de ódio acontece.
    """

    if not termos:
        raise ValueError("Informe ao menos um termo.")

    grupo = " OR ".join(_aspas_se_preciso(t) for t in termos)

    partes = [f"({grupo})" if len(termos) > 1 else grupo]

    if idioma:
        partes.append(f"lang:{idioma}")

    if sem_retweets:
        partes.append("-filter:nativeretweets")

    if sem_respostas:
        partes.append("-filter:replies")

    if sem_links:
        partes.append("-filter:links")

    if desde:
        partes.append(f"since:{desde}")

    if ate:
        partes.append(f"until:{ate}")

    partes.extend(f"-{_aspas_se_preciso(t)}" for t in excluir)

    return " ".join(partes)


@dataclass(frozen=True)
class Consulta:
    frase: str                       # rótulo curto -> coluna frase_busca
    categoria: str                   # -> coluna categoria_busca
    termos: tuple[str, ...]          # também usados no filtro local
    idioma: str = "pt"

    @property
    def query(self) -> str:
        return montar_query(
            self.termos,
            idioma=self.idioma,
            excluir=EXCLUSOES_POR_CATEGORIA.get(self.categoria, ()),
        )


# ============================================================
# CONSULTAS POR CATEGORIA — PONTO DE PARTIDA
# ============================================================
# Termos e expressões abaixo são EXEMPLOS de padrões documentados na
# literatura sobre discurso de ódio em português (generalização
# estereotipada, insultos, desqualificação). Revise e adapte ao recorte da
# sua pesquisa. Expressões entre aspas (frase exata) são bem mais precisas
# que palavras soltas, e termos ambíguos ("retardado") exigem revisão humana.

CONSULTAS_RACISMO = [
    Consulta(
        "generalização estereotipada",
        "racismo",
        ("os pretos são", "os negros são", "esses pretos", "esses negros"),
    ),
    Consulta(
        "referência à escravidão",
        "racismo",
        ("volta pra senzala", "voltem pra senzala", "voltar pra senzala"),
    ),
    Consulta(
        "insulto ao cabelo",
        "racismo",
        ("cabelo de bombril", "cabelo ruim", "cabelo pixaim"),
    ),
    Consulta(
        "cotas",
        "racismo",
        ("cotista incompetente", "cotistas incompetentes", "cota é esmola"),
    ),
]

CONSULTAS_MISOGINIA = [
    Consulta(
        "lugar de mulher",
        "misoginia",
        ("lugar de mulher é", "mulher no volante", "vai lavar louça"),
    ),
    Consulta(
        "desprezo e ofensa",
        "misoginia",
        ("mulher é burra", "mulheres são burras", "feminazi"),
    ),
    Consulta(
        "culpabilização",
        "misoginia",
        ("ela estava pedindo", "mulher que se veste assim"),
    ),
]

CONSULTAS_CAPACITISMO = [
    Consulta(
        "insulto com deficiência",
        "capacitismo",
        ("retardado", "aleijado", "mongoloide"),
    ),
    Consulta(
        "desqualificação",
        "capacitismo",
        ("deficiente não serve", "cadeirante atrapalha", "doente mental"),
    ),
]

CONSULTAS_INTOLERANCIA_RELIGIOSA = [
    Consulta(
        "religiões de matriz africana",
        "intolerância religiosa",
        ("macumbeiro", "coisa de macumba", "macumba do demônio"),
    ),
    Consulta(
        "ataque a fiéis",
        "intolerância religiosa",
        ("crentes fanáticos", "religião do demônio", "todo muçulmano é"),
    ),
]

CONSULTAS_POR_CATEGORIA = {
    "racismo": CONSULTAS_RACISMO,
    "misoginia": CONSULTAS_MISOGINIA,
    "capacitismo": CONSULTAS_CAPACITISMO,
    "intolerância religiosa": CONSULTAS_INTOLERANCIA_RELIGIOSA,
}

CATEGORIAS_BUSCA = tuple(CONSULTAS_POR_CATEGORIA)


# Exemplos NEGATIVOS. Sem eles o modelo treinado só vê ódio e passa a achar
# que tudo é ódio. Os "específicos" são negativos difíceis: citam o tema sem
# ser hostis (orgulho, inclusão, fé), e só entram quando a categoria é buscada.
CONSULTAS_NEUTRAS = [
    Consulta("cotidiano", "neutro", ("bom dia", "fim de semana", "almoço")),
    Consulta("esporte", "neutro", ("futebol", "campeonato", "rodada")),
]

CONSULTAS_NEUTRAS_ESPECIFICAS = {
    "racismo": [
        Consulta(
            "orgulho e cultura",
            "neutro",
            ("orgulho de ser negro", "cultura afro-brasileira", "consciência negra"),
        ),
    ],
    "misoginia": [
        Consulta(
            "mulheres em destaque",
            "neutro",
            ("mulheres cientistas", "mulheres na tecnologia", "dia da mulher"),
        ),
    ],
    "capacitismo": [
        Consulta(
            "inclusão e acessibilidade",
            "neutro",
            ("acessibilidade", "pessoas com deficiência", "paratleta"),
        ),
    ],
    "intolerância religiosa": [
        Consulta(
            "fé e diversidade",
            "neutro",
            ("missa de domingo", "culto de hoje", "festa de iemanjá"),
        ),
    ],
}


def consultas_para(categorias: list[str] | tuple[str, ...] = ("racismo",)) -> list[Consulta]:
    """
    Consultas das categorias pedidas, mais as neutras (controle e exemplos
    negativos): as gerais e as específicas de cada categoria escolhida.
    """

    unicas = list(dict.fromkeys(categorias))

    if not unicas:
        raise ValueError("Escolha ao menos uma categoria.")

    desconhecidas = [c for c in unicas if c not in CONSULTAS_POR_CATEGORIA]
    if desconhecidas:
        raise ValueError(
            f"Categorias desconhecidas: {desconhecidas}. Opções: {list(CATEGORIAS_BUSCA)}"
        )

    odio = [c for cat in unicas for c in CONSULTAS_POR_CATEGORIA[cat]]

    neutras = list(CONSULTAS_NEUTRAS) + [
        c for cat in unicas for c in CONSULTAS_NEUTRAS_ESPECIFICAS.get(cat, [])
    ]

    return odio + neutras
