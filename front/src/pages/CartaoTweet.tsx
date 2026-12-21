import {
  descreverConcordancia,
  descreverModelos,
} from "../service/estatistica";
import { porcento } from "../service/formatar";
import { nomeDaCategoria } from "../service/tipos";
import type { Post } from "../service/tipos";

const ETIQUETA_RACISMO =
  "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-200";
const ETIQUETA_NEUTRO =
  "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200";
const ETIQUETA_REVISAR =
  "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200";
const ETIQUETA_OUTRO =
  "bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-200";
const ETIQUETA_FRASE =
  "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300";

function Etiqueta({ texto, classes }: { texto: string; classes: string }) {
  return (
    <span className={`rounded-full px-2 py-0.5 font-medium ${classes}`}>
      {texto}
    </span>
  );
}

function EtiquetaDaCategoria({ post }: { post: Post }) {
  if (post.categoria_ia === "neutro")
    return <Etiqueta texto="Neutro" classes={ETIQUETA_NEUTRO} />;
  if (post.categoria_ia === "revisar")
    return <Etiqueta texto="Para revisão" classes={ETIQUETA_REVISAR} />;

  return (
    <Etiqueta
      texto={`${nomeDaCategoria(post.categoria_ia)} · ${porcento(post.confianca_categoria * 100)}`}
      classes={
        post.categoria_ia === "racismo" ? ETIQUETA_RACISMO : ETIQUETA_OUTRO
      }
    />
  );
}

export function CartaoTweet({ post }: { post: Post }) {
  const concordancia = descreverConcordancia(post);

  // Só links do próprio X (evita esquemas perigosos como javascript:).
  const linkSeguro = post.url?.startsWith("https://x.com/") ? post.url : null;

  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      {/* O texto vem do X e não é confiável: o React o escapa (nunca innerHTML). */}
      <p className="whitespace-pre-line break-words text-sm leading-relaxed">
        {post.texto}
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
        <EtiquetaDaCategoria post={post} />
        <Etiqueta texto={post.frase_busca} classes={ETIQUETA_FRASE} />
        {concordancia && (
          <Etiqueta texto={concordancia} classes={ETIQUETA_FRASE} />
        )}
        <span className="text-slate-500 dark:text-slate-400">
          {descreverModelos(post, porcento)}
        </span>

        {linkSeguro && (
          <a
            href={linkSeguro}
            target="_blank"
            rel="noopener noreferrer"
            className="ml-auto font-medium text-rose-700 underline underline-offset-2 dark:text-rose-300"
          >
            Abrir no X
          </a>
        )}
      </div>
    </article>
  );
}
