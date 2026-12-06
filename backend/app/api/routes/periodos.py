from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.models.usuario import Usuario
from app.services.periodo import semestre_vigente

router = APIRouter(prefix="/periodos", tags=["periodos"])


class PeriodoAtualRead(BaseModel):
    codigo: str
    origem: str  # "calendario" agora; "periodo_letivo" quando existir a S5-13


def _hoje() -> date:
    return date.today()


@router.get("/atual", response_model=PeriodoAtualRead)
def periodo_atual(_: Usuario = Depends(get_current_user)):
    # S5-13: quando existir periodo_letivo, devolver o período marcado como atual
    # (origem="periodo_letivo") e usar o calendário só se nenhum estiver marcado.
    return PeriodoAtualRead(codigo=semestre_vigente(_hoje()), origem="calendario")