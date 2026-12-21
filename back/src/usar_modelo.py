"""
Classificação de textos com o BERTimbau treinado.

Uso como biblioteca:

    from usar_modelo import classificar, classificar_lote

    classificar("texto")                 -> {"categoria": ..., "confianca": ...}
    classificar_lote(["a", "b", "c"])    -> [{...}, {...}, {...}]

Uso na linha de comando:

    python usar_modelo.py "texto a classificar"
    python usar_modelo.py                # pergunta o texto
"""

from __future__ import annotations

import json
import os
import sys
from functools import lru_cache
from pathlib import Path


PASTA_MODELO = os.getenv("MODELO_BERTIMBAU", "modelo_treinado")

# gerado por limpar_dataset.py; traduz "LABEL_0" -> "racismo", etc.
ARQUIVO_MAPA_ROTULOS = Path(
    os.getenv("MAPA_ROTULOS", "data/preparado/mapa_rotulos.json")
)

MAX_TOKENS = 512     # limite do BERT
TAMANHO_LOTE = 16

RESULTADO_VAZIO = {"categoria": None, "confianca": 0.0}


@lru_cache(maxsize=1)
def _carregar_classificador():
    """Carrega o modelo na primeira chamada (e não ao importar o módulo)."""

    # Importa aqui para que importar este arquivo seja instantâneo.
    import torch
    from transformers import pipeline

    return pipeline(
        "text-classification",
        model=PASTA_MODELO,
        tokenizer=PASTA_MODELO,
        device=0 if torch.cuda.is_available() else -1,
    )


@lru_cache(maxsize=1)
def _carregar_mapa_rotulos() -> dict[str, str]:

    if not ARQUIVO_MAPA_ROTULOS.exists():
        return {}

    with open(ARQUIVO_MAPA_ROTULOS, encoding="utf-8") as arquivo:
        return json.load(arquivo).get("id_para_categoria", {})


def _nome_do_rotulo(rotulo: str) -> str:
    """'LABEL_2' -> nome da categoria, se o mapa existir."""

    if rotulo.startswith("LABEL_"):
        return _carregar_mapa_rotulos().get(rotulo.removeprefix("LABEL_"), rotulo)

    return rotulo


def classificar_lote(
    textos: list[str],
    tamanho_lote: int = TAMANHO_LOTE,
) -> list[dict]:
    """
    Classifica vários textos de uma vez (bem mais rápido que um por um).
    Textos vazios devolvem RESULTADO_VAZIO, mantendo a posição.
    """

    limpos = [(texto or "").strip() for texto in textos]

    posicoes = [i for i, texto in enumerate(limpos) if texto]

    saidas = [dict(RESULTADO_VAZIO) for _ in limpos]

    if not posicoes:
        return saidas

    previsoes = _carregar_classificador()(
        [limpos[i] for i in posicoes],
        batch_size=tamanho_lote,
        truncation=True,
        max_length=MAX_TOKENS,
    )

    for posicao, previsao in zip(posicoes, previsoes):
        saidas[posicao] = {
            "categoria": _nome_do_rotulo(previsao["label"]),
            "confianca": round(previsao["score"], 4),
        }

    return saidas


def classificar(texto: str) -> dict:
    """Classifica um único texto."""

    return classificar_lote([texto])[0]


if __name__ == "__main__":

    texto = " ".join(sys.argv[1:]) or input("Digite um texto: ")

    resultado = classificar(texto)

    if resultado["categoria"] is None:
        print("\nTexto vazio.")
    else:
        print(f"\nCategoria: {resultado['categoria']}")
        print(f"Confiança: {resultado['confianca']}")
