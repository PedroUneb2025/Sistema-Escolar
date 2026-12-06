from tests.helpers import _aluno, _headers, _professor, _turma, _usuario


def _sec(client, db):
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    return _headers(client, "sec@sga.edu")


def _periodo(client, h, codigo="2027.1", inicio="2027-02-01", fim="2027-06-30", atual=False):
    return client.post("/periodos", json={"codigo": codigo, "dataInicio": inicio, "dataFim": fim, "atual": atual}, headers=h)


def _corpo(codigo="2027.1", inicio="2027-02-01", fim="2027-06-30", atual=False):
    return {"codigo": codigo, "dataInicio": inicio, "dataFim": fim, "atual": atual}


def _curso(client, h, codigo="ADS"):
    return client.post("/cursos", json={"codigo": codigo, "nome": "Curso " + codigo, "grau": "Bacharelado"}, headers=h).json()["id_curso"]


def test_data_final_tem_que_ser_maior_que_a_inicial(client, db_session):
    h = _sec(client, db_session)

    assert _periodo(client, h, inicio="2027-06-30", fim="2027-02-01").status_code == 422
    assert _periodo(client, h, inicio="2027-02-01", fim="2027-02-01").status_code == 422
    assert _periodo(client, h).status_code == 201


def test_obter_periodo(client, db_session):
    h = _sec(client, db_session)
    i = _periodo(client, h).json()["id"]

    assert client.get(f"/periodos/{i}", headers=h).json()["codigo"] == "2027.1"
    assert client.get("/periodos/999", headers=h).status_code == 404


def test_editar_periodo(client, db_session):
    h = _sec(client, db_session)
    a = _periodo(client, h).json()["id"]
    _periodo(client, h, codigo="2027.2", inicio="2027-08-01", fim="2027-12-15")

    ok = client.put(f"/periodos/{a}", json=_corpo(fim="2027-07-15"), headers=h)  # mantém o próprio código
    dup = client.put(f"/periodos/{a}", json=_corpo(codigo="2027.2"), headers=h)
    datas = client.put(f"/periodos/{a}", json=_corpo(inicio="2027-06-30", fim="2027-02-01"), headers=h)

    assert ok.status_code == 200 and ok.json()["dataFim"] == "2027-07-15"
    assert dup.status_code == 409
    assert datas.status_code == 422
    assert client.put("/periodos/999", json=_corpo(), headers=h).status_code == 404


def test_so_um_periodo_e_o_atual(client, db_session):
    h = _sec(client, db_session)
    a = _periodo(client, h, atual=True).json()["id"]
    b = _periodo(client, h, codigo="2027.2", inicio="2027-08-01", fim="2027-12-15", atual=True).json()["id"]

    estado = {p["id"]: p["atual"] for p in client.get("/periodos", headers=h).json()}
    assert estado == {a: False, b: True}

    client.put(f"/periodos/{a}", json=_corpo(atual=True), headers=h)
    estado = {p["id"]: p["atual"] for p in client.get("/periodos", headers=h).json()}
    assert estado == {a: True, b: False}


def test_nao_troca_o_codigo_de_periodo_com_materias(client, db_session):
    h = _sec(client, db_session)
    i = _periodo(client, h).json()["id"]
    turma = _turma(db_session, _professor(db_session, 1), "T1")
    turma.semestre_letivo = "2027.1"
    db_session.commit()

    troca = client.put(f"/periodos/{i}", json=_corpo(codigo="2027.9"), headers=h)
    mesmo = client.put(f"/periodos/{i}", json=_corpo(fim="2027-07-01"), headers=h)

    assert troca.status_code == 409 and "matéria" in troca.json()["detail"]
    assert mesmo.status_code == 200


def test_excluir_periodo(client, db_session):
    h = _sec(client, db_session)
    livre = _periodo(client, h, codigo="2030.1").json()["id"]
    com_oferta = _periodo(client, h, codigo="2031.1").json()["id"]
    com_materia = _periodo(client, h, codigo="2032.1").json()["id"]
    client.post("/ofertas", json={"idCurso": _curso(client, h), "idPeriodo": com_oferta}, headers=h)
    turma = _turma(db_session, _professor(db_session, 1), "T1")
    turma.semestre_letivo = "2032.1"
    db_session.commit()

    assert client.delete(f"/periodos/{livre}", headers=h).status_code == 204
    assert client.get(f"/periodos/{livre}", headers=h).status_code == 404
    assert client.delete(f"/periodos/{com_oferta}", headers=h).status_code == 409
    assert client.delete(f"/periodos/{com_materia}", headers=h).status_code == 409
    assert client.delete("/periodos/999", headers=h).status_code == 404


def test_excluir_oferta(client, db_session):
    h = _sec(client, db_session)
    p = _periodo(client, h).json()["id"]
    livre = client.post("/ofertas", json={"idCurso": _curso(client, h, "A"), "idPeriodo": p}, headers=h).json()["id"]
    usada = client.post("/ofertas", json={"idCurso": _curso(client, h, "B"), "idPeriodo": p}, headers=h).json()["id"]
    turma = _turma(db_session, _professor(db_session, 1), "T1")
    turma.id_oferta = usada
    db_session.commit()

    assert client.delete(f"/ofertas/{livre}", headers=h).status_code == 204
    assert client.get(f"/ofertas/{livre}", headers=h).status_code == 404
    com_materia = client.delete(f"/ofertas/{usada}", headers=h)
    assert com_materia.status_code == 409 and "1 matéria" in com_materia.json()["detail"]
    assert client.delete("/ofertas/999", headers=h).status_code == 404


def test_aluno_le_mas_nao_altera_periodo_nem_oferta(client, db_session):
    h = _sec(client, db_session)
    i = _periodo(client, h).json()["id"]
    _aluno(db_session, 1)
    ha = _headers(client, "aluno1@sga.edu")

    assert client.get(f"/periodos/{i}", headers=ha).status_code == 200
    assert client.put(f"/periodos/{i}", json=_corpo(), headers=ha).status_code == 403
    assert client.delete(f"/periodos/{i}", headers=ha).status_code == 403
    assert client.delete("/ofertas/1", headers=ha).status_code == 403
    assert client.get(f"/periodos/{i}").status_code == 401
