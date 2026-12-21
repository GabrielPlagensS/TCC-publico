import {
  ArcElement,
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  DoughnutController,
  Legend,
  LinearScale,
  Tooltip,
} from "chart.js";
import type { ChartConfiguration, ChartType, TooltipItem } from "chart.js";
import { nomeDaCategoria } from "./tipos";
import type { LinhaConsulta, LinhaModelo, Resumo } from "./estatistica";

Chart.register(
  ArcElement,
  BarController,
  BarElement,
  CategoryScale,
  DoughnutController,
  Legend,
  LinearScale,
  Tooltip,
);

const COR_CATEGORIA: Record<string, string> = {
  racismo: "#e11d48",
  misoginia: "#7c3aed",
  capacitismo: "#0ea5e9",
  "intolerância religiosa": "#ea580c",
  neutro: "#10b981",
  revisar: "#94a3b8",
};
const COR_PADRAO = "#a855f7";
const COR_MODELOS = ["#64748b", "#0ea5e9", "#8b5cf6"];
const COR_CONSENSO = "#e11d48";

const corDaCategoria = (categoria: string) =>
  COR_CATEGORIA[categoria] ?? COR_PADRAO;

function cores() {
  const escuro = window.matchMedia("(prefers-color-scheme: dark)").matches;
  return {
    texto: escuro ? "#cbd5e1" : "#334155",
    grade: escuro ? "#334155" : "#e2e8f0",
  };
}

const formatar = (valor: number) =>
  new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(valor) +
  "%";

/** Desenha o gráfico e devolve a função que o destrói (cleanup do useEffect). */
function montar<T extends ChartType>(
  canvas: HTMLCanvasElement,
  descricao: string,
  config: ChartConfiguration<T>,
): () => void {
  const grafico = new Chart(canvas, config);

  // Leitores de tela não enxergam o <canvas>: a descrição vai no aria-label.
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", descricao);

  return () => grafico.destroy();
}

export function desenharRosca(
  canvas: HTMLCanvasElement,
  resumo: Resumo,
): () => void {
  const { texto } = cores();

  const fatias = [
    ...resumo.porCategoria.map((f) => ({
      nome: nomeDaCategoria(f.categoria),
      valor: f.pct,
      cor: corDaCategoria(f.categoria),
    })),
    { nome: "Neutro", valor: resumo.pctNeutro, cor: corDaCategoria("neutro") },
    {
      nome: "Para revisão",
      valor: resumo.pctRevisar,
      cor: corDaCategoria("revisar"),
    },
  ].filter((f) => f.valor > 0);

  const config: ChartConfiguration<"doughnut"> = {
    type: "doughnut",
    data: {
      labels: fatias.map((f) => f.nome),
      datasets: [
        {
          data: fatias.map((f) => f.valor),
          backgroundColor: fatias.map((f) => f.cor),
          borderWidth: 0,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: {
        legend: { position: "bottom", labels: { color: texto, padding: 16 } },
        tooltip: {
          callbacks: {
            label: (item: TooltipItem<"doughnut">) =>
              ` ${item.label}: ${formatar(Number(item.parsed))}`,
          },
        },
      },
    },
  };

  return montar(
    canvas,
    "Distribuição dos posts: " +
      fatias.map((f) => `${f.nome} ${formatar(f.valor)}`).join(", "),
    config,
  );
}

function barrasHorizontais(
  canvas: HTMLCanvasElement,
  descricao: string,
  rotulos: string[],
  valores: number[],
  detalhes: string[],
  cor: string[],
): () => void {
  const { texto, grade } = cores();

  const config: ChartConfiguration<"bar"> = {
    type: "bar",
    data: {
      labels: rotulos,
      datasets: [{ data: valores, backgroundColor: cor, borderRadius: 4 }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: {
          min: 0,
          max: 100,
          grid: { color: grade },
          ticks: {
            color: texto,
            callback: (valor: string | number) => `${valor}%`,
          },
        },
        y: { grid: { display: false }, ticks: { color: texto } },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (item: TooltipItem<"bar">) =>
              ` ${formatar(Number(item.parsed.x))} (${detalhes[item.dataIndex] ?? ""})`,
          },
        },
      },
    },
  };

  return montar(canvas, descricao, config);
}

export function desenharPorConsulta(
  canvas: HTMLCanvasElement,
  linhas: LinhaConsulta[],
): () => void {
  return barrasHorizontais(
    canvas,
    "Percentual confirmado por consulta: " +
      linhas.map((l) => `${l.rotulo} ${formatar(l.pct)}`).join(", "),
    linhas.map((l) => l.rotulo),
    linhas.map((l) => l.pct),
    linhas.map((l) => `${l.confirmados} de ${l.total} posts`),
    // cada consulta na cor da categoria que procurava; controles em cinza
    linhas.map((l) =>
      l.categoria === "neutro"
        ? corDaCategoria("revisar")
        : corDaCategoria(l.categoria),
    ),
  );
}

export function desenharPorModelo(
  canvas: HTMLCanvasElement,
  linhas: LinhaModelo[],
): () => void {
  return barrasHorizontais(
    canvas,
    "Percentual confirmado por modelo: " +
      linhas.map((l) => `${l.modelo} ${formatar(l.pct)}`).join(", "),
    linhas.map((l) => l.modelo),
    linhas.map((l) => l.pct),
    linhas.map((l) => `${l.confirmados} posts`),
    // a última barra é sempre o consenso
    linhas.map((_, i) =>
      i === linhas.length - 1
        ? COR_CONSENSO
        : COR_MODELOS[i % COR_MODELOS.length]!,
    ),
  );
}
