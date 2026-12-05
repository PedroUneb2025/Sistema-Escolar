"""Oferta de curso, matérias na grade, choques, alertas de lotação e GET /ofertas/{id}/grade."""

from app.models.curriculo import Curso, Departamento
from app.models.sala import Sala
from tests.helpers import _disciplina, _headers, _professor, _usuario


def _base(db, client):
    """Curso, período e oferta criados pela API; devolve (headers, id_oferta, salas, disciplinas)."""
    _usuario(db, "sec@sga.edu", "SECRETARIA")
    h = _headers(client, "sec@sga.edu")
    curso = Curso(codigo="ADS", nome="Análise de Sistemas", grau="Tecnólogo")
    db.add(curso)
    salas = [Sala(codigo=f"S{i}", bloco_predio="A", capacidade=40) for i in range(1, 5)]
    db.add_all(salas)
    db.commit()
    periodo = client.post("/periodos", json={"codigo": "2026.2", "dataInicio": "2026-08-01",
                                              "dataFim": "2026-12-15", "atual": True}, headers=h)
    assert periodo.status_code == 201
    oferta = client.post("/ofertas", json={"idCurso": curso.id_curso,
                                           "idPeriodo": periodo.json()["id"]}, headers=h)
    assert oferta.status_code == 201
    discs = [_disciplina(db, f"D{i}", f"Matéria {i}", carga_horaria=60) for i in range(1, 6)]
    return h, oferta.json()["id"], salas, discs


def _materia(oferta, disc, prof, salas_e_dias, **extra):
    """salas_e_dias: [(sala, 'Segunda-feira', '08:00', '10:00'), ...]"""
    corpo = {
        "codigo": f"{disc.codigo}-A",
        "idDisciplina": disc.id_disciplina,
        "idProfessor": prof.id_professor,
        "vagas": 30,
        "idOferta": oferta,
        "semestreCurso": 1,
        "identificador": "A",
        "natureza": "obrigatoria",
        "encontros": [
            {"idSala": s.id_sala, "diaSemana": d, "horarioInicio": i, "horarioFim": f}
            for s, d, i, f in salas_e_dias
        ],
    }
    corpo.update(extra)
    return corpo


# --------------------------- período e oferta ---------------------------

def test_periodo_e_oferta_unica_por_curso_e_periodo(client, db_session):
    h, id_oferta, _, _ = _base(db_session, client)
    oferta = client.get(f"/ofertas/{id_oferta}", headers=h).json()

    repetida = client.post("/ofertas", json={"idCurso": oferta["idCurso"],
                                             "idPeriodo": oferta["idPeriodo"]}, headers=h)
    periodo_repetido = client.post("/periodos", json={"codigo": "2026.2", "dataInicio": "2026-08-01",
                                                      "dataFim": "2026-12-15"}, headers=h)
    datas_invertidas = client.post("/periodos", json={"codigo": "2027.1", "dataInicio": "2027-06-01",
                                                      "dataFim": "2027-02-01"}, headers=h)

    assert repetida.status_code == 409
    assert periodo_repetido.status_code == 409
    assert datas_invertidas.status_code == 422
    assert oferta["periodo"] == "2026.2" and oferta["totalMaterias"] == 0


def test_so_quem_administra_cria_oferta(client, db_session):
    h, _, _, _ = _base(db_session, client)
    _usuario(db_session, "aluno@sga.edu", "ALUNO")

    resp = client.post("/periodos", json={"codigo": "2027.1", "dataInicio": "2027-02-01",
                                          "dataFim": "2027-06-30"}, headers=_headers(client, "aluno@sga.edu"))

    assert resp.status_code == 403


# ------------------------- matéria na oferta (14) -------------------------

