from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.academico import router as academico_router
from app.api.routes import alunos
from app.api.routes.alunos_me import router as alunos_me_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chamadas import router as chamadas_router
from app.api.routes.curriculo import router as curriculo_router
from app.api.routes.departamentos import router as departamentos_router
from app.api.routes.matriculas import router as matriculas_router
from app.api.routes.notas import router as notas_router
from app.api.routes.ofertas import router as ofertas_router
from app.api.routes.periodos import router as periodos_router
from app.api.routes.prerequisitos import router as prerequisitos_router
from app.api.routes.relatorios import router as relatorios_router
from app.api.routes.professores import router as professores_router
from app.api.routes.professores_me import router as professores_me_router
from app.api.routes.salas import router as salas_router
from app.api.routes.turmas import router as turmas_router
from app.api.routes.usuarios import router as usuarios_router
from app.core.config import settings

app = FastAPI(title="SGA-Edu API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Sem isto o navegador esconde o Retry-After do front (origem diferente da API).
    expose_headers=["Retry-After"],
)

app.include_router(auth_router)
app.include_router(curriculo_router)
app.include_router(departamentos_router)
app.include_router(periodos_router)
app.include_router(prerequisitos_router)
app.include_router(matriculas_router)
app.include_router(academico_router)
app.include_router(relatorios_router)
app.include_router(usuarios_router)
app.include_router(salas_router)
app.include_router(professores_me_router)  # antes de /professores/{id}
app.include_router(professores_router)
app.include_router(turmas_router)
app.include_router(ofertas_router)
app.include_router(notas_router)
app.include_router(chamadas_router)
app.include_router(alunos_me_router)
app.include_router(alunos.router)


@app.get("/health")
def health():
    return {"status": "ok"}