"""
Mede a precisão dos modelos na detecção de RACISMO contra um conjunto de
ouro: posts que VOCÊ anotou à mão (não use esses posts no treino).

CSV de ouro (data/ouro.csv), com as colunas:
    texto, categoria      (categoria = racismo | misoginia | ... | neutro)

    python avaliar.py
    python avaliar.py --ouro data/ouro.csv --modelo modelo_treinado
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from privacidade import restaurar
from sklearn.metrics import accuracy_score, precision_recall_fscore_support

from classificador import NOMES, classificar_lote, modelos_ativos


def metricas_racismo(real_racismo: pd.Series, previsto_racismo: pd.Series) -> dict:
    """Precisão, recall e F1 da classe 'racismo' contra o resto."""

    precisao, recall, f1, _ = precision_recall_fscore_support(
        real_racismo, previsto_racismo,
        average="binary", pos_label=True, zero_division=0,
    )

    return {
        "precisão": precisao,
        "recall": recall,
        "f1": f1,
        "acurácia": accuracy_score(real_racismo, previsto_racismo),
    }


def tabela(ouro: pd.DataFrame, previsoes: dict[str, pd.Series]) -> pd.DataFrame:

    real = ouro["categoria"] == "racismo"

    linhas = {
        nome: metricas_racismo(real, serie == "racismo")
        for nome, serie in previsoes.items()
    }

    return pd.DataFrame(linhas).T.round(3)


def main() -> None:

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--ouro", type=Path, default=Path("data/ouro.csv"))
    parser.add_argument("--modelo", default="modelo_treinado",
                        help="pasta do BERTimbau treinado (ignorado se não existir)")
    args = parser.parse_args()

    ouro = pd.read_csv(args.ouro, encoding="utf-8-sig").dropna(subset=["texto", "categoria"])
    ouro = ouro.reset_index(drop=True)
    textos = ouro["texto"].astype(str).map(restaurar).tolist()

    print(f"Conjunto de ouro: {len(ouro)} posts "
          f"({(ouro['categoria'] == 'racismo').sum()} de racismo)\n")

    base = pd.DataFrame(classificar_lote(textos))
    ativos = modelos_ativos()

    # O hsp só separa ódio de não-ódio: não entra na tabela de racismo.
    previsoes = {
        NOMES[modelo]: base[f"categoria_{modelo}"] for modelo in ativos if modelo != "hsp"
    }
    previsoes["Consenso dos modelos"] = base["categoria_ia"]

    if Path(args.modelo).exists():
        from usar_modelo import classificar_lote as bertimbau
        previsoes["BERTimbau treinado"] = pd.Series(
            [r["categoria"] for r in bertimbau(textos)]
        )

    print("Detecção de RACISMO (racismo x todo o resto):")
    print(tabela(ouro, previsoes).to_string())

    if "hsp" in ativos:
        real_odio = ouro["categoria"] != "neutro"
        print("\nModelo só de ódio (ódio de qualquer tipo x neutro):")
        print(
            pd.DataFrame({NOMES["hsp"]: metricas_racismo(real_odio, base["categoria_hsp"] == "odio")})
            .T.round(3).to_string()
        )

    consenso = base["status_consenso"].eq("consenso")
    print(f"\nCobertura do consenso: {consenso.mean():.1%} dos posts "
          f"({(~consenso).sum()} ficam para revisão humana)")

    if consenso.any():
        acuracia = accuracy_score(
            ouro.loc[consenso, "categoria"], base.loc[consenso, "categoria_ia"]
        )
        print(f"Acurácia do consenso nos posts em que ele decide: {acuracia:.1%}")


if __name__ == "__main__":
    main()
