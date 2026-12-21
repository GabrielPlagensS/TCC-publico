import { useState } from "react";
import {
  alternarTipo,
  alternarTodos,
  todosSelecionados,
} from "../service/selecao";
import type { RegrasSelecao } from "../service/selecao";

export interface ItemSeletor {
  id: string;
  nome: string;
  detalhe?: string;
}

interface Props {
  /** id do título (h2) que rotula o grupo. */
  idTitulo: string;
  itens: readonly ItemSeletor[];
  selecionados: readonly string[];
  aoMudar: (ids: string[]) => void;
  regras?: RegrasSelecao;
  dicaTodos: string;
}

// Classes escritas por extenso para o Tailwind enxergá-las.
const CHIP_BASE =
  "flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-rose-600";
const CHIP_ATIVO = "border-rose-600 bg-rose-600 text-white";
const CHIP_INATIVO =
  "border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700";

interface PropsChip {
  nome: string;
  detalhe?: string;
  ativo: boolean;
  negrito?: boolean;
  titulo?: string;
  aoClicar: () => void;
}

function Chip({
  nome,
  detalhe,
  ativo,
  negrito = false,
  titulo,
  aoClicar,
}: PropsChip) {
  return (
    <button
      type="button"
      aria-pressed={ativo}
      title={titulo}
      onClick={aoClicar}
      className={`${CHIP_BASE} ${ativo ? CHIP_ATIVO : CHIP_INATIVO}${negrito ? " font-semibold" : ""}`}
    >
      <span
        aria-hidden="true"
        className="inline-block w-4 shrink-0 text-center"
      >
        {ativo ? "✓" : ""}
      </span>
      <span className="flex flex-col">
        {nome}
        {detalhe && (
          <span className="text-xs font-normal opacity-80">{detalhe}</span>
        )}
      </span>
    </button>
  );
}

/** Grupo de botões liga/desliga com o botão "Todos" na frente. */
export function SeletorDeOpcoes({
  idTitulo,
  itens,
  selecionados,
  aoMudar,
  regras,
  dicaTodos,
}: Props) {
  const [aviso, setAviso] = useState("");

  const ids = itens.map((item) => item.id);
  const selecao = new Set(selecionados);

  const emOrdem = (conjunto: ReadonlySet<string>) =>
    ids.filter((id) => conjunto.has(id));

  const alternar = (id: string) => {
    const resultado = alternarTipo(selecao, id, ids, regras);
    setAviso(resultado.aviso);
    aoMudar(emOrdem(resultado.selecao));
  };

  const todos = () => {
    setAviso("");
    aoMudar(emOrdem(alternarTodos(selecao, ids)));
  };

  return (
    <>
      <div
        role="group"
        aria-labelledby={idTitulo}
        className="mt-3 flex flex-wrap gap-2 lg:flex-col"
      >
        <Chip
          nome="Todos"
          ativo={todosSelecionados(selecao, ids)}
          negrito
          titulo={dicaTodos}
          aoClicar={todos}
        />

        {itens.map((item) => (
          <Chip
            key={item.id}
            nome={item.nome}
            detalhe={item.detalhe}
            ativo={selecao.has(item.id)}
            aoClicar={() => alternar(item.id)}
          />
        ))}
      </div>

      <p
        className="mt-2 min-h-4 text-xs text-amber-700 dark:text-amber-300"
        aria-live="polite"
      >
        {aviso}
      </p>
    </>
  );
}
