import * as mock from "./mock";
import { STATUS_FINAIS } from "./tipos";
import type { EstadoBusca } from "./tipos";

const USAR_MOCK = import.meta.env.VITE_USAR_MOCK !== "false";
const INTERVALO_MS = 1000;
const FALHAS_SEGUIDAS_MAX = 3;

export const MODO_DEMONSTRACAO = USAR_MOCK;

export class ErroApi extends Error {}

let chave = "";
const ouvintes = new Set<() => void>();
export const autenticado = () => USAR_MOCK || !!chave;
export function observarSessao(fn: () => void) {
  ouvintes.add(fn);
  return () => { ouvintes.delete(fn); };
}

function definirSessao(valor: string) {
  chave = valor;
  ouvintes.forEach((fn) => fn());
}

export async function entrar(segredo: string) {
  const resposta = await fetch("/api/entrar", {
    method: "POST",
    headers: { Authorization: "Bearer " + segredo.trim() },
    cache: "no-store", redirect: "error", signal: AbortSignal.timeout(10000),
  });
  if (resposta.status === 429) {
    const espera = resposta.headers.get("Retry-After") || "60";
    throw new ErroApi("Muitas tentativas. Aguarde " + espera + " segundos.");
  }
  if (resposta.status === 401) throw new ErroApi("Chave incorreta.");
  if (!resposta.ok) throw new ErroApi("Não foi possível iniciar a sessão.");
  const { token } = await resposta.json();
  if (typeof token !== "string" || !token) throw new ErroApi("Resposta inválida.");
  definirSessao(token);
}

export function sair() {
  if (!chave) return;
  const token = chave;
  definirSessao("");
  void fetch("/api/sair", {
    method: "POST", headers: { Authorization: "Bearer " + token },
    keepalive: true, redirect: "error", cache: "no-store",
  }).catch(() => undefined);
}

export function limparCookies() {
  return pedir("/api/cookies", { method: "DELETE" });
}

export function acompanharAtividade() {
  if (USAR_MOCK || !chave) return;
  const limite = 30 * 60 * 1000;
  let ultima = Date.now();
  let enviada = ultima;
  const verificar = () => {
    if (Date.now() - ultima >= limite) sair();
  };
  const atividade = (evento: Event) => {
    verificar();
    if (!chave || !evento.isTrusted) return;
    ultima = Date.now();
  };
  const timer = window.setInterval(() => {
    verificar();
    if (chave && enviada < ultima) {
      enviada = ultima;
      const atual = chave;
      void pedir("/api/atividade", { method: "POST" }).catch(() => {
        if (atual === chave) sair();
      });
    }
  }, 1000);
  // Confere revogação por outra aba sem renovar o prazo de inatividade.
  const conferir = window.setInterval(() => {
    if (chave) void pedir("/api/saude").catch(() => undefined);
  }, 15000);
  const eventos = ["pointerdown", "keydown", "wheel", "touchstart"];
  eventos.forEach((e) => window.addEventListener(e, atividade, { passive: true }));
  window.addEventListener("pagehide", sair);
  document.addEventListener("visibilitychange", verificar);
  return () => {
    window.clearInterval(timer);
    window.clearInterval(conferir);
    eventos.forEach((e) => window.removeEventListener(e, atividade));
    window.removeEventListener("pagehide", sair);
    document.removeEventListener("visibilitychange", verificar);
  };
}

async function pedir<T>(url: string, init?: RequestInit): Promise<T> {
  if (!chave) throw new ErroApi("Entre novamente.");
  const anterior = chave;
  const headers = new Headers(init?.headers);
  headers.set("Authorization", "Bearer " + chave);
  let resposta: Response;

  try {
    resposta = await fetch(url, { ...init, headers, redirect: "error", cache: "no-store" });
  } catch {
    throw new ErroApi(
      "Não consegui falar com a API local. Ela está rodando? (python src/api.py)",
    );
  }

  if (resposta.status === 401) {
    if (anterior === chave) definirSessao("");
    throw new ErroApi("Chave inválida ou expirada. Tente novamente com a chave do terminal.");
  }

  if (!resposta.ok) {
    let detalhe = `Erro ${resposta.status} da API.`;

    try {
      const corpo: unknown = await resposta.json();
      if (
        corpo &&
        typeof corpo === "object" &&
        "detail" in corpo &&
        typeof corpo.detail === "string"
      ) {
        detalhe = corpo.detail;
      }
    } catch {
      // corpo sem JSON: fica a mensagem padrão
    }

    // 404 genérico ("Not Found") = a rota /api não existe neste servidor:
    // API parada, outra porta, ou front aberto por `vite preview` (sem proxy).
    if (
      resposta.status === 404 &&
      (detalhe === "Not Found" || detalhe.startsWith("Erro 404"))
    ) {
      detalhe =
        "A API não respondeu em /api. Confirme que `python src/api.py` está rodando " +
        "e que a interface foi aberta com `npm run dev` (o `npm run preview` não tem proxy).";
    }

    throw new ErroApi(detalhe);
  }

  return (await resposta.json()) as T;
}

/** Inicia a busca; `quantidade` = posts por consulta. Devolve o id. */
export async function iniciarBusca(
  quantidade: number,
  categorias: string[],
  modelos: string[],
): Promise<string> {
  if (USAR_MOCK) return mock.iniciar(quantidade, categorias, modelos);

  const { id } = await pedir<{ id: string }>("/api/buscas", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ quantidade, categorias, modelos }),
  });

  return id;
}

export function consultarBusca(id: string): Promise<EstadoBusca> {
  return USAR_MOCK
    ? mock.consultar(id)
    : pedir<EstadoBusca>(`/api/buscas/${encodeURIComponent(id)}`);
}

export async function cancelarBusca(id: string): Promise<void> {
  if (USAR_MOCK) {
    mock.cancelar(id);
    return;
  }

  await pedir<unknown>(`/api/buscas/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
}

function pausa(ms: number, sinal: AbortSignal): Promise<void> {
  return new Promise((resolver, rejeitar) => {
    const cancelado = () => {
      clearTimeout(temporizador);
      rejeitar(new DOMException("Cancelado", "AbortError"));
    };
    const temporizador = setTimeout(() => {
      sinal.removeEventListener("abort", cancelado);
      resolver();
    }, ms);
    sinal.addEventListener("abort", cancelado, { once: true });
  });
}

/**
 * Consulta o progresso a cada segundo até a busca terminar.
 * Tolera falhas de rede isoladas; desiste após três seguidas.
 */
export async function aguardarBusca(
  id: string,
  aoAtualizar: (estado: EstadoBusca) => void,
  sinal: AbortSignal,
): Promise<EstadoBusca> {
  let falhas = 0;

  for (;;) {
    if (sinal.aborted) throw new DOMException("Cancelado", "AbortError");

    try {
      const estado = await consultarBusca(id);
      falhas = 0;
      aoAtualizar(estado);

      if (STATUS_FINAIS.includes(estado.status)) return estado;
    } catch (erro) {
      falhas++;
      if (falhas >= FALHAS_SEGUIDAS_MAX) throw erro;
    }

    await pausa(INTERVALO_MS, sinal);
  }
}
