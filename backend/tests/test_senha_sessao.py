# Destino: backend/tests/test_senha_sessao.py
from datetime import datetime, timezone

import pytest

from app.core.config import settings
from app.core.security import decode_access_token
from tests.helpers import _headers, _usuario

SENHA = "senha123"  # a mesma que o _usuario() dos helpers grava
NOVA = "outraSenha456"


def _login(client, email, senha=SENHA):
    return client.post("/auth/login", data={"username": email, "password": senha})


def _alterar(client, headers, atual=SENHA, nova=NOVA):
    return client.post(
        "/auth/alterar-senha",
        json={"senha_atual": atual, "nova_senha": nova},
        headers=headers,
    )


# ----------------------------- S5-01: alterar a própria senha -----------------------------

@pytest.mark.parametrize("perfil", ["ALUNO", "PROFESSOR", "SECRETARIA", "COORDENACAO", "ADMIN"])
def test_todos_os_perfis_alteram_a_propria_senha(client, db_session, perfil):
    _usuario(db_session, "u@sga.edu", perfil)

    resp = _alterar(client, _headers(client, "u@sga.edu"))

    assert resp.status_code == 204
    assert _login(client, "u@sga.edu", SENHA).status_code == 401  # a antiga não entra mais
    assert _login(client, "u@sga.edu", NOVA).status_code == 200


def test_senha_atual_errada_retorna_400_e_nao_muda_nada(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")

    resp = _alterar(client, _headers(client, "u@sga.edu"), atual="errada")

    assert resp.status_code == 400
    assert "atual" in resp.json()["detail"].lower()
    assert _login(client, "u@sga.edu", SENHA).status_code == 200  # a senha continua a mesma


def test_nova_senha_curta_retorna_422(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")
    resp = _alterar(client, _headers(client, "u@sga.edu"), nova="curta")
    assert resp.status_code == 422


def test_nova_senha_igual_a_atual_retorna_400(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")
    resp = _alterar(client, _headers(client, "u@sga.edu"), nova=SENHA)
    assert resp.status_code == 400
    assert "diferente" in resp.json()["detail"].lower()


def test_alterar_senha_exige_login(client):
    resp = client.post("/auth/alterar-senha", json={"senha_atual": SENHA, "nova_senha": NOVA})
    assert resp.status_code == 401


def test_limite_de_tentativas_na_senha_atual(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")
    h = _headers(client, "u@sga.edu")

    for _ in range(4):
        assert _alterar(client, h, atual="errada").status_code == 400
    quinta = _alterar(client, h, atual="errada")

    assert quinta.status_code == 429
    assert int(quinta.headers["Retry-After"]) > 0
    # durante a espera, nem a senha certa troca a senha
    assert _alterar(client, h).status_code == 429
    # e o login normal não é afetado por esse contador
    assert _login(client, "u@sga.edu", SENHA).status_code == 200


# ----------------------------- S5-02: sessão de 30 minutos -----------------------------

def test_login_devolve_o_tempo_de_sessao(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")

    corpo = _login(client, "u@sga.edu").json()

    total = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert corpo["expires_in"] == total
    expira_em = datetime.fromisoformat(corpo["expira_em"])
    faltam = (expira_em - datetime.now(timezone.utc)).total_seconds()
    assert total - 10 < faltam <= total


def test_expira_em_e_o_mesmo_horario_do_token(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")

    corpo = _login(client, "u@sga.edu").json()

    payload = decode_access_token(corpo["access_token"])
    assert payload["exp"] == int(datetime.fromisoformat(corpo["expira_em"]).timestamp())


def test_login_continua_devolvendo_o_token(client, db_session):
    _usuario(db_session, "u@sga.edu", "ALUNO")
    corpo = _login(client, "u@sga.edu").json()
    assert corpo["token_type"] == "bearer"
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {corpo['access_token']}"}).status_code == 200
