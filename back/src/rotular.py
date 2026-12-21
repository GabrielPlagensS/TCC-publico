"""
Coleta posts do X, classifica com os 4 modelos sem treino e salva o CSV
com consenso, pronto para limpar_dataset.py.

    python rotular.py                       # coleta 50 por consulta
    python rotular.py -n 100                # 100 por consulta
    python rotular.py -c racismo misoginia  # escolhe os tipos de busca
    python rotular.py -c todos              # todos os tipos
    python rotular.py -m tupy mdeberta      # só estes modelos de IA (ou "todos")
    python rotular.py --csv data/posts.csv  # só classifica um CSV (coluna "texto")
"""

from __future__ import annotations

import argparse
import logging

import pandas as pd
from privacidade import restaurar

from classificador import MODELOS_PADRAO, classificar_lote
from consultas import CATEGORIAS_BUSCA, consultas_para, normalizar
from exportar import salvar_resultados


def coletar(quantidade: int, consultas) -> list[dict]:

    from navegador import NavegadorX   # só aqui: --csv não exige o Playwright

    registros: list[dict] = []

    with NavegadorX() as x:

        if not x.fazer_login():
            raise SystemExit("Login no X não confirmado.")

        for c in consultas:
            for post in x.buscar(
                c.query, quantidade,
                idioma=c.idioma, termos_obrigatorios=c.termos,
            ):
                registros.append({
                    "frase_busca": c.frase,
                    "categoria_busca": c.categoria,
                    **post,
                })

    return registros


def sem_repetidos(registros: list[dict]) -> list[dict]:
    """Mesmo post achado por consultas diferentes entra uma vez só."""

    vistos, unicos = set(), []

    for r in registros:
        chave = r.get("post_id") or normalizar(r["texto"])
        if chave not in vistos:
            vistos.add(chave)
            unicos.append(r)

    return unicos


def main() -> None:

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("-n", "--quantidade", type=int, default=50)
    parser.add_argument(
        "-c", "--categorias", nargs="+", choices=(*CATEGORIAS_BUSCA, "todos"), default=["racismo"],
        help="tipos de busca, ou 'todos' (padrão: racismo)",
    )
    parser.add_argument(
        "-m", "--modelos", nargs="+", choices=(*MODELOS_PADRAO, "todos"), default=None,
        help="modelos de IA, ou 'todos' (padrão: MODELOS_ATIVOS ou os quatro)",
    )
    parser.add_argument("--csv", help="classifica este CSV em vez de coletar")
    parser.add_argument("--nome", default="resultados_consenso")
    args = parser.parse_args()

    if args.csv:
        entrada = pd.read_csv(args.csv, encoding="utf-8-sig", usecols=["texto"])
        entrada["texto"] = entrada["texto"].fillna("").astype(str).map(restaurar)
        registros = entrada.to_dict("records")
    else:
        categorias = list(CATEGORIAS_BUSCA) if "todos" in args.categorias else args.categorias
        registros = coletar(args.quantidade, consultas_para(categorias))

    registros = sem_repetidos(registros)

    if not registros:
        print("Nada coletado.")
        return

    print(f"\nClassificando {len(registros)} posts com os modelos de IA...")

    modelos = None if not args.modelos else (
        list(MODELOS_PADRAO) if "todos" in args.modelos else args.modelos
    )
    previsoes = classificar_lote([r["texto"] for r in registros], modelos=modelos)

    resultados = [
        {"id": i, **registro, **previsao}
        for i, (registro, previsao) in enumerate(zip(registros, previsoes), start=1)
    ]

    salvar_resultados(resultados, nome_base=args.nome)

    revisar = sum(r["revisar"] for r in resultados)
    print(f"\nPara revisão humana: {revisar} de {len(resultados)}")


if __name__ == "__main__":
    main()
