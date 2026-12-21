"""
Verifica, limpa e divide o dataset para o fine-tuning do BERTimbau.

    python limpar_dataset.py
    python limpar_dataset.py --entrada data/outro.csv --saida data/preparado
"""

from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path

import pandas as pd
from privacidade import chave_texto, minimizar, proteger, restaurar
from sklearn.model_selection import train_test_split


# ============================================================
# CONFIGURAÇÕES
# ============================================================

ARQUIVO_DATASET = Path("data/resultadosMoritzLaurer_tratados.csv")
PASTA_SAIDA = Path("data/preparado")

SEMENTE = 42

PROPORCAO_TESTE = 0.15
PROPORCAO_VALIDACAO = 0.15

TAMANHO_MINIMO_TEXTO = 5   # só usado no relatório de verificação

CATEGORIAS_VALIDAS = [
    "racismo",
    "misoginia",
    "intolerância religiosa",
    "capacitismo",
    "neutro",
]

# Só estas são indispensáveis para treinar. As demais colunas
# (toxicidade, classe, etc.) são verificadas apenas se existirem.
COLUNAS_OBRIGATORIAS = [
    "texto",
    "categoria_ia",
    "confianca_categoria",
]

# Fonte única das faixas válidas (usada na verificação e na limpeza).
FAIXAS = {
    "confianca_categoria": (0, 1),
    "toxicidade": (0, 5),
    "confianca_toxicidade": (0, 1),
}

COLUNAS_CLASSIFICACAO = [
    "classe",
    "nivel_confianca",
    "nivel_toxicidade",
    "classificacao_confiavel",
    "eh_discurso_odio",
]

LARGURA = 70


# ============================================================
# UTILITÁRIOS
# ============================================================

def titulo(texto: str, simbolo: str = "=") -> None:

    print(f"\n{simbolo * LARGURA}\n {texto}\n{simbolo * LARGURA}")


def limpar_espacos(serie: pd.Series) -> pd.Series:
    """Texto com espaços colapsados e sem bordas. Nulos viram ''.

    Também remove o apóstrofo que o CSV baixado pela interface põe antes de
    textos iniciados por = + - @ (proteção contra fórmulas no Excel)."""

    return (
        serie
        .fillna("")
        .astype(str)
        .map(restaurar)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.replace(r"^'(?=[=+\-@])", "", regex=True)
    )


def chave_duplicado(textos: pd.Series) -> pd.Series:
    """Agrupa variações de caixa, pontuação, links e menções."""

    return textos.map(chave_texto)


def faixas_presentes(df: pd.DataFrame) -> dict:
    return {c: f for c, f in FAIXAS.items() if c in df.columns}


def numerico(df: pd.DataFrame, coluna: str) -> pd.Series:

    return pd.to_numeric(df[coluna], errors="coerce")


def normalizar_texto_categoria(valor) -> str:
    """Categoria comparável: sem acento, minúscula, espaços colapsados."""

    texto = " ".join(str(valor).strip().lower().split())

    texto = unicodedata.normalize("NFKD", texto)

    return "".join(c for c in texto if not unicodedata.combining(c))


# Forma normalizada -> forma canônica.
# Ex.: "Intolerancia  Religiosa" -> "intolerância religiosa".
MAPA_CATEGORIAS = {
    normalizar_texto_categoria(categoria): categoria
    for categoria in CATEGORIAS_VALIDAS
}


def canonizar_categorias(serie: pd.Series) -> pd.Series:
    """Converte para a forma canônica. Desconhecidas viram ''."""

    return (
        serie
        .fillna("")
        .map(normalizar_texto_categoria)
        .map(MAPA_CATEGORIAS)
        .fillna("")
    )


# ============================================================
# VERIFICAÇÕES (só relatam; quem altera dados é limpar_dataset)
# ============================================================

def verificar_colunas(df: pd.DataFrame) -> None:

    titulo("VERIFICAÇÃO DAS COLUNAS")

    print("\nColunas encontradas:")
    for coluna in df.columns:
        print(f"  ✓ {coluna}")

    faltantes = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]

    if faltantes:
        titulo("COLUNAS OBRIGATÓRIAS AUSENTES", "!")
        for coluna in faltantes:
            print(f"  ✗ {coluna}")

        raise ValueError(
            "O dataset não possui todas as colunas obrigatórias: "
            + ", ".join(faltantes)
        )

    print("\n✓ Todas as colunas obrigatórias estão presentes.")


