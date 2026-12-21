import type { ChangeEvent } from "react";
import {
  CATEGORIAS_BUSCA,
  MODELOS_IA,
  MODELOS_QUE_SEPARAM,
} from "../service/tipos";
import { SeletorDeOpcoes } from "./SeletorDeOpcoes";

interface Props {
  categorias: string[];
  aoMudarCategorias: (ids: string[]) => void;
  modelos: string[];
  aoMudarModelos: (ids: string[]) => void;
  quantidade: number;
  aoMudarQuantidade: (quantidade: number) => void;
}

const TITULO =
  "text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400";

const REGRAS_TIPOS = { avisoMinimo: "Mantenha ao menos um tipo selecionado." };

const REGRAS_MODELOS = {
  avisoMinimo: "Mantenha ao menos um modelo selecionado.",
  exigir: {
    ids: MODELOS_QUE_SEPARAM,
    aviso:
      "Mantenha ao menos um modelo que separe categorias (mDeBERTa, XLM-R ou TuPy): o HSP sozinho só diz se há ódio.",
  },
};

export function BarraLateral({
  categorias,
  aoMudarCategorias,
  modelos,
  aoMudarModelos,
  quantidade,
  aoMudarQuantidade,
}: Props) {
  return (
    <aside className="w-full shrink-0 space-y-6 border-b border-slate-200 bg-slate-100 p-4 lg:w-64 lg:border-b-0 lg:border-r dark:border-slate-800 dark:bg-slate-900">
      <section aria-labelledby="titulo-tipos">
        <h2 id="titulo-tipos" className={TITULO}>
          Tipo de busca
        </h2>
        <SeletorDeOpcoes
          idTitulo="titulo-tipos"
          itens={CATEGORIAS_BUSCA}
          selecionados={categorias}
          aoMudar={aoMudarCategorias}
          regras={REGRAS_TIPOS}
          dicaTodos="Busca todos os tipos. Clique de novo para voltar só ao primeiro."
        />
      </section>

      <section aria-labelledby="titulo-modelos">
        <h2 id="titulo-modelos" className={TITULO}>
          Modelos de IA
        </h2>
        <SeletorDeOpcoes
          idTitulo="titulo-modelos"
          itens={MODELOS_IA}
          selecionados={modelos}
          aoMudar={aoMudarModelos}
          regras={REGRAS_MODELOS}
          dicaTodos="Usa todos os modelos. Clique de novo para voltar só ao primeiro."
        />
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Os escolhidos votam e a maioria decide. Mais modelos deixam a busca
          mais lenta e usam mais memória; na primeira vez, cada um é baixado.
        </p>
      </section>

      <section>
        <label htmlFor="sel-quantidade" className={`block ${TITULO}`}>
          Posts por consulta
        </label>
        <select
          id="sel-quantidade"
          value={quantidade}
          onChange={(e: ChangeEvent<HTMLSelectElement>) =>
            aoMudarQuantidade(Number(e.target.value) || 30)
          }
          className="mt-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
        >
          <option value={20}>20</option>
          <option value={30}>30</option>
          <option value={50}>50</option>
          <option value={100}>100</option>
        </select>
        <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
          Cada tipo roda várias consultas; este é o limite de posts de cada uma.
          Mais tipos e mais posts deixam a busca mais lenta.
        </p>
      </section>
    </aside>
  );
}
