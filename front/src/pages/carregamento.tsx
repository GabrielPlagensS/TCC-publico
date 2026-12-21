import { sair, MODO_DEMONSTRACAO } from "../service/api";
import { useEffect, useRef } from "react";
import type { EstadoBusca } from "../service/tipos";

interface Props {
  /** null até a primeira resposta da API. */
  estado: EstadoBusca | null;
  escopo: string;
  aoCancelar: () => void;
}

/** Tela cheia mostrada enquanto a busca roda. Só existe enquanto carregando. */
export function TelaCarregamento({ estado, escopo, aoCancelar }: Props) {
  const botaoCancelar = useRef<HTMLButtonElement>(null);

  // O foco vai para "Cancelar" ao abrir (o resto da página fica inerte).
  useEffect(() => {
    botaoCancelar.current?.focus();
  }, []);

  const progresso = Math.max(0, Math.min(100, estado?.progresso ?? 0));
  const coletados = estado?.coletados ?? 0;
  const recentes = estado?.recentes ?? [];
  const etapa = estado?.etapa ?? "Iniciando...";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="car-titulo"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
    >
      <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl dark:bg-slate-900">
        <div className="flex items-center gap-4">
          <svg
            className="h-10 w-10 shrink-0 animate-spin text-rose-600 motion-reduce:animate-none"
            viewBox="0 0 24 24"
            fill="none"
            aria-hidden="true"
          >
            <circle
              cx="12"
              cy="12"
              r="10"
              stroke="currentColor"
              strokeWidth="4"
              className="opacity-20"
            />
            <path
              d="M22 12a10 10 0 0 0-10-10"
              stroke="currentColor"
              strokeWidth="4"
              strokeLinecap="round"
            />
          </svg>

          <div className="min-w-0">
            <h2 id="car-titulo" className="text-lg font-semibold">
              Buscando tweets
            </h2>
            <p
              className="text-xs text-slate-500 dark:text-slate-400"
              title={escopo}
            >
              {escopo}
            </p>
            <p
              className="break-words text-sm text-slate-600 dark:text-slate-400"
              aria-live="polite"
            >
              {etapa}
            </p>
          </div>
        </div>

        <div className="mt-5">
          <div className="flex justify-between text-xs font-medium text-slate-600 dark:text-slate-400">
            <span>
              {coletados === 1
                ? "1 post coletado"
                : `${coletados} posts coletados`}
            </span>
            <span>{Math.round(progresso)}%</span>
          </div>
          <div
            role="progressbar"
            aria-label="Progresso da busca"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progresso)}
            className="mt-1 h-2.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700"
          >
            <div
              className="h-full rounded-full bg-rose-600 transition-[width] duration-500"
              style={{ width: `${progresso}%` }}
            />
          </div>
        </div>

        {/* Posts chegando em tempo real (ou esqueleto enquanto não chegam) */}
        <div className="mt-5">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Últimos posts coletados
          </p>
          <ul className="mt-2 space-y-2" aria-live="off">
            {recentes.length === 0
              ? [0, 1, 2].map((i) => (
                  <li
                    key={i}
                    className="h-9 animate-pulse rounded-lg bg-slate-100 motion-reduce:animate-none dark:bg-slate-800"
                  />
                ))
              : recentes.map((texto, i) => (
                  // textContent via React: o texto vem do X e não é confiável
                  <li
                    key={`${i}-${texto}`}
                    className="truncate rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  >
                    {texto}
                  </li>
                ))}
          </ul>
        </div>

        {estado?.status === "classificando" && (
          <p className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200">
            Na primeira classificação os modelos de IA são carregados, o que
            pode demorar vários minutos.
          </p>
        )}

        <div className="mt-6 flex justify-end">
          {!MODO_DEMONSTRACAO && (
            <button type="button" onClick={sair} className="mr-5 text-sm font-medium">
              Sair do monitor
            </button>
          )}
          <button
            ref={botaoCancelar}
            type="button"
            onClick={aoCancelar}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            Cancelar busca
          </button>
        </div>
      </div>
    </div>
  );
}
