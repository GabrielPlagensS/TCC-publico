import type { Post } from "./tipos";

/** Colunas que vêm primeiro; as demais seguem na ordem em que aparecem. */
const PRIORIDADE = [
  "id",
  "post_id",
  "url",
  "frase_busca",
  "categoria_busca",
  "texto",
  "categoria_ia",
  "confianca_categoria",
  "status_consenso",
  "revisar",
  "concordancia",
  "n_modelos",
];

const GATILHO_DE_FORMULA = /^[\s\uFEFF]*[=+\-@＝＋－＠]|^[\t\r\n]/;

/**
 * O Excel executa como fórmula qualquer célula que comece com = + - @.
 * Como o texto vem de posts de terceiros, prefixa um apóstrofo nesses casos.
 * (limpar_dataset.py remove esse apóstrofo ao ler o CSV.)
 */
export function protegerCelula(valor: string): string {
  return GATILHO_DE_FORMULA.test(valor) ? `'${valor}` : valor;
}

function celula(valor: unknown): string {
  if (valor === null || valor === undefined) return "";

  const texto =
    typeof valor === "string" ? protegerCelula(valor) : String(valor);

  return /[",\r\n]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto;
}

export function gerarCsv(posts: Post[]): string {
  const presentes = new Set<string>();
  for (const post of posts)
    for (const chave of Object.keys(post)) {
      if (chave !== "url" && chave !== "post_id") presentes.add(chave);
    }

  const colunas = [
    ...PRIORIDADE.filter((c) => presentes.has(c)),
    ...[...presentes].filter((c) => !PRIORIDADE.includes(c)),
  ];

  const linhas = [
    colunas.map(celula).join(","),
    ...posts.map((post) =>
      colunas
        .map((coluna) =>
          celula((post as unknown as Record<string, unknown>)[coluna]),
        )
        .join(","),
    ),
  ];

  // BOM: o Excel reconhece UTF-8 (acentos); o pandas lê com encoding="utf-8-sig".
  return "\uFEFF" + linhas.join("\r\n") + "\r\n";
}

export function nomeDoArquivo(agora: Date = new Date()): string {
  const dois = (n: number) => String(n).padStart(2, "0");

  return (
    `tweets_${agora.getFullYear()}-${dois(agora.getMonth() + 1)}-${dois(agora.getDate())}` +
    `_${dois(agora.getHours())}${dois(agora.getMinutes())}.csv`
  );
}

export function baixarCsv(posts: Post[]): void {
  const blob = new Blob([gerarCsv(posts)], { type: "text/csv;charset=utf-8" });
  const endereco = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = endereco;
  link.download = nomeDoArquivo();
  document.body.append(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(endereco);
}
