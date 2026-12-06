import hashlib
import logging
import math
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.limitador_login import limitador_login
from app.core.limitador_pedidos import limitador_pedidos
from app.core.security import emitir_token, hash_password, verify_password
from app.db.session import get_db
from app.models.redefinicao_senha import RedefinicaoSenha
from app.models.usuario import StatusUsuario, Usuario
from app.schemas.auth import (
    AlterarSenhaIn,
    EsqueciSenhaRequest,
    MensagemResponse,
    RedefinirSenhaRequest,
    Token,
    UsuarioRead,
)
from app.services.envio_email import enviar_email

router = APIRouter(prefix="/auth", tags=["auth"])

# Vai para o log do uvicorn; é também por aqui que se confere qual IP a API enxerga.
logger = logging.getLogger("uvicorn.error")


def _ip_do_cliente(request: Request) -> str:
    """IP que o uvicorn enxerga. Atrás de túnel/proxy ele só vira o IP real se o
    uvicorn confiar no proxy (--proxy-headers e --forwarded-allow-ips). Não leio
    X-Forwarded-For na mão, porque qualquer pessoa poderia inventar esse cabeçalho
    para trocar de IP a cada tentativa."""
    return request.client.host if request.client else "desconhecido"


def _muitas_tentativas(segundos: int) -> HTTPException:
    minutos = max(1, math.ceil(segundos / 60))
    unidade = "minuto" if minutos == 1 else "minutos"
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Muitas tentativas. Tente de novo em {minutos} {unidade}",
        headers={"Retry-After": str(segundos)},
    )


@router.post("/login", response_model=Token)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # form.username carrega o e-mail (OAuth2PasswordRequestForm sempre usa
    # esse nome de campo; o front envia como application/x-www-form-urlencoded).
    ip = _ip_do_cliente(request)
    chave = limitador_login.chave(form.username, ip)

    # Durante a espera nem a senha certa passa, e a tentativa não é nem avaliada.
    espera = limitador_login.segundos_restantes(chave)
    if espera:
        raise _muitas_tentativas(espera)

    usuario = db.scalar(select(Usuario).where(Usuario.email == form.username))

    credenciais_invalidas = HTTPException(status.HTTP_401_UNAUTHORIZED, "Credenciais inválidas")

    # Toda falha conta (e-mail que não existe, senha errada ou conta inativa), para não
    # revelar quais contas existem. A mensagem é genérica de propósito.
    if (
        usuario is None
        or not verify_password(form.password, usuario.senha_hash)
        or usuario.status != StatusUsuario.ativo
    ):
        espera = limitador_login.registrar_falha(chave)
        if espera:
            logger.warning(
                "login bloqueado: ip=%s falhas_seguidas=%s espera=%ss",
                ip, limitador_login.falhas_seguidas(chave), espera,
            )
            raise _muitas_tentativas(espera)
        raise credenciais_invalidas

    limitador_login.registrar_sucesso(chave)
    token, expira_em = emitir_token(usuario.id_usuario, usuario.nomes_perfis)
    # S5-02: o front usa expira_em para avisar 1 minuto antes do fim e sair no fim.
    return Token(
        access_token=token,
        expira_em=expira_em,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UsuarioRead)
def me(usuario_atual: Usuario = Depends(get_current_user)):
    return UsuarioRead.from_orm_usuario(usuario_atual)


@router.post("/alterar-senha", status_code=status.HTTP_204_NO_CONTENT)
def alterar_senha(
    request: Request,
    dados: AlterarSenhaIn,
    usuario_atual: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """S5-01: qualquer perfil troca a própria senha. Exige a senha atual."""
    # Contador próprio (prefixo no e-mail): errar a senha atual aqui não bloqueia o login,
    # e errar a senha no login não bloqueia esta troca.
    chave = limitador_login.chave(f"alterar-senha:{usuario_atual.email}", _ip_do_cliente(request))
    espera = limitador_login.segundos_restantes(chave)
    if espera:
        raise _muitas_tentativas(espera)

    if not verify_password(dados.senha_atual, usuario_atual.senha_hash):
        espera = limitador_login.registrar_falha(chave)
        if espera:
            raise _muitas_tentativas(espera)
        # 400, e não 401/403: o front trata 401 e 403 como sessão inválida e sairia da tela.
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Senha atual incorreta")

    if dados.nova_senha == dados.senha_atual:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "A nova senha deve ser diferente da atual")

    usuario_atual.senha_hash = hash_password(dados.nova_senha)
    db.commit()
    limitador_login.registrar_sucesso(chave)


