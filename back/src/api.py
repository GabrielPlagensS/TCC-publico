"""
API local que alimenta a interface web.

    python src/api.py              # http://127.0.0.1:8000

ATENÇÃO: esta API comanda o seu Brave, logado na sua conta do X.
Ela escuta só em 127.0.0.1 de propósito. Não a exponha na rede.
"""

from __future__ import annotations

import logging
import asyncio
from contextlib import asynccontextmanager
from sessao import Sessao
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from classificador import MODELOS_PADRAO, MODELOS_QUE_SEPARAM, NOMES
from consultas import CATEGORIAS_BUSCA
from jobs import GerenciadorBuscas, Ocupado

gerenciador = GerenciadorBuscas()
sessao = Sessao(gerenciador.encerrar_sessao)
perfil = asyncio.Lock()
ORIGENS = ["http://localhost:5173", "http://127.0.0.1:5173"]


async def vigiar():
    while True:
        await asyncio.sleep(1)
        sessao.expirar()


@asynccontextmanager
async def ciclo(app):
    tarefa = asyncio.create_task(vigiar())
    try:
        yield
    finally:
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)
        sessao.sair()


app = FastAPI(lifespan=ciclo, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def autenticar(request: Request, call_next):
    recebido = request.headers.get("authorization", "")
    rota = request.url.path
    post = request.method == "POST"
    if request.headers.get("origin") not in [None, *ORIGENS]:
        resposta = JSONResponse({"detail": "Origem inválida."}, status_code=403)
    elif post and rota == "/api/entrar":
        token, espera = sessao.entrar(recebido)
        if espera:
            resposta = JSONResponse({"detail": "Aguarde antes de tentar novamente."},
                                    status_code=429, headers={"Retry-After": str(espera)})
        elif token:
            resposta = JSONResponse({"token": token})
        else:
            resposta = JSONResponse({"detail": "Chave incorreta."}, status_code=401)
    elif not sessao.validar(recebido, atividade=post and rota == "/api/atividade"):
        resposta = JSONResponse({"detail": "Sessão expirada."}, status_code=401)
    elif post and rota == "/api/sair":
        sessao.sair()
        resposta = JSONResponse({"ok": True})
    elif post and rota == "/api/atividade":
        resposta = JSONResponse({"ok": True})
    else:
        resposta = await call_next(request)
    resposta.headers["Cache-Control"] = "no-store"
    return resposta


@app.delete("/api/cookies")
async def apagar_cookies(request: Request):
    if not sessao.validar(request.headers.get("authorization", "")):
        raise HTTPException(401, "Sessão expirada.")
    if perfil.locked() or gerenciador.ocupado():
        raise HTTPException(409, "Aguarde o fim da busca ou da limpeza.")
    async with perfil:
        try:
            from navegador import limpar_cookies
            await asyncio.to_thread(limpar_cookies)
        except Exception as erro:
            raise HTTPException(503, "Feche o navegador do monitor e tente novamente.") from erro
    return {"ok": True}


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

# Em desenvolvimento o Vite faz proxy de /api (sem CORS); isto cobre o
# caso de abrir o front direto em localhost:5173 apontando para esta API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGENS, expose_headers=["Retry-After"],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)




class NovaBusca(BaseModel):
    quantidade: int = Field(30, ge=5, le=200, description="posts por consulta")
    categorias: list[str] = Field(
        default_factory=lambda: ["racismo"],
        min_length=1, max_length=len(CATEGORIAS_BUSCA),
        description="tipos de busca: " + ", ".join(CATEGORIAS_BUSCA),
    )
    modelos: list[str] | None = Field(
        default=None,
        min_length=1, max_length=len(MODELOS_PADRAO),
        description="modelos de IA: " + ", ".join(MODELOS_PADRAO) + " (padrão: o do servidor)",
    )


@app.get("/api/saude")
def saude() -> dict:
    return {"ok": True}


@app.get("/api/modelos")
def modelos() -> dict:
    return {
        "modelos": [
            {"id": m, "nome": NOMES[m], "separa_categorias": m in MODELOS_QUE_SEPARAM}
            for m in MODELOS_PADRAO
        ]
    }


@app.get("/api/categorias")
def categorias() -> dict:
    return {"categorias": list(CATEGORIAS_BUSCA)}


@app.post("/api/buscas", status_code=202)
async def criar_busca(corpo: NovaBusca, request: Request) -> dict:
    if not sessao.validar(request.headers.get("authorization", "")):
        raise HTTPException(401, "Sessão expirada.")
    if perfil.locked():
        raise HTTPException(409, "Aguarde a limpeza do perfil.")
    invalidas = [c for c in corpo.categorias if c not in CATEGORIAS_BUSCA]
    if invalidas:
        raise HTTPException(
            status_code=422,
            detail=f"Categorias inválidas: {invalidas}. Opções: {list(CATEGORIAS_BUSCA)}",
        )

    try:
        busca = gerenciador.iniciar(corpo.quantidade, corpo.categorias, corpo.modelos)
    except Ocupado as erro:
        raise HTTPException(status_code=409, detail="Já existe uma busca em andamento.") from erro
    except ValueError as erro:  # modelos inválidos
        raise HTTPException(status_code=422, detail="Seleção de modelos inválida.") from erro

    return {"id": busca.id}


@app.get("/api/buscas/{busca_id}")
def ver_busca(busca_id: str) -> dict:
    estado = gerenciador.obter(busca_id)

    if estado is None:
        raise HTTPException(status_code=404, detail="Busca não encontrada.")

    return estado


@app.delete("/api/buscas/{busca_id}", status_code=202)
def cancelar_busca(busca_id: str) -> dict:
    if not gerenciador.cancelar(busca_id):
        raise HTTPException(status_code=404, detail="Busca não encontrada.")

    return {"ok": True}


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    print(f"Chave temporária da interface local: {sessao.chave}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=8000)