def test_cria_materia_na_oferta_com_varios_encontros(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)

    resp = client.post("/turmas", headers=h, json=_materia(oferta, discs[0], prof, [
        (salas[0], "Segunda-feira", "08:00", "10:00"),
        (salas[1], "Quarta-feira", "10:00", "12:00"),
    ]))

    assert resp.status_code == 201
    t = resp.json()
    assert t["semestre"] == "2026.2"  # vem do período da oferta
    assert t["status"] == "planejada"  # com oferta, nasce planejada
    assert t["natureza"] == "obrigatoria" and t["semestreCurso"] == 1 and t["identificador"] == "A"
    assert t["idOferta"] == oferta
    assert [e["diaSemana"] for e in t["encontros"]] == ["Segunda-feira", "Quarta-feira"]
    assert [e["sala"] for e in t["encontros"]] == ["S1", "S2"]
    # campos do contrato antigo = 1º encontro
    assert (t["diaSemana"], t["sala"], t["horarioInicio"]) == ("Segunda-feira", "S1", "08:00")
    assert client.get(f"/ofertas/{oferta}", headers=h).json()["totalMaterias"] == 1


def test_materia_na_oferta_exige_natureza_e_semestre_do_curso(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)
    enc = [(salas[0], "Segunda-feira", "08:00", "10:00")]

    sem_natureza = _materia(oferta, discs[0], prof, enc)
    del sem_natureza["natureza"]
    sem_semestre = _materia(oferta, discs[0], prof, enc)
    del sem_semestre["semestreCurso"]
    semestre_errado = _materia(oferta, discs[0], prof, enc, semestre="2025.1")
    natureza_ruim = _materia(oferta, discs[0], prof, enc, natureza="facultativa")

    assert client.post("/turmas", headers=h, json=sem_natureza).status_code == 422
    assert client.post("/turmas", headers=h, json=sem_semestre).status_code == 422
    assert client.post("/turmas", headers=h, json=semestre_errado).status_code == 422
    assert client.post("/turmas", headers=h, json=natureza_ruim).status_code == 422
    assert client.post("/turmas", headers=h, json=_materia(999, discs[0], prof, enc)).status_code == 404


def test_turma_antiga_sem_oferta_continua_funcionando(client, db_session):
    h, _, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)

    resp = client.post("/turmas", headers=h, json={
        "codigo": "ANTIGA-1", "idDisciplina": discs[0].id_disciplina, "idProfessor": prof.id_professor,
        "idSala": salas[0].id_sala, "semestre": "2026.2", "diaSemana": "Terça-feira",
        "horarioInicio": "08:00", "horarioFim": "10:00", "vagas": 30, "status": "aberta",
    })

    assert resp.status_code == 201
    assert resp.json()["status"] == "aberta" and resp.json()["idOferta"] is None
    assert len(resp.json()["encontros"]) == 1


# ------------------- choque na grade (6): obrigatória x optativa -------------------

def test_duas_obrigatorias_no_mesmo_horario_retorna_409(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)
    dia = "Segunda-feira"
    assert client.post("/turmas", headers=h, json=_materia(
        oferta, discs[0], p1, [(salas[0], dia, "08:00", "10:00")])).status_code == 201

    resp = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[1], p2, [(salas[1], dia, "09:00", "11:00")]))

    assert resp.status_code == 409
    assert "Choque na grade" in resp.json()["detail"]
    assert "Matéria 1" in resp.json()["detail"] and "Matéria 2" in resp.json()["detail"]


def test_com_optativa_salva_e_devolve_alerta(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)
    dia = "Segunda-feira"
    client.post("/turmas", headers=h, json=_materia(oferta, discs[0], p1, [(salas[0], dia, "08:00", "10:00")]))

    resp = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[1], p2, [(salas[1], dia, "09:00", "11:00")], natureza="optativa"))

    assert resp.status_code == 201
    alertas = resp.json()["alertas"]
    assert len(alertas) == 1
    assert "optativa" in alertas[0] and "Matéria 1" in alertas[0] and "Matéria 2" in alertas[0]


def test_semestre_do_curso_ou_turma_diferente_nao_choca(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    p1, p2, p3 = (_professor(db_session, n) for n in (1, 2, 3))
    dia = "Segunda-feira"
    client.post("/turmas", headers=h, json=_materia(oferta, discs[0], p1, [(salas[0], dia, "08:00", "10:00")]))

    outro_semestre = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[1], p2, [(salas[1], dia, "08:00", "10:00")], semestreCurso=2))
    outra_turma = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[2], p3, [(salas[2], dia, "08:00", "10:00")], identificador="B"))

    assert outro_semestre.status_code == 201 and outro_semestre.json()["alertas"] == []
    assert outra_turma.status_code == 201 and outra_turma.json()["alertas"] == []


