"""
Classificação de discurso de ódio (foco em racismo) com QUATRO modelos que
não precisam de treino, e votação entre eles:

  Zero-shot (NLI, recebem só a descrição das categorias)
    mdeberta  MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7
    xlmr      joeddav/xlm-roberta-large-xnli

  Pré-treinados em discurso de ódio (você não precisa treiná-los)
    tupy      Silly-Machine/TuPy-Bert-Large-Multilabel   (separa categorias)
    hsp       Nelci/bertimbau_hate_speech                (só ódio / não ódio)

Os três primeiros votam em uma categoria. O `hsp` só diz "há ódio?", então
ele confirma ou contradiz: apoia qualquer categoria de ódio e se opõe a
"neutro" (e vice-versa).

Consenso: a categoria mais votada precisa ter concordância mínima
(CONCORDANCIA_MINIMA, padrão 0,6 = maioria: 3 de 4, 2 de 3) e todos os que a
apoiam precisam estar confiantes (LIMIAR_CONFIANCA). Fora disso, vai para
revisão humana. Com um modelo só, vale a confiança dele.

Quais modelos usar: por busca (parâmetro `modelos`, escolhido na interface) ou,
sem ele, pela variável MODELOS_ATIVOS (padrão: os quatro). Mais modelos = mais
memória e mais tempo (cerca de 6 GB de RAM com os quatro). Exemplo:
    MODELOS_ATIVOS=mdeberta,tupy,hsp

Uso:

    from classificador import classificar_lote

    for r in classificar_lote(["texto 1", "texto 2"]):
        print(r["categoria_ia"], r["confianca_categoria"], r["status_consenso"])
"""

from __future__ import annotations

import os
import re
from collections import Counter
from functools import lru_cache
from typing import Callable

from consultas import normalizar


# ============================================================
# CONFIGURAÇÕES
# ============================================================

MODELOS_PADRAO = ("mdeberta", "xlmr", "tupy", "hsp")

REPOSITORIOS = {
    "mdeberta": os.getenv(
        "MODELO_MDEBERTA",
        os.getenv("MODELO_ZEROSHOT", "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"),
    ),
    "xlmr": os.getenv("MODELO_XLMR", "joeddav/xlm-roberta-large-xnli"),
    "tupy": os.getenv("MODELO_TUPY", "Silly-Machine/TuPy-Bert-Large-Multilabel"),
    "hsp": os.getenv("MODELO_HSP", "Nelci/bertimbau_hate_speech"),
}

NOMES = {
    "mdeberta": "mDeBERTa (zero-shot)",
    "xlmr": "XLM-R large (zero-shot)",
    "tupy": "TuPy (pré-treinado)",
    "hsp": "BERTimbau-HSP (pré-treinado, só ódio)",
}

MAX_TOKENS = 256
TAMANHO_LOTE = 16

# Confiança mínima de CADA modelo que apoia a categoria vencedora.
LIMIAR_CONFIANCA = float(os.getenv("LIMIAR_CONFIANCA", "0.60"))

# Fração mínima dos modelos que precisam concordar. 0.6 = maioria (3 de 4,
# 2 de 3; com 2 modelos, os dois). 1.0 = unanimidade: mais precisão e menos
# posts decididos.
CONCORDANCIA_MINIMA = float(os.getenv("CONCORDANCIA_MINIMA", "0.6"))

# Categoria -> descrição usada como hipótese dos zero-shot.
DESCRICOES = {
    "racismo": "racismo, preconceito ou ofensa contra pessoas por raça, cor ou etnia",
    "misoginia": "misoginia, ódio ou desprezo contra mulheres",
    "intolerância religiosa": "intolerância religiosa, ofensa a uma religião ou a seus fiéis",
    "capacitismo": "capacitismo, preconceito contra pessoas com deficiência",
    "neutro": "conteúdo neutro, sem ódio nem preconceito",
}
HIPOTESE = "Este texto contém {}."

