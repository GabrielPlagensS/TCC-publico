import type { RefObject } from "react";

interface Props {
  demo: boolean;
  ocupado: boolean;
  podeBaixar: boolean;
  aoBuscar: () => void;
  aoBaixar: () => void;
  refBuscar: RefObject<HTMLButtonElement | null>;
}

export function Cabecalho({
  demo,
  ocupado,
  podeBaixar,
  aoBuscar,
  aoBaixar,
  refBuscar,
}: Props) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-100 px-4 py-3 dark:border-slate-800 dark:bg-slate-900">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">
          Monitor de discurso de ódio
        </h1>
        {demo && (
          <p className="mt-1 w-fit rounded-md bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900 dark:bg-amber-950 dark:text-amber-200">
            Modo demonstração: dados simulados, nada é buscado no X.
          </p>
        )}
      </div>

      <div className="flex items-center gap-3">
        <button
          ref={refBuscar}
          type="button"
          disabled={ocupado}
          onClick={aoBuscar}
          className="rounded-lg bg-rose-600 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-rose-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-600 disabled:cursor-not-allowed disabled:opacity-60"
        >
          Buscar tweets
        </button>

        <button
          type="button"
          disabled={!podeBaixar}
          onClick={aoBaixar}
          title={
            podeBaixar
              ? "Baixar os tweets da última busca (CSV)"
              : "Disponível depois de uma busca"
          }
          className="rounded-lg bg-emerald-600 px-5 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-emerald-600"
        >
          Baixar tweets
        </button>
      </div>
    </header>
  );
}