def test_editar_a_propria_materia_nao_conflita_com_ela_mesma(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)
    corpo = _materia(oferta, discs[0], prof, [(salas[0], "Segunda-feira", "08:00", "10:00")])
    criada = client.post("/turmas", headers=h, json=corpo).json()

    corpo["vagas"] = 25
    resp = client.put(f"/turmas/{criada['id']}", headers=h, json=corpo)

    assert resp.status_code == 200 and resp.json()["vagas"] == 25


# ----------- conflito de professor e de espaço (8), em qualquer curso -----------

def test_mesmo_professor_em_outra_oferta_e_outro_curso_retorna_409_com_a_materia(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)
    client.post("/turmas", headers=h, json=_materia(oferta, discs[0], prof, [
        (salas[0], "Segunda-feira", "08:00", "10:00"),
        (salas[0], "Quarta-feira", "08:00", "10:00"),
    ]))
    # Outro curso, mesmo período.
    outro = Curso(codigo="SI", nome="Sistemas de Informação", grau="Bacharelado")
    db_session.add(outro)
    db_session.commit()
    periodo = client.get("/periodos", headers=h).json()[0]["id"]
    oferta2 = client.post("/ofertas", json={"idCurso": outro.id_curso, "idPeriodo": periodo}, headers=h).json()["id"]

    # O choque só existe no 2º encontro (quarta): vale para todos os encontros.
    resp = client.post("/turmas", headers=h, json=_materia(oferta2, discs[1], prof, [
        (salas[1], "Terça-feira", "08:00", "10:00"),
        (salas[2], "Quarta-feira", "09:00", "11:00"),
    ]))

    assert resp.status_code == 409
    detalhe = resp.json()["detail"]
    assert "professor Professor 1" in detalhe and "Matéria 1" in detalhe and "Quarta-feira" in detalhe


def test_mesma_sala_em_outro_departamento_retorna_409(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)
    client.post("/turmas", headers=h, json=_materia(oferta, discs[0], p1, [(salas[0], "Sexta-feira", "14:00", "16:00")]))

    resp = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[1], p2, [(salas[0], "Sexta-feira", "15:00", "17:00")], identificador="Z"))

    assert resp.status_code == 409
    assert "sala S1" in resp.json()["detail"] and "Matéria 1" in resp.json()["detail"]


def test_encontros_da_mesma_materia_nao_podem_se_sobrepor(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)

    resp = client.post("/turmas", headers=h, json=_materia(oferta, discs[0], prof, [
        (salas[0], "Segunda-feira", "08:00", "10:00"),
        (salas[1], "Segunda-feira", "09:00", "11:00"),
    ]))

    assert resp.status_code == 422
    assert "se sobrepõem" in resp.json()["detail"]


def test_materia_cancelada_nao_gera_conflito(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)
    enc = [(salas[0], "Segunda-feira", "08:00", "10:00")]
    primeira = client.post("/turmas", headers=h, json=_materia(oferta, discs[0], prof, enc)).json()
    assert client.patch(f"/turmas/{primeira['id']}/status", json={"status": "cancelada"}, headers=h).status_code == 200

    resp = client.post("/turmas", headers=h, json=_materia(oferta, discs[1], prof, enc))

    assert resp.status_code == 201


# ------------------------- alerta de lotação (4) -------------------------

def test_sala_menor_que_as_vagas_gera_alerta_mas_salva(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)

    resp = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[0], prof, [(salas[0], "Segunda-feira", "08:00", "10:00")], vagas=50))

    assert resp.status_code == 201
    assert len(resp.json()["alertas"]) == 1
    assert "comporta 40" in resp.json()["alertas"][0] and "50 vagas" in resp.json()["alertas"][0]


# ------------------------------ grade (1, 2, 3) ------------------------------

