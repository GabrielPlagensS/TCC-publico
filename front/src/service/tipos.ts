export type StatusBusca =
  | "pendente"
  | "coletando"
  | "classificando"
  | "concluida"
  | "erro"
  | "cancelada";

export const STATUS_FINAIS: readonly StatusBusca[] = [
  "concluida",
  "erro",
  "cancelada",
];

/** Tipos de busca que a pessoa pode escolher (mesmos ids da API Python). */
export const CATEGORIAS_BUSCA = [
  { id: "racismo", nome: "Racismo" },
  { id: "misoginia", nome: "Misoginia" },
  { id: "capacitismo", nome: "Capacitismo" },
  { id: "intolerância religiosa", nome: "Intolerância religiosa" },
] as const;

export function nomeDaCategoria(id: string): string {
  return CATEGORIAS_BUSCA.find((c) => c.id === id)?.nome ?? id;
}

/** "neutro" e "revisar" não são ódio; qualquer outra categoria é. */
export function ehOdio(categoria: string): boolean {
  return categoria !== "" && categoria !== "neutro" && categoria !== "revisar";
}

/** Modelos de IA que a pessoa pode escolher (mesmos ids da API Python). */
export const MODELOS_IA = [
  { id: "mdeberta", nome: "mDeBERTa", detalhe: "zero-shot", separa: true },
  { id: "xlmr", nome: "XLM-R large", detalhe: "zero-shot", separa: true },
  { id: "tupy", nome: "TuPy", detalhe: "pré-treinado", separa: true },
  {
    id: "hsp",
    nome: "BERTimbau-HSP",
    detalhe: "pré-treinado · só ódio",
    separa: false,
  },
] as const;

/** Modelos que escolhem a categoria; o HSP sozinho só diz se há ódio. */
export const MODELOS_QUE_SEPARAM: readonly string[] = MODELOS_IA.filter(
  (m) => m.separa,
).map((m) => m.id);

export function nomeDoModelo(id: string): string {
  return MODELOS_IA.find((m) => m.id === id)?.nome ?? id;
}

/** Um post coletado e classificado (mesmos campos que a API devolve). */
export interface Post {
  id: number;
  texto: string;
  url: string | null;
  post_id: string | null;
  /** Consulta que o encontrou e a categoria que ela procurava ("neutro" = controle). */
  frase_busca: string;
  categoria_busca: string;
  /** Decisão final: uma categoria, "neutro" ou "revisar" (modelos não concordaram). */
  categoria_ia: string;
  confianca_categoria: number;
  status_consenso: string;
  revisar: boolean;
  /** Fração dos modelos que apoiam a decisão (0 a 1) e quantos modelos votaram. */
  concordancia?: number;
  n_modelos?: number;

  // Um bloco por modelo. Opcionais: MODELOS_ATIVOS pode desligar alguns.
  categoria_mdeberta?: string | null;
  confianca_mdeberta?: number;
  p_racismo_mdeberta?: number | null;
  categoria_xlmr?: string | null;
  confianca_xlmr?: number;
  p_racismo_xlmr?: number | null;
  categoria_tupy?: string | null;
  confianca_tupy?: number;
  p_racismo_tupy?: number | null;
  /** Modelo só de ódio: categoria "odio" ou "neutro"; não separa categorias. */
  categoria_hsp?: string | null;
  confianca_hsp?: number;
  p_odio_hsp?: number | null;
}

export interface EstadoBusca {
  id: string;
  /** Tipos de busca pedidos. */
  categorias: string[];
  /** Modelos de IA usados. */
  modelos: string[];
  status: StatusBusca;
  etapa: string;
  /** 0 a 100 */
  progresso: number;
  coletados: number;
  /** Últimos textos coletados, para a tela de carregamento. */
  recentes: string[];
  posts: Post[];
  erro: string | null;
}

export type FiltroLista = "confirmados" | "revisar" | "todos";
