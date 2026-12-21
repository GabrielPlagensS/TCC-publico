import { useEffect, useMemo, useRef } from "react";
import { calcularResumo } from "../service/estatistica";
import type { Post } from "../service/tipos";
import { AreaGraficos } from "./graficos";
import { Indicadores } from "./Indicadores";
import { ListaTweets } from "./ListaTweets";

/** Indicadores, gráficos e lista da última busca. Use `key` para reiniciar a cada busca. */
export function Resultados({ posts }: { posts: Post[] }) {
  const resumo = useMemo(() => calcularResumo(posts), [posts]);
  const indicadores = useRef<HTMLDivElement>(null);

  // Leva a pessoa aos resultados quando a busca termina.
  useEffect(() => {
    const reduzir = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    indicadores.current?.scrollIntoView({
      behavior: reduzir ? "auto" : "smooth",
      block: "start",
    });
  }, []);

  return (
    <>
      <div ref={indicadores}>
        <Indicadores posts={posts} resumo={resumo} />
      </div>

      <AreaGraficos posts={posts} resumo={resumo} />

      <p className="rounded-lg bg-slate-100 p-4 text-sm text-slate-700 dark:bg-slate-900 dark:text-slate-300">
        <strong>Como ler:</strong> os percentuais valem para os posts coletados
        por estas consultas (frases típicas mais exemplos neutros). Eles{" "}
        <strong>não</strong> medem quanto ódio existe no X. A classificação é
        automática e erra: confira os posts antes de tirar conclusões.
      </p>

      <ListaTweets posts={posts} />
    </>
  );
}
