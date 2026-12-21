import {
  useCallback,
  useEffect,
  useReducer,
  useRef,
  useSyncExternalStore,
} from "react";
import { cancelarBusca } from "./api";
import { ESTADO_INICIAL, executarBusca, reduzir } from "./busca";
import type { ParametrosBusca } from "./busca";

/** Liga o estado da busca (busca.ts) ao React. */
export function useBusca() {
  const [estado, despachar] = useReducer(reduzir, ESTADO_INICIAL);
  const controlador = useRef<AbortController | null>(null);
  const idAtual = useRef<string | null>(null);

  const iniciar = useCallback((parametros: ParametrosBusca, escopo: string) => {
    if (controlador.current) return; // já há uma busca em andamento (duplo clique)

    const meu = new AbortController();
    controlador.current = meu;
    idAtual.current = null;

    despachar({ tipo: "iniciou", escopo });

    void executarBusca(parametros, despachar, meu.signal, (id) => {
      idAtual.current = id;
    }).finally(() => {
      if (controlador.current === meu) {
        controlador.current = null;
        idAtual.current = null;
      }
    });
  }, []);

  const cancelar = useCallback(() => {
    controlador.current?.abort();

    const id = idAtual.current;
    if (id) {
      // Melhor esforço: avisa a API para parar a coleta.
      cancelarBusca(id).catch(() => undefined);
    }
  }, []);

  // Ao desmontar, interrompe o acompanhamento.
  useEffect(() => () => controlador.current?.abort(), []);

  return { estado, iniciar, cancelar };
}

const CONSULTA_ESCURO = "(prefers-color-scheme: dark)";

function assinarEsquema(aoMudar: () => void): () => void {
  const consulta = window.matchMedia(CONSULTA_ESCURO);
  consulta.addEventListener("change", aoMudar);
  return () => consulta.removeEventListener("change", aoMudar);
}

/** true no tema escuro. Os gráficos dependem disto para redesenhar com as cores certas. */
export function useEsquemaEscuro(): boolean {
  return useSyncExternalStore(
    assinarEsquema,
    () => window.matchMedia(CONSULTA_ESCURO).matches,
    () => false,
  );
}