def test_grade_traz_aulas_choques_buracos_e_alertas(client, db_session):
    h, oferta, salas, discs = _base(db_session, client)
    p1, p2, p3 = (_professor(db_session, n) for n in (1, 2, 3))
    client.post("/turmas", headers=h, json=_materia(oferta, discs[0], p1, [
        (salas[0], "Segunda-feira", "08:00", "10:00"),
        (salas[0], "Quarta-feira", "08:00", "10:00"),
    ]))
    client.post("/turmas", headers=h, json=_materia(oferta, discs[1], p2, [
        (salas[1], "Segunda-feira", "14:00", "16:00")]))  # deixa um buraco de 10h às 14h
    optativa = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[2], p3, [(salas[2], "Quarta-feira", "09:00", "11:00")], natureza="optativa"))
    assert optativa.status_code == 201

    resp = client.get(f"/ofertas/{oferta}/grade", headers=h)

    assert resp.status_code == 200
    grade = resp.json()
    assert grade["periodo"] == "2026.2" and grade["cursoNome"] == "Análise de Sistemas"
    assert len(grade["aulas"]) == 4  # um item por encontro
    assert [a["diaSemanaNumero"] for a in grade["aulas"]] == [1, 1, 3, 3]
    assert len(grade["choques"]) == 1
    choque = grade["choques"][0]
    assert choque["bloqueia"] is False and choque["diaSemana"] == "Quarta-feira"
    assert (choque["horarioInicio"], choque["horarioFim"]) == ("09:00", "10:00")
    assert len(grade["buracos"]) == 1
    buraco = grade["buracos"][0]
    assert (buraco["diaSemana"], buraco["horarioInicio"], buraco["horarioFim"], buraco["minutos"]) == (
        "Segunda-feira", "10:00", "14:00", 240)
    assert any("Buraco na grade" in a for a in grade["alertas"])
    assert any("Atenção, choque na grade" in a for a in grade["alertas"])


def test_grade_de_oferta_inexistente_404_e_aluno_pode_ver(client, db_session):
    h, oferta, _, _ = _base(db_session, client)
    _usuario(db_session, "aluno@sga.edu", "ALUNO")

    assert client.get("/ofertas/999/grade", headers=h).status_code == 404
    assert client.get(f"/ofertas/{oferta}/grade", headers=_headers(client, "aluno@sga.edu")).status_code == 200
    assert client.get(f"/ofertas/{oferta}/grade").status_code == 401


def test_grade_marca_turma_lotada(client, db_session):
    from app.models.turma import MatriculaTurma
    from tests.helpers import _aluno

    h, oferta, salas, discs = _base(db_session, client)
    prof = _professor(db_session, 1)
    t = client.post("/turmas", headers=h, json=_materia(
        oferta, discs[0], prof, [(salas[0], "Segunda-feira", "08:00", "10:00")], vagas=1)).json()
    db_session.add(MatriculaTurma(id_aluno=_aluno(db_session, 1).id_aluno, id_turma=int(t["id"])))
    db_session.commit()

    grade = client.get(f"/ofertas/{oferta}/grade", headers=h).json()

    assert any("lotada" in a for a in grade["alertas"])


# --------------- professores do departamento, com a opção de outros ---------------

def test_professores_da_oferta_do_departamento_e_de_outros(client, db_session):
    h, oferta, _, _ = _base(db_session, client)
    ads = Departamento(nome="Computação", sigla="COMP")
    mat = Departamento(nome="Matemática", sigla="MAT")
    db_session.add_all([ads, mat])
    db_session.commit()
    p1, p2 = _professor(db_session, 1), _professor(db_session, 2)
    p1.id_departamento, p2.id_departamento = ads.id_departamento, mat.id_departamento
    curso = db_session.query(Curso).filter_by(codigo="ADS").one()
    curso.id_departamento = ads.id_departamento
    db_session.commit()

    so_depto = client.get(f"/ofertas/{oferta}/professores", headers=h).json()
    com_outros = client.get(f"/ofertas/{oferta}/professores?incluirOutros=true", headers=h).json()

    assert [p["nome"] for p in so_depto] == ["Professor 1"]
    assert so_depto[0]["doDepartamento"] is True and so_depto[0]["departamento"] == "COMP"
    assert [p["nome"] for p in com_outros] == ["Professor 1", "Professor 2"]  # do departamento primeiro
    assert com_outros[1]["doDepartamento"] is False