def verificar_valores_nulos(df: pd.DataFrame) -> None:
    """
    Conta nulos e strings vazias numa máscara única, para não
    contar duas vezes o mesmo registro.
    """

    titulo("VERIFICAÇÃO DE VALORES VAZIOS")

    encontrou = False

    for coluna in COLUNAS_OBRIGATORIAS:

        serie = df[coluna]
        ausentes = serie.isna()

        # Não usar `dtype == "object"`: no pandas 3 as strings têm dtype
        # "str" e essa comparação falha em silêncio.
        if not pd.api.types.is_numeric_dtype(serie):
            vazios = serie.astype(str).str.strip().isin(["", "nan", "None"])
            ausentes = ausentes | vazios

        total = int(ausentes.sum())

        if total:
            encontrou = True
            print(f"  ⚠ {coluna}: {total} registros vazios/nulos")
        else:
            print(f"  ✓ {coluna}: sem valores vazios")

    if not encontrou:
        print("\n✓ Nenhum valor vazio encontrado.")


def verificar_categorias(df: pd.DataFrame) -> None:

    titulo("VERIFICAÇÃO DE CATEGORIAS")

    originais = df["categoria_ia"].fillna("").astype(str).str.strip()

    print("\nCategorias encontradas:")

    for categoria, quantidade in originais.value_counts().items():

        if normalizar_texto_categoria(categoria) in MAPA_CATEGORIAS:
            print(f"  ✓ {categoria:<25} {quantidade}")
        else:
            print(f"  ✗ {categoria:<25} {quantidade}  [INVÁLIDA]")

    invalidas = int((canonizar_categorias(df["categoria_ia"]) == "").sum())

    print()
    if invalidas:
        print(f"⚠ Registros com categorias inválidas: {invalidas}")
    else:
        print("✓ Todas as categorias são válidas.")


def verificar_numericos(df: pd.DataFrame) -> None:

    titulo("VERIFICAÇÃO DOS VALORES NUMÉRICOS")

    for coluna in faixas_presentes(df):

        valores = numerico(df, coluna)
        invalidos = int(valores.isna().sum())

        print(f"\n{coluna}:")

        if invalidos:
            print(f"  ⚠ {invalidos} valores não numéricos")
        else:
            print("  ✓ Todos os valores são numéricos")

        if valores.notna().any():
            print(f"  Mínimo: {valores.min():.3f}")
            print(f"  Máximo: {valores.max():.3f}")
            print(f"  Média:  {valores.mean():.3f}")


def verificar_faixas(df: pd.DataFrame) -> None:
    """NaN conta como inválido: between() devolve False para ele."""

    titulo("VERIFICAÇÃO DAS FAIXAS")

    for coluna, (minimo, maximo) in faixas_presentes(df).items():

        valores = numerico(df, coluna)

        invalidos = int((~valores.between(minimo, maximo)).sum())
        ausentes = int(valores.isna().sum())

        situacao = (
            "✓ OK"
            if invalidos == 0
            else f"⚠ {invalidos} inválidos ({ausentes} não numéricos)"
        )

        print(f"\n{coluna} ({minimo}–{maximo}): {situacao}")


def verificar_classes(df: pd.DataFrame) -> None:

    titulo("VERIFICAÇÃO DAS CLASSIFICAÇÕES")

    for coluna in (c for c in COLUNAS_CLASSIFICACAO if c in df.columns):

        print(f"\n{coluna}:")
        print("-" * 50)

        for valor, quantidade in df[coluna].astype(str).value_counts().items():
            print(f"  {valor:<30} {quantidade}")


def verificar_textos(df: pd.DataFrame) -> None:
    """Usa a mesma normalização da limpeza, para os números baterem."""

    titulo("VERIFICAÇÃO DOS TEXTOS")

    textos = limpar_espacos(df["texto"])

    vazios = int(textos.eq("").sum())
    duplicados = int(chave_duplicado(textos).duplicated().sum())
    curtos = int((textos.str.len() < TAMANHO_MINIMO_TEXTO).sum())

    print(f"\nTextos vazios:                    {vazios}")
    print(f"Textos duplicados:                {duplicados}")
    print(f"Textos com menos de {TAMANHO_MINIMO_TEXTO} caracteres: {curtos}")

    if vazios == 0:
        print("\n✓ Nenhum texto vazio.")

    if duplicados == 0:
        print("✓ Nenhum texto duplicado.")


# ============================================================
# LIMPEZA
# ============================================================

def mascara_faixas_validas(df: pd.DataFrame) -> pd.Series:

    mascara = pd.Series(True, index=df.index)

    for coluna, (minimo, maximo) in faixas_presentes(df).items():
        mascara &= numerico(df, coluna).between(minimo, maximo)

    return mascara


