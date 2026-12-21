import { useMemo, useState } from "react";
import type { ChangeEvent } from "react";
import { categoriasConfirmadas, filtrarPosts } from "../service/estatistica";
import { ehOdio, nomeDaCategoria } from "../service/tipos";
import type { FiltroLista, Post } from "../service/tipos";
import { CartaoTweet } from "./CartaoTweet";

const PAGINA = 20;

const FILTROS: ReadonlyArray<{ id: FiltroLista; rotulo: string }> = [
  { id: "confirmados", rotulo: "Confirmados" },
  { id: "revisar", rotulo: "Para revisão" },
  { id: "todos", rotulo: "Todos" },
];

const NOMES_FILTRO: Record<FiltroLista, string> = {
  confirmados: "confirmados como ódio",
  revisar: "para revisão",
  todos: "no total",
};

const FILTRO_BASE =
  "rounded-full border border-slate-300 px-3 py-1 text-sm dark:border-slate-700";
const FILTRO_ATIVO =
  "bg-slate-900 text-white dark:bg-white dark:text-slate-900";
const FILTRO_INATIVO =
  "bg-white text-slate-700 dark:bg-slate-800 dark:text-slate-200";

/** Lista de tweets com filtros e paginação. Use `key` para reiniciar os filtros a cada busca. */
export function ListaTweets({ posts }: { posts: Post[] }) {
  const [filtro, setFiltro] = useState<FiltroLista>(() =>
    posts.some((p) => ehOdio(p.categoria_ia)) ? "confirmados" : "todos",
  );
  const [categoria, setCategoria] = useState("todas");
  const [limite, setLimite] = useState(PAGINA);

  const presentes = useMemo(() => categoriasConfirmadas(posts), [posts]);
  const todos = useMemo(
    () => filtrarPosts(posts, filtro, categoria),
    [posts, filtro, categoria],
  );
  const visiveis = todos.slice(0, limite);

  const escolherFiltro = (novo: FiltroLista) => {
    setFiltro(novo);
    setLimite(PAGINA);
  };

  return (
    <section aria-labelledby="titulo-lista">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 id="titulo-lista" className="text-lg font-semibold">
          Tweets
        </h3>

        <div className="flex flex-wrap items-center gap-2">
          {/* Só vale a pena escolher quando há mais de uma categoria confirmada. */}
          {presentes.length >= 2 && (
            <select
              aria-label="Filtrar por categoria"
              value={categoria}
              onChange={(e: ChangeEvent<HTMLSelectElement>) => {
                setCategoria(e.target.value);
                setLimite(PAGINA);
              }}
              className="rounded-full border border-slate-300 bg-white px-3 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="todas">Todas as categorias</option>
              {presentes.map((c) => (
                <option key={c} value={c}>
                  {nomeDaCategoria(c)}
                </option>
              ))}
            </select>
          )}

          <div className="flex gap-2" role="group" aria-label="Filtrar tweets">
            {FILTROS.map((f) => (
              <button
                key={f.id}
                type="button"
                aria-pressed={filtro === f.id}
                onClick={() => escolherFiltro(f.id)}
                className={`${FILTRO_BASE} ${filtro === f.id ? FILTRO_ATIVO : FILTRO_INATIVO}`}
              >
                {f.rotulo}
              </button>
            ))}
          </div>
        </div>
      </div>

      <p
        className="mt-2 text-sm text-slate-600 dark:text-slate-400"
        aria-live="polite"
      >
        {todos.length === 0
          ? "Nenhum tweet neste filtro."
          : `Mostrando ${visiveis.length} de ${todos.length} ${NOMES_FILTRO[filtro]}.`}
      </p>

      <div className="mt-4 space-y-3">
        {visiveis.map((post) => (
          <CartaoTweet key={post.id} post={post} />
        ))}
      </div>

      {visiveis.length < todos.length && (
        <div className="mt-4 text-center">
          <button
            type="button"
            onClick={() => setLimite((atual) => atual + PAGINA)}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            Mostrar mais
          </button>
        </div>
      )}
    </section>
  );
}