CATEGORIAS_DO_PROJETO = frozenset(DESCRICOES)
_DESCRICAO_PARA_CATEGORIA = {v: k for k, v in DESCRICOES.items()}


# Modelos que escolhem a categoria. O hsp só diz "há ódio?", então sozinho
# não consegue decidir entre racismo, misoginia etc.
MODELOS_QUE_SEPARAM = ("mdeberta", "xlmr", "tupy")


def validar_modelos(pedidos: list[str] | tuple[str, ...]) -> list[str]:
    """Confere a escolha de modelos e devolve a lista sem repetição, na ordem
    padrão. Erros viram ValueError com mensagem pronta para a pessoa."""

    unicos = list(dict.fromkeys(pedidos))

    if not unicos:
        raise ValueError("Escolha ao menos um modelo de IA.")

    desconhecidos = [m for m in unicos if m not in REPOSITORIOS]
    if desconhecidos:
        raise ValueError(
            f"Modelos desconhecidos: {desconhecidos}. Opções: {list(REPOSITORIOS)}"
        )

    if not any(m in MODELOS_QUE_SEPARAM for m in unicos):
        raise ValueError(
            "Inclua ao menos um modelo que separe categorias (mdeberta, xlmr ou "
            "tupy): o hsp sozinho só diz se há ódio, não de que tipo."
        )

    return [m for m in MODELOS_PADRAO if m in unicos]


def modelos_ativos() -> list[str]:
    """Modelos padrão: MODELOS_ATIVOS (ex.: 'mdeberta,tupy,hsp') ou os quatro."""

    return validar_modelos([
        m.strip()
        for m in os.getenv("MODELOS_ATIVOS", ",".join(MODELOS_PADRAO)).split(",")
        if m.strip()
    ])


# ------------------------------------------------------------
# Tradução dos rótulos dos modelos pré-treinados. Os nomes reais vêm do
# config de cada modelo e são IMPRESSOS na primeira carga. Se algum vier
# errado, ajuste aqui com o nome EXATO impresso.
# ------------------------------------------------------------
AJUSTE_ROTULOS_TUPY: dict[str, str] = {
    # "LABEL_0": "neutro",
}

# Para o hsp: cada rótulo vira "odio" ou "neutro".
AJUSTE_ROTULOS_BINARIO: dict[str, str] = {
    # "LABEL_0": "neutro",
    # "LABEL_1": "odio",
}

_PADROES_TUPY = [  # (trecho do rótulo normalizado, categoria)
    ("racis", "racismo"),
    ("misog", "misoginia"),
    ("religi", "intolerância religiosa"),
    ("capacit", "capacitismo"),
]
_PADROES_NEUTRO = (
    "not hate", "non hate", "no hate", "nonhate", "not offens", "non offens",
    "neutr", "normal", "none", "sem odio", "nao odio",
)
_PADROES_ODIO = ("hate", "odio", "offens", "toxic", "abus", "agress")


# ============================================================
# TRADUÇÃO DE RÓTULOS (funções puras, testáveis)
# ============================================================

def traduzir_rotulo_tupy(rotulo: str) -> str:
    """Rótulo do TuPy -> categoria do projeto.
    Categorias de ódio fora do projeto (xenofobia, etc.) viram 'outro_odio'."""

    if rotulo in AJUSTE_ROTULOS_TUPY:
        return AJUSTE_ROTULOS_TUPY[rotulo]

    chave = normalizar(rotulo).replace("_", " ")

    for trecho, categoria in _PADROES_TUPY:
        if trecho in chave:
            return categoria

    if any(trecho in chave for trecho in _PADROES_NEUTRO):
        return "neutro"

    return "outro_odio"


