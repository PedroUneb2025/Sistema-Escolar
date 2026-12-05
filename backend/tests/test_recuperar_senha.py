import hashlib
import re
from datetime import datetime, timedelta

import pytest

from app.core.limitador_pedidos import limitador_pedidos
from app.models.redefinicao_senha import RedefinicaoSenha
from app.models.usuario import StatusUsuario

EMAIL = "teste@sga.edu"
SENHA_ANTIGA = "senha123"
SENHA_NOVA = "novaSenha456"


@pytest.fixture(autouse=True)
def _zerar_limitador_de_pedidos():
    """Contadores em memória: sem isto, um teste afetaria os outros."""
    limitador_pedidos.limpar()
    yield
    limitador_pedidos.limpar()


@pytest.fixture()
def emails(monkeypatch):
    """Troca o envio real por uma lista de (destino, assunto, corpo)."""
    enviados = []
    monkeypatch.setattr(
        "app.api.routes.auth.enviar_email",
        lambda destino, assunto, corpo: enviados.append((destino, assunto, corpo)),
    )
    return enviados


def _pedir(client, email=EMAIL):
    return client.post("/auth/esqueci-senha", json={"email": email})


def _token_do_ultimo_email(emails) -> str:
    return re.search(r"token=([\w-]+)", emails[-1][2]).group(1)


def _redefinir(client, token, senha=SENHA_NOVA):
    return client.post("/auth/redefinir-senha", json={"token": token, "nova_senha": senha})


def _login(client, senha):
    return client.post("/auth/login", data={"username": EMAIL, "password": senha})


def test_fluxo_completo_e_a_senha_antiga_deixa_de_valer(client, usuario_ativo, emails):
    assert _pedir(client).status_code == 200
    assert len(emails) == 1
    assert emails[0][0] == EMAIL

    resp = _redefinir(client, _token_do_ultimo_email(emails))

    assert resp.status_code == 200
    assert _login(client, SENHA_ANTIGA).status_code == 401
    assert _login(client, SENHA_NOVA).status_code == 200


def test_link_nao_funciona_uma_segunda_vez(client, usuario_ativo, emails):
    _pedir(client)
    token = _token_do_ultimo_email(emails)

    assert _redefinir(client, token).status_code == 200
    assert _redefinir(client, token, "outraSenha789").status_code == 400
    assert _login(client, SENHA_NOVA).status_code == 200


def test_link_expirado_retorna_400(client, db_session, usuario_ativo, emails):
    _pedir(client)
    token = _token_do_ultimo_email(emails)
    db_session.query(RedefinicaoSenha).update({"expira_em": datetime.utcnow() - timedelta(minutes=1)})
    db_session.commit()

    assert _redefinir(client, token).status_code == 400
    assert _login(client, SENHA_ANTIGA).status_code == 200


def test_token_inventado_retorna_400(client, usuario_ativo):
    assert _redefinir(client, "x" * 43).status_code == 400


def test_email_inexistente_recebe_a_mesma_resposta_e_nao_envia_nada(client, usuario_ativo, emails):
    existente = _pedir(client)
    inexistente = _pedir(client, "ninguem@sga.edu")

    assert existente.status_code == inexistente.status_code == 200
    assert existente.json() == inexistente.json()
    assert [e[0] for e in emails] == [EMAIL]


def test_conta_inativa_nao_recebe_link(client, db_session, usuario_ativo, emails):
    usuario_ativo.status = StatusUsuario.inativo
    db_session.commit()

    resp = _pedir(client)

    assert resp.status_code == 200
    assert emails == []
    assert db_session.query(RedefinicaoSenha).count() == 0


def test_novo_pedido_invalida_o_anterior(client, usuario_ativo, emails):
    _pedir(client)
    primeiro = _token_do_ultimo_email(emails)
    _pedir(client)
    segundo = _token_do_ultimo_email(emails)

    assert primeiro != segundo
    assert _redefinir(client, primeiro).status_code == 400
    assert _redefinir(client, segundo).status_code == 200


def test_senha_curta_retorna_422_e_o_link_continua_valendo(client, usuario_ativo, emails):
    _pedir(client)
    token = _token_do_ultimo_email(emails)

    assert _redefinir(client, token, "curta").status_code == 422
    assert _redefinir(client, token).status_code == 200


def test_token_nao_fica_em_texto_puro_no_banco(client, db_session, usuario_ativo, emails):
    _pedir(client)
    token = _token_do_ultimo_email(emails)

    pedido = db_session.query(RedefinicaoSenha).one()

    assert len(pedido.token_hash) == 64
    assert pedido.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert token not in pedido.token_hash
    assert pedido.usado_em is None


def test_limite_de_pedidos_por_email(client, usuario_ativo, emails):
    for _ in range(3):
        assert _pedir(client).status_code == 200

    resp = _pedir(client)

    assert resp.status_code == 429
    assert int(resp.headers["Retry-After"]) > 0
    assert len(emails) == 3


def test_email_com_outra_grafia_conta_no_mesmo_limite(client, usuario_ativo, emails):
    for _ in range(3):
        _pedir(client)

    assert _pedir(client, "  TESTE@sga.edu ".strip()).status_code == 429


def test_limite_de_pedidos_por_ip(client, usuario_ativo):
    for i in range(10):
        assert _pedir(client, f"pessoa{i}@sga.edu").status_code == 200

    assert _pedir(client, "pessoa10@sga.edu").status_code == 429