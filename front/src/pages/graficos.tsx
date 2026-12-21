import { useEffect, useMemo, useRef } from "react";
import { porConsulta, porModelo } from "../service/estatistica";
import type { Resumo } from "../service/estatistica";
import {
  desenharPorConsulta,
  desenharPorModelo,
  desenharRosca,
} from "../service/grafico";
import { useEsquemaEscuro } from "../service/hooks";
import type { Post } from "../service/tipos";

interface PropsGrafico<T> {
  dados: T;
  /** Desenha o gráfico e devolve a função que o destrói. Precisa ser estável (função de módulo). */
  desenhar: (canvas: HTMLCanvasElement, dados: T) => () => void;
}

/** Um <canvas> do Chart.js; redesenha quando os dados ou o tema claro/escuro mudam. */
function Grafico<T>({ dados, desenhar }: PropsGrafico<T>) {
  const ref = useRef<HTMLCanvasElement>(null);
  const escuro = useEsquemaEscuro();

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;

    return desenhar(canvas, dados);
  }, [dados, desenhar, escuro]);

  return (
    <div className="h-72">
      <canvas ref={ref} />
    </div>
  );
}

const CARTAO =
  "rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800";
const NOTA = "mt-2 text-xs text-slate-500 dark:text-slate-400";

function Graficos({ posts, resumo }: { posts: Post[]; resumo: Resumo }) {
  const linhasConsulta = useMemo(() => porConsulta(posts), [posts]);
  const linhasModelo = useMemo(() => porModelo(posts), [posts]);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <figure className={CARTAO}>
        <figcaption className="mb-3 text-sm font-semibold">
          Distribuição dos posts
        </figcaption>
        <Grafico dados={resumo} desenhar={desenharRosca} />
      </figure>

      <figure className={CARTAO}>
        <figcaption className="mb-3 text-sm font-semibold">
          Confirmado por consulta
        </figcaption>
        <Grafico dados={linhasConsulta} desenhar={desenharPorConsulta} />
        <p className={NOTA}>
          Quanto de cada consulta os modelos confirmaram na categoria buscada.
          As de "controle" (cinza) são neutras: devem ficar perto de 0%.
        </p>
      </figure>

      <figure className={CARTAO}>
        <figcaption className="mb-3 text-sm font-semibold">
          Confirmado por modelo
        </figcaption>
        <Grafico dados={linhasModelo} desenhar={desenharPorModelo} />
        <p className={NOTA}>
          O BERTimbau-HSP só distingue ódio de não-ódio; por isso fica fora
          deste gráfico, mas participa da votação.
        </p>
      </figure>
    </div>
  );
}

interface Props {
  /** null = ainda não houve busca (mostra o espaço reservado "Gráficos"). */
  posts: Post[] | null;
  resumo?: Resumo;
}

/** A caixa cinza dos gráficos, como no wireframe. */
export function AreaGraficos({ posts, resumo }: Props) {
  return (
    <section
      aria-label="Gráficos"
      className="rounded-2xl bg-slate-100 p-4 sm:p-6 dark:bg-slate-900"
    >
      {posts && resumo ? (
        <Graficos posts={posts} resumo={resumo} />
      ) : (
        <div className="flex min-h-[26rem] flex-col items-center justify-center text-center">
          <h2 className="text-3xl font-light text-slate-500 dark:text-slate-400">
            Gráficos
          </h2>
          <p className="mx-auto mt-3 max-w-md text-sm text-slate-600 dark:text-slate-400">
            Escolha o tipo de busca e os modelos na barra lateral e clique em{" "}
            <strong>Buscar tweets</strong>. Acompanhe o progresso e compare os resultados.
          </p>
        </div>
      )}
    </section>
  );
}