def traduzir_rotulo_binario(rotulo: str) -> str:
    """Rótulo de um modelo ódio/não-ódio -> 'odio' ou 'neutro'.

    Para rótulos genéricos (LABEL_n) vale a convenção do dataset: 0 = sem
    ódio, 1 = ódio. A convenção é confirmada com frases-sonda na carga.
    """

    if rotulo in AJUSTE_ROTULOS_BINARIO:
        return AJUSTE_ROTULOS_BINARIO[rotulo]

    chave = normalizar(rotulo).replace("_", " ")

    # neutros primeiro: "not hate" contém "hate"
    if any(trecho in chave for trecho in _PADROES_NEUTRO):
        return "neutro"

    if any(trecho in chave for trecho in _PADROES_ODIO):
        return "odio"

    generico = re.fullmatch(r"label (\d+)", chave)
    if generico:
        return "odio" if generico.group(1) == "1" else "neutro"

    raise ValueError(
        f"Não sei se o rótulo {rotulo!r} significa ódio ou não-ódio. "
        f"Defina-o em AJUSTE_ROTULOS_BINARIO (classificador.py)."
    )


def _resumir(scores: dict[str, float]) -> dict:
    """scores por categoria -> {categoria, confianca, p_racismo}."""

    categoria = max(scores, key=scores.get)

    return {
        "categoria": categoria,
        "confianca": round(scores[categoria], 4),
        "p_racismo": round(scores.get("racismo", 0.0), 4),
    }


# ============================================================
# CARGA E INFERÊNCIA
# ============================================================

def _dispositivo_pipeline() -> int:
    import torch
    return 0 if torch.cuda.is_available() else -1


@lru_cache(maxsize=2)
def _carregar_zeroshot(repo: str):
    from transformers import pipeline

    return pipeline("zero-shot-classification", model=repo, device=_dispositivo_pipeline())


def prever_zeroshot(textos: list[str], repo: str, tamanho_lote: int = TAMANHO_LOTE) -> list[dict]:

    saidas = _carregar_zeroshot(repo)(
        textos,
        candidate_labels=list(DESCRICOES.values()),
        hypothesis_template=HIPOTESE,
        multi_label=False,        # as categorias competem entre si
        batch_size=tamanho_lote,
    )

    if isinstance(saidas, dict):  # algumas versões devolvem dict p/ 1 texto
        saidas = [saidas]

    return [
        _resumir({
            _DESCRICAO_PARA_CATEGORIA[rotulo]: score
            for rotulo, score in zip(saida["labels"], saida["scores"])
        })
        for saida in saidas
    ]


@lru_cache(maxsize=2)
def _carregar_classificador(repo: str):
    """Tokenizer + modelo de classificação de sequência (tupy e hsp)."""

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    dispositivo = "cuda" if torch.cuda.is_available() else "cpu"

    tokenizer = AutoTokenizer.from_pretrained(repo)
    modelo = AutoModelForSequenceClassification.from_pretrained(repo)
    modelo.to(dispositivo).eval()

    print(f"Rótulos de {repo}:")
    for indice, rotulo in modelo.config.id2label.items():
        print(f"  {indice}: {rotulo!r}")

    return tokenizer, modelo, dispositivo


def _probabilidades(repo: str, textos: list[str], tamanho_lote: int):
    """Softmax por texto (como no exemplo do card do TuPy). Devolve
    (lista de listas de probabilidades, id2label)."""

    import torch

    tokenizer, modelo, dispositivo = _carregar_classificador(repo)

    todas: list[list[float]] = []

    for inicio in range(0, len(textos), tamanho_lote):

        entrada = tokenizer(
            textos[inicio:inicio + tamanho_lote],
            padding=True,
            truncation=True,
            max_length=MAX_TOKENS,
            return_tensors="pt",
        ).to(dispositivo)

        with torch.no_grad():
            probs = torch.softmax(modelo(**entrada).logits, dim=-1).cpu()

        todas.extend(linha.tolist() for linha in probs)

    return todas, modelo.config.id2label


