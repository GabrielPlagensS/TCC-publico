/**
 * Modo demonstração (npm run dev): simula a API para você ver a
 * interface sem Brave, sem modelos e sem acessar o X.
 * Os textos são fictícios e marcados como "[exemplo simulado]".
 */

import type { EstadoBusca, Post } from "./tipos";

/** Duração da busca simulada; VITE_MOCK_DURACAO_MS permite encurtá-la (testes). */
const DURACAO_MS = Number(import.meta.env.VITE_MOCK_DURACAO_MS) || 9000;
const MAX_POR_CONSULTA = 40;

// Espelha src/consultas.py (só os nomes).
const CONSULTAS_ODIO: Record<string, string[]> = {
  racismo: [
    "generalização estereotipada",
    "referência à escravidão",
    "insulto ao cabelo",
    "cotas",
  ],
  misoginia: ["lugar de mulher", "desprezo e ofensa", "culpabilização"],
  capacitismo: ["insulto com deficiência", "desqualificação"],
  "intolerância religiosa": ["religiões de matriz africana", "ataque a fiéis"],
};
const NEUTRAS_GERAIS = ["cotidiano", "esporte"];
const NEUTRAS_ESPECIFICAS: Record<string, string> = {
  racismo: "orgulho e cultura",
  misoginia: "mulheres em destaque",
  capacitismo: "inclusão e acessibilidade",
  "intolerância religiosa": "fé e diversidade",
};

interface ConsultaMock {
  frase: string;
  /** "neutro" = controle */
  categoria: string;
}

function montarConsultas(categorias: string[]): ConsultaMock[] {
  const lista: ConsultaMock[] = [];

  for (const categoria of categorias) {
    for (const frase of CONSULTAS_ODIO[categoria] ?? [])
      lista.push({ frase, categoria });
  }
  for (const frase of NEUTRAS_GERAIS)
    lista.push({ frase, categoria: "neutro" });
  for (const categoria of categorias) {
    const frase = NEUTRAS_ESPECIFICAS[categoria];
    if (frase) lista.push({ frase, categoria: "neutro" });
  }

  return lista;
}

interface Sessao {
  inicio: number;
  cancelada: boolean;
  categorias: string[];
  modelos: string[];
  consultas: ConsultaMock[];
  posts: Post[];
}

const sessoes = new Map<string, Sessao>();