# ---------- S5-21: recuperar senha por e-mail ----------

MENSAGEM_NEUTRA = "Se o e-mail estiver cadastrado, enviaremos um link para criar uma nova senha."


def _agora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # colunas DateTime sem fuso, em UTC


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()  # 64 caracteres


@router.post("/esqueci-senha", response_model=MensagemResponse)
def esqueci_senha(
    dados: EsqueciSenhaRequest,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    espera = limitador_pedidos.registrar(dados.email, _ip_do_cliente(request))
    if espera:
        raise _muitas_tentativas(espera)

    usuario = db.scalar(select(Usuario).where(Usuario.email == dados.email))
    # A resposta é a mesma exista a conta ou não; o e-mail sai em segundo plano para
    # a demora também não revelar nada.
    if usuario is not None and usuario.status == StatusUsuario.ativo:
        agora = _agora()
        db.execute(
            update(RedefinicaoSenha)
            .where(RedefinicaoSenha.id_usuario == usuario.id_usuario, RedefinicaoSenha.usado_em.is_(None))
            .values(usado_em=agora)
        )
        token = secrets.token_urlsafe(32)  # 32 bytes aleatórios; só o hash é gravado
        db.add(RedefinicaoSenha(
            id_usuario=usuario.id_usuario,
            token_hash=_hash_token(token),
            expira_em=agora + timedelta(minutes=settings.REDEFINICAO_SENHA_EXPIRA_MINUTOS),
        ))
        db.commit()
        link = f"{settings.FRONTEND_URL}/redefinir-senha?token={token}"
        background.add_task(
            enviar_email,
            usuario.email,
            "Recuperação de senha - SGA-Edu",
            f"Para criar uma nova senha, abra o link (vale por "
            f"{settings.REDEFINICAO_SENHA_EXPIRA_MINUTOS} minutos e só pode ser usado uma vez):\n\n"
            f"{link}\n\nSe não foi você, ignore este e-mail.",
        )
    return MensagemResponse(mensagem=MENSAGEM_NEUTRA)


@router.post("/redefinir-senha", response_model=MensagemResponse)
def redefinir_senha(dados: RedefinirSenhaRequest, db: Session = Depends(get_db)):
    invalido = HTTPException(status.HTTP_400_BAD_REQUEST, "Link inválido ou expirado. Peça um novo.")
    agora = _agora()

    # with_for_update: dois usos simultâneos do mesmo link não passam os dois (MySQL).
    pedido = db.scalar(
        select(RedefinicaoSenha)
        .where(
            RedefinicaoSenha.token_hash == _hash_token(dados.token),
            RedefinicaoSenha.usado_em.is_(None),
            RedefinicaoSenha.expira_em > agora,
        )
        .with_for_update()
    )
    if pedido is None:
        raise invalido
    usuario = db.get(Usuario, pedido.id_usuario)
    if usuario is None or usuario.status != StatusUsuario.ativo:
        raise invalido

    usuario.senha_hash = hash_password(dados.nova_senha)
    db.execute(  # este link e qualquer outro pendente do usuário deixam de valer
        update(RedefinicaoSenha)
        .where(RedefinicaoSenha.id_usuario == usuario.id_usuario, RedefinicaoSenha.usado_em.is_(None))
        .values(usado_em=agora)
    )
    db.commit()
    return MensagemResponse(mensagem="Senha alterada. Entre com a nova senha.")