import { useState, type FormEvent } from "react";
import { entrar, ErroApi, limparCookies, sair } from "../service/api";

export function Login() {
  const [erro, erroAtual] = useState("");
  const [ocupado, processar] = useState(false);

  async function enviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (ocupado) return;
    const formulario = evento.currentTarget;
    const segredo = String(new FormData(formulario).get("chave") ?? "");
    formulario.reset();
    processar(true);
    erroAtual("");
    try {
      await entrar(segredo);
    } catch (e) {
      erroAtual(e instanceof ErroApi ? e.message : "Verifique se a API local está rodando.");
    } finally {
      processar(false);
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-slate-950 p-5 text-slate-100">
      <form onSubmit={enviar} method="post" autoComplete="off"
        className="w-full max-w-md rounded-3xl border border-slate-700 bg-slate-900 p-8 shadow-xl">
        <p className="text-xs font-semibold uppercase tracking-widest text-rose-300">Monitor do X · Acesso local</p>
        <h1 className="mt-4 text-3xl font-bold">Entrar no monitor</h1>
        <p id="ajuda" className="mt-3 text-sm leading-6 text-slate-300">
          Cole a chave exibida ao iniciar a API. Sua senha e o código de verificação do X
          só devem ser informados em x.com.
        </p>
        <label htmlFor="chave" className="mt-7 block text-sm font-medium">Chave do terminal</label>
        <input type="password" id="chave" name="chave" required maxLength={128}
          aria-describedby="ajuda" spellCheck={false} autoComplete="off"
          className="mt-2 w-full rounded-xl border border-slate-600 bg-slate-950 p-3 focus:outline-rose-400" />
        {erro && <p role="alert" className="mt-3 text-sm text-rose-300">{erro}</p>}
        <button disabled={ocupado} type="submit"
          className="mt-5 w-full rounded-xl bg-rose-600 p-3 font-semibold hover:bg-rose-700 disabled:opacity-60">
          {ocupado ? "Verificando…" : "Entrar"}
        </button>
        <p className="mt-5 text-xs text-slate-400">A sessão termina após 30 minutos de inatividade.</p>
      </form>
    </main>
  );
}

export function ControleSessao() {
  const [ocupado, processar] = useState(false);
  const [aviso, informar] = useState("");
  async function limpar() {
    if (!window.confirm("Apagar todos os cookies do perfil dedicado? Você precisará entrar novamente no X. O navegador pessoal não será alterado.")) return;
    processar(true);
    informar("Limpando cookies…");
    try {
      await limparCookies();
      informar("Cookies do perfil dedicado apagados.");
    } catch (e) {
      informar(e instanceof ErroApi ? e.message : "Não foi possível confirmar a limpeza.");
    } finally {
      processar(false);
    }
  }
  return (
    <nav aria-label="Sessão" className="flex flex-wrap items-center justify-end gap-4 bg-slate-950 px-5 py-3 text-sm text-white">
      <span role="status" className="mr-auto text-slate-300">{aviso || "Sessão local"}</span>
      <button type="button" disabled={ocupado} onClick={limpar} className="hover:underline disabled:opacity-50">
        Apagar cookies do X
      </button>
      <button type="button" onClick={sair} className="rounded-lg bg-slate-700 px-3 py-1.5 hover:bg-slate-600">
        Sair do monitor
      </button>
    </nav>
  );
}
