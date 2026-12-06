from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.usuario import StatusUsuario


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    # S5-02: quando a sessão acaba (UTC, ISO 8601) e quantos segundos ela dura no login.
    expira_em: datetime | None = None
    expires_in: int | None = None


class AlterarSenhaIn(BaseModel):
    """S5-01. Mesmo tamanho mínimo e máximo da senha do cadastro de usuário."""

    senha_atual: str = Field(min_length=1, max_length=128)
    nova_senha: str = Field(min_length=8, max_length=128)


class UsuarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_usuario: int
    email: EmailStr
    status: StatusUsuario
    perfis: list[str]

    @classmethod
    def from_orm_usuario(cls, usuario) -> "UsuarioRead":
        return cls(
            id_usuario=usuario.id_usuario,
            email=usuario.email,
            status=usuario.status,
            perfis=usuario.nomes_perfis,
        )


class EsqueciSenhaRequest(BaseModel):
    email: EmailStr


class RedefinirSenhaRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    nova_senha: str = Field(min_length=8, max_length=128)


class MensagemResponse(BaseModel):
    mensagem: str