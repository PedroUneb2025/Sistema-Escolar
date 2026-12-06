from datetime import date

import pytest

from app.models.pessoas import Aluno, Professor
from app.models.rbac import Perfil
from app.services.numeracao import gerar_matricula_aluno, gerar_matricula_funcional, proximo_numero
from tests.helpers import _aluno, _headers, _usuario

ANO = date.today().year
SENHA = "Senha@123"


@pytest.fixture(autouse=True)
def perfis_base(db_session):
    """Em produção quem cria os perfis é o seed; nos testes criamos aqui."""
    for nome in ["ADMIN", "SECRETARIA", "COORDENACAO", "PROFESSOR", "ALUNO", "FINANCEIRO"]:
        db_session.add(Perfil(nome=nome))
    db_session.commit()


def _aluno_json(n: int, **extra) -> dict:
    return {
        "email": f"aluno{n}@uneb.br",
        "senha": SENHA,
        "nome_completo": f"Aluno Numero {n}",
        "cpf": f"{n:011d}",
        "data_nascimento": "2001-05-20",
        **extra,
    }


def _professor_json(n: int, **extra) -> dict:
    return {
        "email": f"prof{n}@uneb.br",
        "senha": SENHA,
        "nome_completo": f"Professor Numero {n}",
        "cpf": f"9{n:010d}",
        **extra,
    }


def _secretaria(client, db_session) -> dict:
    _usuario(db_session, "sec@uneb.br", "SECRETARIA")
    return _headers(client, "sec@uneb.br")


# ----------------------------- pela API -----------------------------

def test_matriculas_de_aluno_saem_em_sequencia(client, db_session):
    h = _secretaria(client, db_session)

    r1 = client.post("/usuarios/alunos", json=_aluno_json(1), headers=h)
    r2 = client.post("/usuarios/alunos", json=_aluno_json(2), headers=h)

    assert r1.status_code == r2.status_code == 201
    assert r1.json()["matricula"] == f"{ANO}00001"
    assert r2.json()["matricula"] == f"{ANO}00002"
    gravada = db_session.get(Aluno, r1.json()["id_aluno"]).matricula
    assert gravada == f"{ANO}00001"


def test_matriculas_de_professor_saem_em_sequencia(client, db_session):
    h = _secretaria(client, db_session)

    r1 = client.post("/usuarios/professores", json=_professor_json(1), headers=h)
    r2 = client.post("/usuarios/professores", json=_professor_json(2), headers=h)

    assert r1.status_code == r2.status_code == 201
    assert r1.json()["matricula"] == "P00001"
    assert r2.json()["matricula"] == "P00002"
    assert db_session.get(Professor, r2.json()["id_professor"]).matricula_funcional == "P00002"


def test_aluno_e_professor_tem_contadores_separados(client, db_session):
    h = _secretaria(client, db_session)

    aluno = client.post("/usuarios/alunos", json=_aluno_json(1), headers=h).json()
    prof = client.post("/usuarios/professores", json=_professor_json(1), headers=h).json()

    assert aluno["matricula"] == f"{ANO}00001"
    assert prof["matricula"] == "P00001"


def test_matricula_enviada_pelo_cliente_e_ignorada(client, db_session):
    h = _secretaria(client, db_session)

    resp = client.post("/usuarios/alunos", json=_aluno_json(1, matricula="MINHA-MATRICULA"), headers=h)
    prof = client.post(
        "/usuarios/professores", json=_professor_json(1, matricula_funcional="MEU-NUMERO"), headers=h
    )

    assert resp.json()["matricula"] == f"{ANO}00001"
    assert prof.json()["matricula"] == "P00001"


def test_cadastro_recusado_nao_gasta_numero(client, db_session):
    h = _secretaria(client, db_session)
    assert client.post("/usuarios/alunos", json=_aluno_json(1), headers=h).status_code == 201

    # e-mail repetido: 409 antes de gerar qualquer número
    repetido = client.post("/usuarios/alunos", json=_aluno_json(1, cpf="55555555555"), headers=h)
    assert repetido.status_code == 409

    proximo = client.post("/usuarios/alunos", json=_aluno_json(2), headers=h)
    assert proximo.json()["matricula"] == f"{ANO}00002"  # sem buraco


def test_pula_matricula_existente_e_nao_altera_a_antiga(client, db_session):
    antigo = _aluno(db_session, 1)
    antigo.matricula = f"{ANO}00001"  # alguém digitou esta matrícula à mão antes
    db_session.commit()
    h = _secretaria(client, db_session)

    resp = client.post("/usuarios/alunos", json=_aluno_json(2), headers=h)

    assert resp.status_code == 201
    assert resp.json()["matricula"] == f"{ANO}00002"
    db_session.refresh(antigo)
    assert antigo.matricula == f"{ANO}00001"


# ----------------------------- o serviço -----------------------------

def test_proximo_numero_conta_de_um_em_um(db_session):
    assert [proximo_numero(db_session, "teste", 0) for _ in range(3)] == [1, 2, 3]


def test_novo_ano_reinicia_a_contagem_do_aluno(db_session):
    assert gerar_matricula_aluno(db_session, ano=2030) == "203000001"
    assert gerar_matricula_aluno(db_session, ano=2030) == "203000002"
    assert gerar_matricula_aluno(db_session, ano=2031) == "203100001"


def test_matricula_funcional_nao_depende_do_ano(db_session):
    assert gerar_matricula_funcional(db_session) == "P00001"
    assert gerar_matricula_funcional(db_session) == "P00002"


def test_rollback_devolve_o_numero(db_session):
    assert proximo_numero(db_session, "teste", 0) == 1
    db_session.rollback()  # o cadastro falhou: o número volta junto
    assert proximo_numero(db_session, "teste", 0) == 1
