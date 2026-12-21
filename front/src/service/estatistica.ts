import { ehOdio } from "./tipos";
import type { FiltroLista, Post } from "./tipos";

export function pct(parte: number, total: number): number {
  return total === 0 ? 0 : (parte / total) * 100;
}

// ------------------------------------------------------------
// Modelos
// ------------------------------------------------------------

interface DefinicaoModelo {
  id: string;
  nome: string;
  sigla: string;
  /** false = só distingue ódio de não-ódio (não escolhe categoria). */
  separaCategorias: boolean;
  categoria: (post: Post) => string | null | undefined;
  confianca: (post: Post) => number | undefined;
}

export const MODELOS: readonly DefinicaoModelo[] = [
  {
    id: "mdeberta",
    nome: "mDeBERTa (zero-shot)",
    sigla: "mDeBERTa",
    separaCategorias: true,
    categoria: (p) => p.categoria_mdeberta,
    confianca: (p) => p.confianca_mdeberta,
  },
  {
    id: "xlmr",
    nome: "XLM-R large (zero-shot)",
    sigla: "XLM-R",
    separaCategorias: true,
    categoria: (p) => p.categoria_xlmr,
    confianca: (p) => p.confianca_xlmr,
  },
  {
    id: "tupy",
    nome: "TuPy (pré-treinado)",
    sigla: "TuPy",
    separaCategorias: true,
    categoria: (p) => p.categoria_tupy,
    confianca: (p) => p.confianca_tupy,
  },
  {
    id: "hsp",
    nome: "BERTimbau-HSP (só ódio)",
    sigla: "HSP",
    separaCategorias: false,
    categoria: (p) => p.categoria_hsp,
    confianca: (p) => p.confianca_hsp,
  },
];

/** "mDeBERTa racismo 92% · XLM-R neutro 80% · TuPy racismo 88% · HSP ódio 95%". */
export function descreverModelos(
  post: Post,
  formatar: (percentual: number) => string,
): string {
  const partes: string[] = [];

  for (const modelo of MODELOS) {
    const categoria = modelo.categoria(post);
    if (categoria === null || categoria === undefined) continue;

    const confianca = modelo.confianca(post);
    const nome = categoria === "odio" ? "ódio" : categoria;

    partes.push(
      typeof confianca === "number"
        ? `${modelo.sigla} ${nome} ${formatar(confianca * 100)}`
        : `${modelo.sigla} ${nome}`,
    );
  }

  return partes.join(" · ");
}

/** "3 de 4 modelos de acordo", ou null se a API não informou (ou se há um modelo só). */
export function descreverConcordancia(post: Post): string | null {
  if (
    post.concordancia === undefined ||
    post.n_modelos === undefined ||
    post.n_modelos < 2
  )
    return null;

  const apoiam = Math.round(post.concordancia * post.n_modelos);
  return `${apoiam} de ${post.n_modelos} modelos de acordo`;
}

// ------------------------------------------------------------
// Resumo geral
// ------------------------------------------------------------

export interface FatiaCategoria {
  categoria: string;
  total: number;
  pct: number;
}

export interface Resumo {
  total: number;
  /** Posts confirmados como ódio (qualquer categoria). */
  odio: number;
  neutro: number;
  revisar: number;
  /** Posts decididos: concordância mínima entre os modelos, todos confiantes. */
  consenso: number;
  pctOdio: number;
  pctNeutro: number;
  pctRevisar: number;
  pctConsenso: number;
  /** Cada categoria de ódio confirmada, da mais frequente para a menos. */
  porCategoria: FatiaCategoria[];
}

export function calcularResumo(posts: Post[]): Resumo {
  const total = posts.length;
  const contagem = new Map<string, number>();
  let neutro = 0;
  let revisar = 0;
  let consenso = 0;

  for (const post of posts) {
    if (post.status_consenso === "consenso") consenso++;

    if (post.categoria_ia === "neutro") neutro++;
    else if (post.categoria_ia === "revisar") revisar++;
    else
      contagem.set(
        post.categoria_ia,
        (contagem.get(post.categoria_ia) ?? 0) + 1,
      );
  }

  const porCategoria = [...contagem.entries()]
    .map(([categoria, n]) => ({ categoria, total: n, pct: pct(n, total) }))
    .sort((a, b) => b.total - a.total);

  const odio = porCategoria.reduce((soma, fatia) => soma + fatia.total, 0);

  return {
    total,
    odio,
    neutro,
    revisar,
    consenso,
    pctOdio: pct(odio, total),
    pctNeutro: pct(neutro, total),
    pctRevisar: pct(revisar, total),
    pctConsenso: pct(consenso, total),
    porCategoria,
  };
}

