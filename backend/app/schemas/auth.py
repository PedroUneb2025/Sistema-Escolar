from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.usuario import StatusUsuario


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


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