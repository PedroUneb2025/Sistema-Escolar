from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class DepartamentoWrite(BaseModel):
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    sigla: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class DepartamentoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_departamento: int
    nome: str
    sigla: str
