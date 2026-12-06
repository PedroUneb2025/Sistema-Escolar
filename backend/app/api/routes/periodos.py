from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.oferta import PeriodoLetivo
from app.models.usuario import Usuario
from app.services.periodo import semestre_vigente

router = APIRouter(prefix="/periodos", tags=["periodos"])


class PeriodoAtualRead(BaseModel):
    codigo: str
    origem: str  # "periodo_letivo" (marcado como atual, S5-13) ou "calendario" (sem período marcado)


def _hoje() -> date:
    return date.today()


@router.get("/atual", response_model=PeriodoAtualRead)
def periodo_atual(_: Usuario = Depends(get_current_user), db: Session = Depends(get_db)):
    """O período letivo marcado como atual; sem nenhum marcado, o semestre do calendário."""
    marcado = db.scalar(
        select(PeriodoLetivo.codigo)
        .where(PeriodoLetivo.atual.is_(True))
        .order_by(PeriodoLetivo.data_inicio.desc())
        .limit(1)
    )
    if marcado is not None:
        return PeriodoAtualRead(codigo=marcado, origem="periodo_letivo")
    return PeriodoAtualRead(codigo=semestre_vigente(_hoje()), origem="calendario")