def limpar_dataset(df: pd.DataFrame, so_consenso: bool = True) -> pd.DataFrame:

    titulo("LIMPEZA DO DATASET")

    df = df.copy()
    inicial = len(df)

    def remover(mascara: pd.Series, descricao: str) -> None:
        nonlocal df
        antes = len(df)
        df = df[mascara(df)].copy()
        print(f"{descricao}: {antes - len(df)}")

    print()

    df["texto"] = limpar_espacos(df["texto"])
    remover(lambda d: d["texto"] != "", "Textos vazios removidos")

    # Gerado por classificador.py: só entra no treino o que os modelos
    # sem treino concordaram com confiança. Os demais vão para revisão humana.
    if so_consenso and "status_consenso" in df.columns:
        remover(
            lambda d: d["status_consenso"] == "consenso",
            "Registros sem consenso entre os modelos removidos",
        )

    df["categoria_ia"] = canonizar_categorias(df["categoria_ia"])
    remover(
        lambda d: d["categoria_ia"] != "",
        "Registros com categorias inválidas removidos",
    )

    for coluna in faixas_presentes(df):
        df[coluna] = numerico(df, coluna)
    remover(
        mascara_faixas_validas,
        "Registros com valores numéricos inválidos removidos",
    )

    remover(
        lambda d: chave_duplicado(d["texto"]).ne("") & ~chave_duplicado(d["texto"]).duplicated(),
        "Textos duplicados removidos",
    )

    df = df.reset_index(drop=True)

    print(f"\nTotal inicial: {inicial}")
    print(f"Total após limpeza: {len(df)}")
    print(f"Total removido: {inicial - len(df)}")

    return df


# ============================================================
# DISTRIBUIÇÃO
# ============================================================

def mostrar_distribuicao(
    df: pd.DataFrame,
    nome: str = "DISTRIBUIÇÃO DAS CATEGORIAS",
) -> None:

    titulo(nome)

    distribuicao = df["categoria_ia"].value_counts()
    total = len(df)

    for categoria in CATEGORIAS_VALIDAS:

        quantidade = int(distribuicao.get(categoria, 0))
        percentual = quantidade / total * 100 if total else 0

        print(f"{categoria:<25} {quantidade:>5} ({percentual:>6.2f}%)")

    print("-" * LARGURA)
    print(f"{'TOTAL':<25} {total:>5} (100.00%)")


# ============================================================
# PREPARAÇÃO PARA O TREINO
# ============================================================

def criar_mapa_rotulos(df: pd.DataFrame) -> dict[str, int]:
    """categoria -> id, na ordem de CATEGORIAS_VALIDAS, só com as presentes."""

    presentes = [c for c in CATEGORIAS_VALIDAS if (df["categoria_ia"] == c).any()]

    ausentes = [c for c in CATEGORIAS_VALIDAS if c not in presentes]

    if ausentes:
        print(
            f"\n⚠ Categorias sem nenhum exemplo: {', '.join(ausentes)}.\n"
            f"  Os ids das demais mudam em relação a um dataset completo;\n"
            f"  use sempre o mapa_rotulos.json desta execução no treino."
        )

    return {categoria: indice for indice, categoria in enumerate(presentes)}


def calcular_pesos_classe(
    df: pd.DataFrame,
    mapa_rotulos: dict[str, int],
) -> dict[str, float]:
    """
    peso = n_amostras / (n_classes * n_amostras_da_classe)

    Classes raras pesam mais na função de perda. Deve ser calculado só
    sobre o TREINO, para que validação e teste não influenciem o treino.
    """

    contagem = df["categoria_ia"].value_counts()
    total = len(df)
    n_classes = len(mapa_rotulos)

    return {
        str(indice): total / (n_classes * max(int(contagem.get(categoria, 0)), 1))
        for categoria, indice in mapa_rotulos.items()
    }


def _dividir(df: pd.DataFrame, estratificar: bool):

    def separar(dados, tamanho):
        return train_test_split(
            dados,
            test_size=tamanho,
            random_state=SEMENTE,
            shuffle=True,
            stratify=dados["categoria_ia"] if estratificar else None,
        )

    treino_validacao, teste = separar(df, PROPORCAO_TESTE)

    # Proporção recalculada sobre o que sobrou, para a validação
    # ficar com a fatia pretendida do total.
    treino, validacao = separar(
        treino_validacao,
        PROPORCAO_VALIDACAO / (1 - PROPORCAO_TESTE),
    )

    return treino, validacao, teste


