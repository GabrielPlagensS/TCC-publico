"""Avaliação separada das previsões automáticas."""
import pandas as pd
from privacidade import chave_texto, proteger, restaurar, reduzir


def preparar_teste(treino, validacao, teste, pasta, classes):
    vistos = set()
    for parte in (treino, validacao, teste):
        textos = parte["texto"].astype(str).map(restaurar).map(reduzir)
        chaves = set(textos.map(chave_texto))
        if not chaves or "" in chaves or vistos.intersection(chaves):
            raise ValueError("Textos vazios ou repetidos entre as divisões. Prepare os dados novamente.")
        vistos.update(chaves)
        parte["texto"] = textos

    arquivo = pasta / "revisao_teste.csv"
    if not arquivo.exists():
        pd.DataFrame({"texto": teste["texto"].map(proteger), "categoria": ""}).to_csv(
            arquivo, index=False, encoding="utf-8-sig", mode="x"
        )
    revisao = pd.read_csv(arquivo, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    if revisao["texto"].map(restaurar).tolist() != teste["texto"].tolist():
        raise ValueError("A revisão não corresponde ao teste. Preserve o arquivo antigo e gere outro.")
    categorias = revisao["categoria"].str.strip()
    if not categorias.isin(classes).all():
        raise ValueError(f"Preencha a coluna categoria em {arquivo}. Opções: {list(classes)}")
    return teste[["texto"]].assign(label=categorias.map(classes).astype(int))
