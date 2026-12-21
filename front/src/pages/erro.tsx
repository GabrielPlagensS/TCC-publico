export function AvisoErro({ mensagem }: { mensagem: string }) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-100"
    >
      <p className="font-semibold">Não foi possível concluir a busca</p>
      <p className="mt-1">{mensagem}</p>
    </div>
  );
}