// ------------------------------------------------------------
// Por consulta
// ------------------------------------------------------------

export interface LinhaConsulta {
  frase: string;
  /** Texto do gráfico; consultas neutras levam o sufixo "(controle)". */
  rotulo: string;
  /** Categoria que a consulta procurava ("neutro" = controle). */
  categoria: string;
  total: number;
  confirmados: number;
  pct: number;
}

/**
 * Consulta de ódio: o post foi confirmado na categoria que ela procurava?
 * Consulta neutra (controle): algum ódio foi detectado? Aí é falso alarme,
 * e o ideal é perto de 0%.
 */
function confirmada(post: Post): boolean {
  return post.categoria_busca === "neutro"
    ? ehOdio(post.categoria_ia)
    : post.categoria_ia === post.categoria_busca;
}

export function porConsulta(posts: Post[]): LinhaConsulta[] {
  const mapa = new Map<
    string,
    { categoria: string; total: number; confirmados: number }
  >();

  for (const post of posts) {
    const linha = mapa.get(post.frase_busca) ?? {
      categoria: post.categoria_busca,
      total: 0,
      confirmados: 0,
    };
    linha.total++;
    if (confirmada(post)) linha.confirmados++;
    mapa.set(post.frase_busca, linha);
  }

  return (
    [...mapa.entries()]
      .map(([frase, l]) => ({
        frase,
        rotulo: l.categoria === "neutro" ? `${frase} (controle)` : frase,
        categoria: l.categoria,
        total: l.total,
        confirmados: l.confirmados,
        pct: pct(l.confirmados, l.total),
      }))
      // consultas de ódio primeiro, controles por último
      .sort(
        (a, b) =>
          Number(a.categoria === "neutro") - Number(b.categoria === "neutro") ||
          b.pct - a.pct ||
          b.total - a.total,
      )
  );
}

// ------------------------------------------------------------
// Por modelo
// ------------------------------------------------------------

export interface LinhaModelo {
  modelo: string;
  confirmados: number;
  pct: number;
}

/**
 * Entre os posts achados por consultas de ódio, quanto cada modelo, sozinho,
 * confirma na categoria buscada (e o consenso). Só entram modelos presentes
 * nos dados; o HSP não escolhe categoria, então fica de fora (mas vota).
 */
export function porModelo(posts: Post[]): LinhaModelo[] {
  const base = posts.filter((p) => p.categoria_busca !== "neutro");
  const total = base.length;

  const linhas: LinhaModelo[] = MODELOS.filter(
    (m) => m.separaCategorias && base.some((p) => m.categoria(p) !== undefined),
  ).map((m) => {
    const confirmados = base.filter(
      (p) => m.categoria(p) === p.categoria_busca,
    ).length;
    return { modelo: m.nome, confirmados, pct: pct(confirmados, total) };
  });

  const consenso = base.filter(
    (p) => p.categoria_ia === p.categoria_busca,
  ).length;
  linhas.push({
    modelo: "Consenso dos modelos",
    confirmados: consenso,
    pct: pct(consenso, total),
  });

  return linhas;
}

// ------------------------------------------------------------
// Lista
// ------------------------------------------------------------

/** Categorias de ódio presentes nos posts confirmados, da mais frequente. */
export function categoriasConfirmadas(posts: Post[]): string[] {
  return calcularResumo(posts).porCategoria.map((f) => f.categoria);
}

export function filtrarPosts(
  posts: Post[],
  filtro: FiltroLista,
  categoria = "todas",
): Post[] {
  let lista = posts.filter((p) =>
    filtro === "todos"
      ? true
      : filtro === "revisar"
        ? p.revisar
        : ehOdio(p.categoria_ia),
  );

  if (categoria !== "todas")
    lista = lista.filter((p) => p.categoria_ia === categoria);

  // Mais confiantes primeiro.
  return lista.sort((a, b) => b.confianca_categoria - a.confianca_categoria);
}