def dividir_dataset(df: pd.DataFrame):
    """
    Divide em treino / validação / teste, estratificando quando possível.
    Se a estratificação for inviável (poucos exemplos de alguma classe
    para as três partições), avisa e faz a divisão simples.
    """

    titulo("DIVISÃO TREINO / VALIDAÇÃO / TESTE")

    minimo = int(df["categoria_ia"].value_counts().min())

    try:
        if minimo < 3:
            raise ValueError(f"a classe mais rara tem só {minimo} exemplo(s)")

        treino, validacao, teste = _dividir(df, estratificar=True)
        print("\nEstratificação ativada.")

    except ValueError as erro:
        print(f"\n⚠ Estratificação inviável ({erro}).\n  Split feito sem estratificação.")
        treino, validacao, teste = _dividir(df, estratificar=False)

    treino, validacao, teste = (
        parte.reset_index(drop=True) for parte in (treino, validacao, teste)
    )

    total = len(df)

    print()
    for nome, parte in (("Treino", treino), ("Validação", validacao), ("Teste", teste)):
        print(f"{nome + ':':<11}{len(parte):>5} ({len(parte) / total * 100:>5.2f}%)")

    return treino, validacao, teste


def preparar_para_treino(df: pd.DataFrame, pasta_saida: Path = PASTA_SAIDA):
    """Cria os rótulos numéricos, divide o dataset e salva tudo em `pasta_saida`."""

    df = df.copy()

    mapa_rotulos = criar_mapa_rotulos(df)
    df["label"] = df["categoria_ia"].map(mapa_rotulos)

    titulo("MAPEAMENTO DE RÓTULOS")
    print()
    for categoria, indice in mapa_rotulos.items():
        print(f"  {indice}  ->  {categoria}")

    treino, validacao, teste = dividir_dataset(df)

    pesos = calcular_pesos_classe(treino, mapa_rotulos)

    titulo("PESOS DAS CLASSES (calculados sobre o treino)")
    print()
    for categoria, indice in mapa_rotulos.items():
        print(f"  {categoria:<25} {pesos[str(indice)]:.4f}")

    mostrar_distribuicao(treino, "DISTRIBUIÇÃO — TREINO")
    mostrar_distribuicao(validacao, "DISTRIBUIÇÃO — VALIDAÇÃO")
    mostrar_distribuicao(teste, "DISTRIBUIÇÃO — TESTE")

    # --------------------------------------------------------
    # Salvar
    # --------------------------------------------------------

    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    titulo("ARQUIVOS SALVOS")
    print()

    for nome, dados in {
        "dataset_limpo.csv": df,
        "treino.csv": treino,
        "validacao.csv": validacao,
        "teste.csv": teste,
    }.items():

        caminho = pasta_saida / nome
        seguro = pd.DataFrame([minimizar(r) for r in dados.to_dict("records")])
        seguro.map(proteger).rename(columns=proteger).to_csv(caminho, index=False, encoding="utf-8-sig")
        print(f"  ✓ {caminho}  ({len(dados)} registros)")

    caminho_rotulos = pasta_saida / "mapa_rotulos.json"

    caminho_rotulos.write_text(
        json.dumps(
            {
                "categoria_para_id": mapa_rotulos,
                "id_para_categoria": {
                    str(indice): categoria
                    for categoria, indice in mapa_rotulos.items()
                },
                "pesos_classe": pesos,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"  ✓ {caminho_rotulos}")

    return treino, validacao, teste, mapa_rotulos


# ============================================================
# EXECUÇÃO
# ============================================================

def carregar_csv(caminho: Path) -> pd.DataFrame:

    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    try:
        return pd.read_csv(caminho, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(caminho, encoding="latin-1")


def carregar_e_verificar_dataset(
    caminho: Path = ARQUIVO_DATASET,
    so_consenso: bool = True,
) -> pd.DataFrame:

    titulo("PREPARAÇÃO DO DATASET — BERTIMBAU")

    df = carregar_csv(Path(caminho))

    print(f"\nTotal de registros encontrados: {len(df)}")

    verificar_colunas(df)
    verificar_valores_nulos(df)
    verificar_textos(df)
    verificar_categorias(df)
    verificar_numericos(df)
    verificar_faixas(df)
    verificar_classes(df)

    df = limpar_dataset(df, so_consenso)

    # Antes de mostrar a distribuição: com 0 linhas ela não faz sentido.
    if df.empty:
        raise ValueError("Nenhum registro sobrou após a limpeza.")

    mostrar_distribuicao(df)

    return df


def main() -> None:

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--entrada", type=Path, default=ARQUIVO_DATASET)
    parser.add_argument("--saida", type=Path, default=PASTA_SAIDA)
    parser.add_argument(
        "--incluir-sem-consenso", action="store_true",
        help="não descartar posts sem consenso entre os modelos",
    )
    args = parser.parse_args()

    df = carregar_e_verificar_dataset(
        args.entrada, so_consenso=not args.incluir_sem_consenso
    )

    preparar_para_treino(df, args.saida)

    titulo("CONCLUÍDO")


if __name__ == "__main__":
    main()
