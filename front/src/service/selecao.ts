import {
  CATEGORIAS_BUSCA,
  MODELOS_IA,
  nomeDaCategoria,
  nomeDoModelo,
} from "./tipos";

/**
 * Regras do seletor de tipo de busca, sem DOM (para poderem ser testadas).
 * `todos` = ids de todos os tipos, na ordem do menu.
 */

export const AVISO_MINIMO = "Mantenha ao menos um tipo selecionado.";

/** "Todos" aparece marcado quando cada tipo está marcado. */
export function todosSelecionados(
  selecao: ReadonlySet<string>,
  todos: readonly string[],
): boolean {
  return todos.length > 0 && todos.every((id) => selecao.has(id));
}

export interface RegrasSelecao {
  /** Mensagem ao tentar desmarcar o último item. */
  avisoMinimo?: string;
  /** Pelo menos um destes ids precisa continuar marcado. */
  exigir?: { ids: readonly string[]; aviso: string };
}

/** Liga/desliga um item. Nunca deixa a seleção vazia nem sem o que `exigir`. */
export function alternarTipo(
  selecao: ReadonlySet<string>,
  id: string,
  todos: readonly string[],
  regras: RegrasSelecao = {},
): { selecao: Set<string>; aviso: string } {
  const nova = new Set(selecao);

  if (!todos.includes(id)) return { selecao: nova, aviso: "" };

  if (nova.has(id)) {
    if (nova.size === 1)
      return { selecao: nova, aviso: regras.avisoMinimo ?? AVISO_MINIMO };

    nova.delete(id);

    if (
      regras.exigir &&
      !regras.exigir.ids.some((obrigatorio) => nova.has(obrigatorio))
    ) {
      return { selecao: new Set(selecao), aviso: regras.exigir.aviso };
    }
  } else {
    nova.add(id);
  }

  return { selecao: nova, aviso: "" };
}

/** Botão "Todos": marca tudo; se já estava tudo marcado, volta só ao primeiro tipo. */
export function alternarTodos(
  selecao: ReadonlySet<string>,
  todos: readonly string[],
): Set<string> {
  return todosSelecionados(selecao, todos)
    ? new Set(todos.slice(0, 1))
    : new Set(todos);
}

/** "Todos os tipos" (ou o rótulo dado) ou "Racismo, Misoginia". */
export function descreverSelecao(
  ids: readonly string[],
  todos: readonly string[],
  nome: (id: string) => string,
  rotuloTodos = "Todos os tipos",
): string {
  return todosSelecionados(new Set(ids), todos)
    ? rotuloTodos
    : ids.map(nome).join(", ");
}

const IDS_CATEGORIAS: readonly string[] = CATEGORIAS_BUSCA.map((c) => c.id);
const IDS_MODELOS: readonly string[] = MODELOS_IA.map((m) => m.id);

/** "Racismo, Misoginia · 30 posts por consulta · mDeBERTa, TuPy" (ou "Todos os ..."). */
export function descreverEscopo(
  categorias: readonly string[],
  porConsulta: number,
  modelos: readonly string[],
): string {
  const tipos = descreverSelecao(categorias, IDS_CATEGORIAS, nomeDaCategoria);
  const ias = descreverSelecao(
    modelos,
    IDS_MODELOS,
    nomeDoModelo,
    "Todos os modelos",
  );

  return `${tipos} · ${porConsulta} posts por consulta · ${ias}`;
}
