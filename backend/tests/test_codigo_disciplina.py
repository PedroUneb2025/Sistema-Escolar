from tests.helpers import _headers, _usuario
from app.models.curriculo import Disciplina
from app.services.numeracao import gerar_codigo_disciplina



def test_codigo_de_disciplina_sai_em_sequencia(db_session):
    assert gerar_codigo_disciplina(db_session) == "DISC0001"
    assert gerar_codigo_disciplina(db_session) == "DISC0002"


def test_pula_codigo_existente_e_nao_altera_o_antigo(db_session):
    db_session.add(Disciplina(codigo="DISC0001", nome="Digitada à mão"))
    db_session.commit()

    assert gerar_codigo_disciplina(db_session) == "DISC0002"
    assert db_session.query(Disciplina).filter_by(codigo="DISC0001").one().nome == "Digitada à mão"

# ----------------------------- pela API -----------------------------

def _gestor(client, db_session):
    _usuario(db_session, "sec@sga.edu", "SECRETARIA")
    return _headers(client, "sec@sga.edu")


def test_disciplinas_saem_com_codigo_em_sequencia(client, db_session):
    h = _gestor(client, db_session)

    r1 = client.post("/disciplinas", json={"nome": "Cálculo I", "carga_horaria": 80}, headers=h)
    r2 = client.post("/disciplinas", json={"nome": "Cálculo II"}, headers=h)

    assert r1.status_code == r2.status_code == 201
    assert r1.json()["codigo"] == "DISC0001"
    assert r2.json()["codigo"] == "DISC0002"
    assert r1.json()["carga_horaria"] == 80
    assert r2.json()["carga_horaria"] is None


def test_codigo_enviado_pelo_cliente_e_ignorado(client, db_session):
    h = _gestor(client, db_session)
    resp = client.post("/disciplinas", json={"codigo": "MEU-COD", "nome": "Física"}, headers=h)
    assert resp.status_code == 201
    assert resp.json()["codigo"] == "DISC0001"


def test_carga_horaria_invalida_retorna_422(client, db_session):
    h = _gestor(client, db_session)
    assert client.post("/disciplinas", json={"nome": "Física", "carga_horaria": 0}, headers=h).status_code == 422


def test_editar_disciplina_nao_muda_o_codigo(client, db_session):
    h = _gestor(client, db_session)
    criada = client.post("/disciplinas", json={"nome": "Física"}, headers=h).json()

    resp = client.put(
        f"/disciplinas/{criada['id_disciplina']}",
        json={"codigo": "OUTRO", "nome": "Física I", "carga_horaria": 60},
        headers=h,
    )

    assert resp.status_code == 200
    assert resp.json()["codigo"] == "DISC0001"
    assert resp.json()["nome"] == "Física I"
    assert resp.json()["carga_horaria"] == 60


def test_aluno_nao_cria_disciplina(client, db_session):
    _usuario(db_session, "aluno@sga.edu", "ALUNO")
    resp = client.post("/disciplinas", json={"nome": "Física"}, headers=_headers(client, "aluno@sga.edu"))
    assert resp.status_code == 403