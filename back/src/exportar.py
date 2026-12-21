"""Exportação dos resultados da classificação para CSV e Excel."""

from __future__ import annotations

from privacidade import minimizar, proteger
from pathlib import Path

import pandas as pd


PASTA_SAIDA = Path("data")

# Colunas resumidas ao final, na ordem em que aparecem.
# (coluna, título, ordenar pelo valor em vez da frequência)
COLUNAS_RESUMO = [
    ("categoria_ia", "Categorias", False),
    ("toxicidade", "Toxicidade", True),
    ("classe", "Classes", False),
]

def _imprimir_resumo(df: pd.DataFrame) -> None:

    print("\n" + "=" * 60)
    print("RESUMO")
    print("=" * 60)
    print(f"\nTotal de posts: {len(df)}")

    for coluna, titulo, ordenar_pelo_valor in COLUNAS_RESUMO:

        if coluna not in df.columns:
            continue

        contagem = df[coluna].value_counts()

        if ordenar_pelo_valor:
            contagem = contagem.sort_index()

        print(f"\n{titulo}:")
        print(contagem)


def salvar_resultados(
    resultados: list[dict],
    nome_base: str = "resultados",
    pasta: Path | str = PASTA_SAIDA,
    com_excel: bool = True,
) -> pd.DataFrame | None:
    """
    Salva `resultados` em `<pasta>/<nome_base>.csv` (e `.xlsx`).

    Exemplo:
        salvar_resultados(dados, nome_base="resultadosMoritzLaurer")

    Devolve o DataFrame gerado, ou None se não havia nada para salvar.
    """

    if not resultados:
        print("\nNenhum resultado para salvar.")
        return None

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)

    df = pd.DataFrame([minimizar(r) for r in resultados])
    seguro = df.map(proteger).rename(columns=proteger)

    arquivo_csv = pasta / f"{nome_base}.csv"
    seguro.to_csv(arquivo_csv, index=False, encoding="utf-8-sig")
    print(f"\nCSV salvo em: {arquivo_csv}")

    if com_excel:
        arquivo_excel = pasta / f"{nome_base}.xlsx"
        seguro.to_excel(
            arquivo_excel, index=False, engine="openpyxl"
        )
        print(f"Excel salvo em: {arquivo_excel}")

    _imprimir_resumo(df)

    return df