/** Gerador pseudoaleatório com semente (mulberry32): resultados estáveis. */
function gerador(semente: number): () => number {
  let estado = semente;
  return () => {
    estado = (estado + 0x6d2b79f5) | 0;
    let t = Math.imul(estado ^ (estado >>> 15), 1 | estado);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gerarPosts(
  consultas: ConsultaMock[],
  categorias: string[],
  modelos: string[],
  porConsulta: number,
): Post[] {
  const sorteio = gerador(42);
  const tem = (id: string) => modelos.includes(id);
  const n_modelos = modelos.length;
  const n = Math.min(porConsulta, MAX_POR_CONSULTA);
  const posts: Post[] = [];

  const sortearOdio = () =>
    categorias[Math.floor(sorteio() * categorias.length)] ?? "racismo";

  for (const consulta of consultas) {
    const controle = consulta.categoria === "neutro";

    // categoria de ódio "em jogo" nesta consulta
    const alvo = controle ? (categorias[0] ?? "racismo") : consulta.categoria;
    const outra =
      categorias.find((c) => c !== alvo) ??
      (alvo === "racismo" ? "misoginia" : "racismo");

    for (let k = 1; k <= n; k++) {
      const r = sorteio();

      const categoria = controle
        ? r < 0.92
          ? "neutro"
          : r < 0.96
            ? "revisar"
            : sortearOdio()
        : r < 0.55
          ? alvo
          : r < 0.7
            ? "neutro"
            : r < 0.78
              ? outra
              : "revisar";

      const revisar = categoria === "revisar";
      const id = posts.length + 1;

      // quantos modelos apoiam a decisão (com 1 modelo só, o próprio)
      const apoiam =
        n_modelos === 1
          ? 1
          : revisar
            ? Math.max(1, Math.floor(n_modelos / 2))
            : n_modelos === 2
              ? 2
              : sorteio() < 0.7
                ? n_modelos
                : n_modelos - 1;

      posts.push({
        id,
        texto: `[exemplo simulado] Post ${id} da consulta «${consulta.frase}». Conteúdo fictício só para demonstrar a interface.`,
        url: null,
        post_id: null,
        frase_busca: consulta.frase,
        categoria_busca: consulta.categoria,
        categoria_ia: categoria,
        confianca_categoria: revisar ? 0 : 0.6 + sorteio() * 0.39,
        status_consenso: revisar
          ? n_modelos > 1 && sorteio() < 0.6
            ? "divergente"
            : "consenso_fraco"
          : "consenso",
        revisar,
        n_modelos,
        concordancia: apoiam / n_modelos,
        // Só os modelos escolhidos geram colunas. Os zero-shot costumam "ver
        // ódio" a mais (o XLM-R mais ainda); o TuPy é mais conservador.
        ...(tem("mdeberta") && {
          categoria_mdeberta:
            revisar || (categoria === "neutro" && sorteio() < 0.12)
              ? alvo
              : categoria,
          confianca_mdeberta: 0.55 + sorteio() * 0.4,
          p_racismo_mdeberta:
            categoria === "racismo" ? 0.6 + sorteio() * 0.39 : sorteio() * 0.4,
        }),
        ...(tem("xlmr") && {
          categoria_xlmr: revisar
            ? "neutro"
            : categoria === "neutro" && sorteio() < 0.18
              ? alvo
              : categoria,
          confianca_xlmr: 0.5 + sorteio() * 0.45,
          p_racismo_xlmr:
            categoria === "racismo"
              ? 0.55 + sorteio() * 0.44
              : sorteio() * 0.45,
        }),
        ...(tem("tupy") && {
          categoria_tupy: revisar ? "neutro" : categoria,
          confianca_tupy: 0.55 + sorteio() * 0.4,
          p_racismo_tupy:
            categoria === "racismo" ? 0.6 + sorteio() * 0.39 : sorteio() * 0.3,
        }),
        ...(tem("hsp") && {
          categoria_hsp: categoria === "neutro" ? "neutro" : "odio",
          confianca_hsp: 0.6 + sorteio() * 0.39,
          p_odio_hsp:
            categoria === "neutro" ? sorteio() * 0.3 : 0.6 + sorteio() * 0.39,
        }),
      });
    }
  }

  return posts;
}

const atraso = (ms: number) =>
  new Promise((resolver) => setTimeout(resolver, ms));

export function iniciar(
  porConsulta: number,
  categorias: string[],
  modelos: string[],
): string {
  const id = `mock-${Date.now().toString(36)}`;
  const consultas = montarConsultas(categorias);

  sessoes.set(id, {
    inicio: Date.now(),
    cancelada: false,
    categorias,
    modelos,
    consultas,
    posts: gerarPosts(consultas, categorias, modelos, porConsulta),
  });

  return id;
}

export function cancelar(id: string): void {
  const sessao = sessoes.get(id);
  if (sessao) sessao.cancelada = true;
}

export async function consultar(id: string): Promise<EstadoBusca> {
  await atraso(120); // latência de rede simulada

  const sessao = sessoes.get(id);
  if (!sessao) throw new Error("Busca simulada não encontrada.");

  const base = {
    id,
    categorias: sessao.categorias,
    modelos: sessao.modelos,
    erro: null,
    posts: [] as Post[],
  };

  if (sessao.cancelada) {
    return {
      ...base,
      status: "cancelada",
      etapa: "Busca cancelada",
      progresso: 0,
      coletados: 0,
      recentes: [],
    };
  }

  const t = Math.min((Date.now() - sessao.inicio) / DURACAO_MS, 1);
  const total = sessao.posts.length;
  const consultas = sessao.consultas;

  if (t < 0.08) {
    return {
      ...base,
      status: "coletando",
      progresso: 0,
      coletados: 0,
      recentes: [],
      etapa: "Conectando ao Brave e verificando o login no X...",
    };
  }

  if (t < 0.6) {
    const avanco = (t - 0.08) / 0.52;
    const coletados = Math.floor(total * avanco);
    const indice = Math.min(
      Math.floor(avanco * consultas.length),
      consultas.length - 1,
    );

    return {
      ...base,
      status: "coletando",
      coletados,
      progresso: 60 * avanco,
      etapa: `Coletando: ${consultas[indice]?.frase ?? ""} (${indice + 1}/${consultas.length})`,
      recentes: sessao.posts
        .slice(Math.max(0, coletados - 5), coletados)
        .map((p) => p.texto),
    };
  }

  if (t < 1) {
    const avanco = (t - 0.6) / 0.4;
    return {
      ...base,
      status: "classificando",
      coletados: total,
      progresso: 60 + 38 * avanco,
      etapa: `Classificando com os modelos de IA (${Math.floor(total * avanco)}/${total})`,
      recentes: sessao.posts.slice(-5).map((p) => p.texto),
    };
  }

  return {
    ...base,
    status: "concluida",
    etapa: "Concluído",
    progresso: 100,
    coletados: total,
    recentes: [],
    posts: sessao.posts,
  };
}
