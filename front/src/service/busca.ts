/**
 * Estado da busca e seu orquestrador, sem React (para poderem ser testados).
 * O hook useBusca (hooks.ts) só liga isto ao React.
 */

import { aguardarBusca, cancelarBusca, iniciarBusca } from "./api";
import type { EstadoBusca, Post } from "./tipos";

export interface EstadoApp {
  carregando: boolean;
  /** Último estado devolvido pela API durante a busca. */
  progresso: EstadoBusca | null;
  erro: string | null;
  /** Posts da última busca concluída (mantidos se a seguinte falhar). */
  posts: Post[];
  /** Quantas buscas já concluíram; serve de chave para reiniciar filtros da lista. */
  rodada: number;
  /** Texto da tela de carregamento: "Racismo · 30 posts por consulta · ...". */
  escopo: string;
}

export const ESTADO_INICIAL: EstadoApp = {
  carregando: false,
  progresso: null,
  erro: null,
  posts: [],
  rodada: 0,
  escopo: "",
};

export type Acao =
  | { tipo: "iniciou"; escopo: string }
  | { tipo: "progresso"; estado: EstadoBusca }
  | { tipo: "concluiu"; posts: Post[] }
  | { tipo: "falhou"; mensagem: string }
  | { tipo: "cancelou" };

export function reduzir(estado: EstadoApp, acao: Acao): EstadoApp {
  switch (acao.tipo) {
    case "iniciou":
      return {
        ...estado,
        carregando: true,
        progresso: null,
        erro: null,
        escopo: acao.escopo,
      };

    case "progresso":
      // Uma atualização atrasada, depois de cancelar, não pode reabrir nada.
      return estado.carregando ? { ...estado, progresso: acao.estado } : estado;

    case "concluiu":
      return {
        ...estado,
        carregando: false,
        progresso: null,
        posts: acao.posts,
        rodada: estado.rodada + 1,
      };

    case "falhou":
      return {
        ...estado,
        carregando: false,
        progresso: null,
        erro: acao.mensagem,
      };

    case "cancelou":
      return { ...estado, carregando: false, progresso: null };
  }
}

export interface ParametrosBusca {
  /** Posts por consulta. */
  quantidade: number;
  categorias: string[];
  modelos: string[];
}

export interface DependenciasBusca {
  iniciarBusca: typeof iniciarBusca;
  aguardarBusca: typeof aguardarBusca;
  cancelarBusca: typeof cancelarBusca;
}

const DEPENDENCIAS_PADRAO: DependenciasBusca = {
  iniciarBusca,
  aguardarBusca,
  cancelarBusca,
};

export function ehCancelamento(erro: unknown): boolean {
  return erro instanceof DOMException && erro.name === "AbortError";
}

/**
 * Cria a busca, acompanha o progresso e despacha o desfecho (concluiu, falhou
 * ou cancelou). Nunca lança: todo erro vira uma ação.
 */
export async function executarBusca(
  parametros: ParametrosBusca,
  despachar: (acao: Acao) => void,
  sinal: AbortSignal,
  aoCriar: (id: string) => void,
  deps: DependenciasBusca = DEPENDENCIAS_PADRAO,
): Promise<void> {
  try {
    const id = await deps.iniciarBusca(
      parametros.quantidade,
      parametros.categorias,
      parametros.modelos,
    );
    aoCriar(id);

    // Cancelou antes de a API devolver o id: a busca já existe no servidor e
    // precisa ser cancelada lá, senão a próxima recebe "já existe uma busca".
    if (sinal.aborted) {
      await deps.cancelarBusca(id).catch(() => undefined);
      despachar({ tipo: "cancelou" });
      return;
    }

    const final = await deps.aguardarBusca(
      id,
      (estado) => despachar({ tipo: "progresso", estado }),
      sinal,
    );

    if (final.status === "concluida") {
      despachar({ tipo: "concluiu", posts: final.posts });
    } else if (final.status === "erro") {
      despachar({
        tipo: "falhou",
        mensagem: final.erro ?? "A busca falhou por um motivo desconhecido.",
      });
    } else {
      despachar({ tipo: "cancelou" });
    }
  } catch (erro) {
    despachar(
      ehCancelamento(erro)
        ? { tipo: "cancelou" }
        : {
            tipo: "falhou",
            mensagem: erro instanceof Error ? erro.message : "Erro inesperado.",
          },
    );
  }
}
