import { porcento } from "../service/formatar";
import type { Resumo } from "../service/estatistica";
import { ehOdio, nomeDaCategoria } from "../service/tipos";
import type { Post } from "../service/tipos";

interface Props {
  posts: Post[];
  resumo: Resumo;
}

const ROTULO = "text-xs font-medium uppercase tracking-wide";
const CARTAO =
  "rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900";

export function Indicadores({ posts, resumo }: Props) {
  // Uma só categoria buscada -> "Confirmados como racismo"; várias -> "Ódio confirmado".
  const buscadas = [
    ...new Set(posts.map((p) => p.categoria_busca).filter(ehOdio)),
  ];
  const tituloOdio =
    buscadas.length === 1
      ? `Confirmados como ${nomeDaCategoria(buscadas[0] ?? "").toLowerCase()}`
      : "Ódio confirmado";

  // Com um modelo só não há "concordância": o que conta é a confiança dele.
  const umModelo = posts[0]?.n_modelos === 1;

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <article className={CARTAO}>
        <p className={`${ROTULO} text-slate-500 dark:text-slate-400`}>
          Posts coletados
        </p>
        <p className="mt-2 text-3xl font-semibold">{resumo.total}</p>
      </article>

      <article className="rounded-xl border border-rose-200 bg-rose-50 p-4 dark:border-rose-900 dark:bg-rose-950">
        <p className={`${ROTULO} text-rose-800 dark:text-rose-300`}>
          {tituloOdio}
        </p>
        <p className="mt-2 text-3xl font-semibold text-rose-700 dark:text-rose-200">
          {porcento(resumo.pctOdio)}
        </p>
        <p className="mt-1 text-xs text-rose-800 dark:text-rose-300">
          {resumo.odio} de {resumo.total} posts
        </p>
      </article>

      <article className={CARTAO}>
        <p className={`${ROTULO} text-slate-500 dark:text-slate-400`}>
          Para revisão humana
        </p>
        <p className="mt-2 text-3xl font-semibold">
          {porcento(resumo.pctRevisar)}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Os modelos divergiram ou hesitaram
        </p>
      </article>

      <article className={CARTAO}>
        <p className={`${ROTULO} text-slate-500 dark:text-slate-400`}>
          {umModelo ? "Decididos pelo modelo" : "Consenso dos modelos"}
        </p>
        <p className="mt-2 text-3xl font-semibold">
          {porcento(resumo.pctConsenso)}
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          {umModelo
            ? "Posts em que o modelo teve confiança suficiente"
            : "Posts decididos pela concordância dos modelos"}
        </p>
      </article>
    </div>
  );
}
