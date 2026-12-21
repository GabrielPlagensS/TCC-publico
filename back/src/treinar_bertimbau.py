"""
Fine-tuning do HateBERTimbau (ou BERTimbau) com os CSVs gerados por
limpar_dataset.py (treino.csv, validacao.csv, teste.csv, mapa_rotulos.json).

    python treinar_bertimbau.py
    python treinar_bertimbau.py --base neuralmind/bert-base-portuguese-cased --epocas 4

Depois de treinar, use usar_modelo.py (lê a pasta modelo_treinado).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from revisao import preparar_teste
import torch
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    EarlyStoppingCallback,
    Trainer,
    TrainingArguments,
    set_seed,
)


# ============================================================
# CONFIGURAÇÕES
# ============================================================

MODELO_BASE = "knowhate/HateBERTimbau"   # BERTimbau retreinado p/ redes sociais
PASTA_DADOS = Path("data/preparado")
PASTA_MODELO = Path("modelo_treinado")

SEMENTE = 42
MAX_TOKENS = 128          # posts do X cabem folgados
TAXA_APRENDIZADO = 2e-5
TAMANHO_LOTE = 16
EPOCAS = 5
PACIENCIA = 2             # épocas sem melhora antes de parar


# ============================================================
# DADOS
# ============================================================

class TextoDataset(torch.utils.data.Dataset):

    def __init__(self, df: pd.DataFrame, tokenizer):
        self.codificado = tokenizer(
            df["texto"].astype(str).tolist(),
            truncation=True,
            max_length=MAX_TOKENS,
        )
        self.rotulos = df["label"].astype(int).tolist()

    def __len__(self) -> int:
        return len(self.rotulos)

    def __getitem__(self, i: int) -> dict:
        item = {chave: valores[i] for chave, valores in self.codificado.items()}
        item["labels"] = self.rotulos[i]
        return item


class TrainerPonderado(Trainer):
    """Trainer com perda ponderada: classes raras pesam mais."""

    def __init__(self, *args, pesos: torch.Tensor, **kwargs):
        super().__init__(*args, **kwargs)
        self.pesos = pesos

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        rotulos = inputs.pop("labels")
        saidas = model(**inputs)

        perda = torch.nn.functional.cross_entropy(
            saidas.logits,
            rotulos,
            weight=self.pesos.to(saidas.logits.device),
        )

        return (perda, saidas) if return_outputs else perda


def calcular_metricas(avaliacao) -> dict:

    logits, rotulos = avaliacao
    previsoes = np.argmax(logits, axis=-1)

    return {
        "f1_macro": f1_score(rotulos, previsoes, average="macro", zero_division=0),
        "acuracia": accuracy_score(rotulos, previsoes),
    }


# ============================================================
# TREINO
# ============================================================

def treinar(base: str, pasta_dados: Path, pasta_modelo: Path, epocas: int) -> None:

    set_seed(SEMENTE)

    mapa = json.loads((pasta_dados / "mapa_rotulos.json").read_text(encoding="utf-8"))
    id2label = {int(i): c for i, c in mapa["id_para_categoria"].items()}
    label2id = {c: i for i, c in id2label.items()}
    n_classes = len(id2label)

    pesos = torch.tensor(
        [mapa["pesos_classe"][str(i)] for i in range(n_classes)],
        dtype=torch.float,
    )

    treino, validacao, teste = (
        pd.read_csv(pasta_dados / f"{nome}.csv", encoding="utf-8-sig")
        for nome in ("treino", "validacao", "teste")
    )

    teste = preparar_teste(treino, validacao, teste, pasta_dados, label2id)

    print(f"Base: {base} | classes: {label2id}")
    print(f"Treino {len(treino)} | validação {len(validacao)} | teste {len(teste)}")

    tokenizer = AutoTokenizer.from_pretrained(base)

    modelo = AutoModelForSequenceClassification.from_pretrained(
        base,
        num_labels=n_classes,
        id2label=id2label,
        label2id=label2id,
        ignore_mismatched_sizes=True,
    )

    passos_por_epoca = math.ceil(len(treino) / TAMANHO_LOTE)

    argumentos = TrainingArguments(
        output_dir=str(pasta_modelo / "checkpoints"),
        num_train_epochs=epocas,
        per_device_train_batch_size=TAMANHO_LOTE,
        per_device_eval_batch_size=TAMANHO_LOTE * 2,
        learning_rate=TAXA_APRENDIZADO,
        weight_decay=0.01,
        warmup_steps=int(0.1 * passos_por_epoca * epocas),
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="f1_macro",
        greater_is_better=True,
        save_total_limit=2,
        fp16=torch.cuda.is_available(),
        seed=SEMENTE,
        logging_steps=50,
        report_to="none",
    )

    trainer = TrainerPonderado(
        model=modelo,
        args=argumentos,
        train_dataset=TextoDataset(treino, tokenizer),
        eval_dataset=TextoDataset(validacao, tokenizer),
        processing_class=tokenizer,
        data_collator=DataCollatorWithPadding(tokenizer),
        compute_metrics=calcular_metricas,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=PACIENCIA)],
        pesos=pesos,
    )

    trainer.train()

    # --------------------------------------------------------
    # Avaliação final no TESTE (dados que o modelo nunca viu)
    # --------------------------------------------------------

    previsao = trainer.predict(TextoDataset(teste, tokenizer))
    y_real = previsao.label_ids
    y_prev = np.argmax(previsao.predictions, axis=-1)

    nomes = [id2label[i] for i in range(n_classes)]

    relatorio = classification_report(
        y_real, y_prev,
        labels=list(range(n_classes)),
        target_names=nomes,
        zero_division=0,
        output_dict=True,
    )

    print("\n" + classification_report(
        y_real, y_prev,
        labels=list(range(n_classes)),
        target_names=nomes,
        zero_division=0,
    ))
    print("Matriz de confusão (linhas = real, colunas = previsto):")
    print(pd.DataFrame(
        confusion_matrix(y_real, y_prev, labels=list(range(n_classes))),
        index=nomes, columns=nomes,
    ))

    pasta_modelo.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(pasta_modelo))
    tokenizer.save_pretrained(str(pasta_modelo))

    relatorio["referencia"] = "revisao_teste.csv (anotação humana necessária)"
    relatorio["ordem_classes"] = nomes
    relatorio["matriz_confusao"] = confusion_matrix(
        y_real, y_prev, labels=list(range(n_classes))
    ).tolist()
    (pasta_modelo / "metricas_teste.json").write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"\nModelo salvo em: {pasta_modelo}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--base", default=MODELO_BASE)
    parser.add_argument("--dados", type=Path, default=PASTA_DADOS)
    parser.add_argument("--saida", type=Path, default=PASTA_MODELO)
    parser.add_argument("--epocas", type=int, default=EPOCAS)
    args = parser.parse_args()

    treinar(args.base, args.dados, args.saida, args.epocas)