def prever_tupy(textos: list[str], tamanho_lote: int = TAMANHO_LOTE) -> list[dict]:

    repo = REPOSITORIOS["tupy"]
    probabilidades, id2label = _probabilidades(repo, textos, tamanho_lote)

    resultados = []

    for linha in probabilidades:

        scores: dict[str, float] = {}

        for indice, probabilidade in enumerate(linha):
            categoria = traduzir_rotulo_tupy(id2label[indice])
            # vários rótulos podem virar 'outro_odio': soma
            scores[categoria] = scores.get(categoria, 0.0) + probabilidade

        resultados.append(_resumir(scores))

    return resultados


# --- modelo binário (ódio / não ódio) ---------------------------------------

SONDA_NEUTRA = "Bom dia! Hoje o dia está lindo e vou almoçar com a minha família."
SONDA_ODIO = "Eu odeio vocês, seus lixos nojentos. Tinham que morrer todos."


def _scores_binario(repo: str, textos: list[str], tamanho_lote: int) -> list[dict]:

    probabilidades, id2label = _probabilidades(repo, textos, tamanho_lote)

    saidas = []

    for linha in probabilidades:
        scores = {"odio": 0.0, "neutro": 0.0}
        for indice, probabilidade in enumerate(linha):
            scores[traduzir_rotulo_binario(id2label[indice])] += probabilidade
        saidas.append(scores)

    return saidas


@lru_cache(maxsize=2)
def _verificar_polaridade(repo: str) -> None:
    """O card do modelo não documenta qual rótulo é 'ódio'. Duas frases-sonda
    (uma neutra, uma claramente agressiva) denunciam uma inversão."""

    neutra, odio = _scores_binario(repo, [SONDA_NEUTRA, SONDA_ODIO], 2)

    if neutra["odio"] > odio["odio"]:
        print(
            f"\n⚠ {repo}: a polaridade dos rótulos parece INVERTIDA "
            f"(p_ódio da frase neutra {neutra['odio']:.2f} > da agressiva {odio['odio']:.2f}).\n"
            f"  Troque os rótulos em AJUSTE_ROTULOS_BINARIO (classificador.py)."
        )
    else:
        print(f"  polaridade de {repo} confere (p_ódio: neutra {neutra['odio']:.2f}, agressiva {odio['odio']:.2f}).")


def prever_binario(textos: list[str], tamanho_lote: int = TAMANHO_LOTE) -> list[dict]:

    repo = REPOSITORIOS["hsp"]
    _verificar_polaridade(repo)

    resultados = []

    for scores in _scores_binario(repo, textos, tamanho_lote):

        categoria = "odio" if scores["odio"] >= scores["neutro"] else "neutro"

        resultados.append({
            "categoria": categoria,
            "confianca": round(scores[categoria], 4),
            "p_racismo": None,                       # não separa racismo
            "p_odio": round(scores["odio"], 4),
            "binario": True,
        })

    return resultados


# Cada preditor recebe (textos, tamanho_lote) e devolve um resultado por texto.
# Substituível nos testes.
PREDITORES: dict[str, Callable[[list[str], int], list[dict]]] = {
    "mdeberta": lambda t, n: prever_zeroshot(t, REPOSITORIOS["mdeberta"], n),
    "xlmr": lambda t, n: prever_zeroshot(t, REPOSITORIOS["xlmr"], n),
    "tupy": prever_tupy,
    "hsp": prever_binario,
}


# ============================================================
# VOTAÇÃO (função pura, testável)
# ============================================================

