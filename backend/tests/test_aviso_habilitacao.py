from tests.helpers import _disciplina, _headers, _professor, _usuario


def _preparar(client, db):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    h = _headers(client, "sec@sga.edu")
    sala = client.post("/salas", json={"codigo": "A101", "bloco_predio": "Bloco A", "capacidade": 40}, headers=h).json()
    return h, sala["id_sala"]


def _corpo(disciplina, professor, sala, codigo="T1"):
    return {
        "codigo": codigo, "idDisciplina": disciplina.id_disciplina, "idProfessor": professor.id_professor,
        "vagas": 30, "semestre": "2027.1", "diaSemana": "Segunda-feira",
        "horarioInicio": "08:00", "horarioFim": "10:00", "idSala": sala,
    }


def _habilitar(client, h, disciplina, professor):
    r = client.post(f"/disciplinas/{disciplina.id_disciplina}/professores",
                    json={"id_professor": professor.id_professor}, headers=h)
    assert r.status_code == 201


def test_professor_nao_habilitado_gera_aviso_e_a_turma_e_criada(client, db_session):
    h, sala = _preparar(client, db_session)
    disciplina = _disciplina(db_session, "D1")
    habilitado, outro = _professor(db_session, 1), _professor(db_session, 2)
    _habilitar(client, h, disciplina, habilitado)

    resp = client.post("/turmas", json=_corpo(disciplina, outro, sala), headers=h)

    assert resp.status_code == 201
    assert any("não está habilitado" in a for a in resp.json()["alertas"])
    assert client.get(f"/turmas/{resp.json()['id']}", headers=h).status_code == 200


def test_professor_habilitado_nao_gera_aviso(client, db_session):
    h, sala = _preparar(client, db_session)
    disciplina = _disciplina(db_session, "D1")
    habilitado = _professor(db_session, 1)
    _habilitar(client, h, disciplina, habilitado)

    resp = client.post("/turmas", json=_corpo(disciplina, habilitado, sala), headers=h)

    assert resp.status_code == 201 and resp.json()["alertas"] == []


def test_disciplina_sem_habilitados_nao_avisa(client, db_session):
    h, sala = _preparar(client, db_session)
    disciplina = _disciplina(db_session, "D1")

    resp = client.post("/turmas", json=_corpo(disciplina, _professor(db_session, 1), sala), headers=h)

    assert resp.status_code == 201 and resp.json()["alertas"] == []


def test_editar_turma_para_professor_nao_habilitado_avisa(client, db_session):
    h, sala = _preparar(client, db_session)
    disciplina = _disciplina(db_session, "D1")
    habilitado, outro = _professor(db_session, 1), _professor(db_session, 2)
    _habilitar(client, h, disciplina, habilitado)
    criada = client.post("/turmas", json=_corpo(disciplina, habilitado, sala), headers=h).json()

    resp = client.put(f"/turmas/{criada['id']}", json=_corpo(disciplina, outro, sala), headers=h)

    assert resp.status_code == 200
    assert any("Professor 2" in a and "não está habilitado" in a for a in resp.json()["alertas"])
