import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Login, ControleSessao } from "./pages/Login";
import { acompanharAtividade, autenticado, observarSessao, MODO_DEMONSTRACAO } from "./service/api";
import { AreaGraficos } from "./pages/graficos";
import { AvisoErro } from "./pages/erro";
import { BarraLateral } from "./pages/barralateral";
import { Cabecalho } from "./pages/cabecalho";
import { Resultados } from "./pages/resultados";
import { TelaCarregamento } from "./pages/carregamento";
import { baixarCsv } from "./service/exportar";
import { useBusca } from "./service/hooks";
import { descreverEscopo } from "./service/selecao";
import { MODELOS_IA } from "./service/tipos";

const TODOS_OS_MODELOS = MODELOS_IA.map((m) => m.id);

export default function App() {
  const ativa = useSyncExternalStore(observarSessao, autenticado);
  useEffect(() => {
    if (ativa) return acompanharAtividade();
  }, [ativa]);
  return ativa ? <Monitor /> : <Login />;
}

function Monitor() {
  const [categorias, setCategorias] = useState<string[]>(["racismo"]);
  const [modelos, setModelos] = useState<string[]>(TODOS_OS_MODELOS);
  const [quantidade, setQuantidade] = useState(30);

  const { estado, iniciar, cancelar } = useBusca();
  const botaoBuscar = useRef<HTMLButtonElement>(null);

  const buscar = () =>
    iniciar(
      { quantidade, categorias, modelos },
      descreverEscopo(categorias, quantidade, modelos),
    );

  // Devolve o foco ao botão "Buscar tweets" quando a tela de carregamento fecha.
  const estavaCarregando = useRef(false);
  useEffect(() => {
    if (estavaCarregando.current && !estado.carregando)
      botaoBuscar.current?.focus();
    estavaCarregando.current = estado.carregando;
  }, [estado.carregando]);

  const temResultados = estado.rodada > 0;

  return (
    <>
      {/* O resto da página fica inerte (sem foco nem leitor de tela) durante a busca. */}
      <div inert={estado.carregando} className="flex min-h-screen flex-col">
        {!MODO_DEMONSTRACAO && <ControleSessao />}
        <Cabecalho
          demo={MODO_DEMONSTRACAO}
          ocupado={estado.carregando}
          podeBaixar={estado.posts.length > 0}
          aoBuscar={buscar}
          aoBaixar={() => baixarCsv(estado.posts)}
          refBuscar={botaoBuscar}
        />

        <div className="flex flex-1 flex-col lg:flex-row">
          <BarraLateral
            categorias={categorias}
            aoMudarCategorias={setCategorias}
            modelos={modelos}
            aoMudarModelos={setModelos}
            quantidade={quantidade}
            aoMudarQuantidade={setQuantidade}
          />

          <main className="min-w-0 flex-1 space-y-6 bg-white p-4 sm:p-6 dark:bg-slate-950">
            {estado.erro && <AvisoErro mensagem={estado.erro} />}

            {temResultados ? (
              <Resultados key={estado.rodada} posts={estado.posts} />
            ) : (
              <AreaGraficos posts={null} />
            )}
          </main>
        </div>
      </div>

      {estado.carregando && (
        <TelaCarregamento
          estado={estado.progresso}
          escopo={estado.escopo}
          aoCancelar={cancelar}
        />
      )}
    </>
  );
}