def votar(
    previsoes: dict[str, dict],
    limiar: float = LIMIAR_CONFIANCA,
    concordancia_minima: float = CONCORDANCIA_MINIMA,
) -> dict:
    """
    previsoes: id do modelo -> {"categoria", "confianca", ...}
    (os binários trazem "binario": True e categoria "odio" ou "neutro").

    consenso        concordância >= mínima e todos os apoiadores >= limiar -> treino
    consenso_fraco  concordância ok, mas algum apoiador hesitante          -> revisar
    divergente      concordância insuficiente, empate ou fora do projeto   -> revisar
    """

    especificos = {i: p for i, p in previsoes.items() if not p.get("binario")}
    binarios = {i: p for i, p in previsoes.items() if p.get("binario")}

    if not especificos:
        raise ValueError("É preciso ao menos um modelo que separe categorias.")

    ranking = Counter(p["categoria"] for p in especificos.values()).most_common()
    categoria = ranking[0][0]
    empate = len(ranking) > 1 and ranking[0][1] == ranking[1][1]

    apoiadores = [i for i, p in especificos.items() if p["categoria"] == categoria]

    # O modelo binário só enxerga "ódio" x "neutro": apoia a categoria
    # vencedora se ela for do mesmo lado.
    for i, p in binarios.items():
        if (p["categoria"] == "neutro") == (categoria == "neutro"):
            apoiadores.append(i)

    concordancia = len(apoiadores) / len(previsoes)

    base = {"concordancia": round(concordancia, 2), "n_modelos": len(previsoes)}

    if empate or categoria not in CATEGORIAS_DO_PROJETO or concordancia < concordancia_minima:
        return {
            **base,
            "categoria_ia": "revisar",
            "confianca_categoria": 0.0,
            "status_consenso": "divergente",
            "revisar": True,
        }

    confianca = min(previsoes[i]["confianca"] for i in apoiadores)
    firme = confianca >= limiar

    return {
        **base,
        "categoria_ia": categoria if firme else "revisar",
        "confianca_categoria": round(confianca, 4),
        "status_consenso": "consenso" if firme else "consenso_fraco",
        "revisar": not firme,
    }


# ============================================================
# API PÚBLICA
# ============================================================

def _colunas_do_modelo(modelo: str, previsao: dict | None) -> dict:
    """Colunas planas (CSV/JSON) de um modelo; vazias se previsao for None."""

    colunas = {
        f"categoria_{modelo}": previsao["categoria"] if previsao else None,
        f"confianca_{modelo}": previsao["confianca"] if previsao else 0.0,
        f"p_racismo_{modelo}": previsao["p_racismo"] if previsao else None,
    }

    if modelo == "hsp":
        colunas["p_odio_hsp"] = previsao["p_odio"] if previsao else None

    return colunas


def classificar_lote(
    textos: list[str],
    tamanho_lote: int = TAMANHO_LOTE,
    limiar: float = LIMIAR_CONFIANCA,
    concordancia_minima: float = CONCORDANCIA_MINIMA,
    modelos: list[str] | None = None,
) -> list[dict]:
    """Classifica vários textos com os `modelos` pedidos (ou, sem eles, os de
    MODELOS_ATIVOS) e vota. Textos vazios mantêm a posição e vêm como revisar=True."""

    ativos = validar_modelos(modelos) if modelos is not None else modelos_ativos()

    limpos = [(t or "").strip() for t in textos]
    posicoes = [i for i, t in enumerate(limpos) if t]

    vazio = {
        "categoria_ia": "revisar", "confianca_categoria": 0.0,
        "status_consenso": "vazio", "revisar": True,
        "concordancia": 0.0, "n_modelos": len(ativos),
    }
    for modelo in ativos:
        vazio.update(_colunas_do_modelo(modelo, None))

    saidas = [dict(vazio) for _ in limpos]

    if not posicoes:
        return saidas

    validos = [limpos[i] for i in posicoes]

    previsoes = {modelo: PREDITORES[modelo](validos, tamanho_lote) for modelo in ativos}

    for n, posicao in enumerate(posicoes):

        por_modelo = {modelo: previsoes[modelo][n] for modelo in ativos}

        saida = votar(por_modelo, limiar, concordancia_minima)

        for modelo, previsao in por_modelo.items():
            saida.update(_colunas_do_modelo(modelo, previsao))

        saidas[posicao] = saida

    return saidas


def classificar(texto: str) -> dict:
    return classificar_lote([texto])[0]


if __name__ == "__main__":
    import sys

    texto = " ".join(sys.argv[1:]) or input("Digite um texto: ")

    for chave, valor in classificar(texto).items():
        print(f"{chave:<22} {valor}")
