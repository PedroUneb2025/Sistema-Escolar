"""Contratos (pydantic) de turma: o corpo antigo continua válido e o novo é aceito.

Rodam sem banco:  pytest tests/test_schemas_turma.py --noconftest
"""
import pytest
from pydantic import ValidationError

from app.schemas.turma import (
    ChamadaWrite,
    EncontrosAdd,
    NotaFrequenciaUpdate,
    TurmaRead,
    TurmaWrite,
)

BASE = {"codigo": "MAT0101-T01", "idDisciplina": 1, "idProfessor": 2, "vagas": 30}


def test_corpo_antigo_com_um_horario_continua_valido():
    t = TurmaWrite(**BASE, semestre="2026.1", idSala=3, diaSemana="Segunda-feira",
                   horarioInicio="08:00", horarioFim="10:00", status="aberta")
    assert t.encontros is None and t.idOferta is None and t.semestre == "2026.1"


def test_corpo_novo_com_oferta_e_encontros():
    t = TurmaWrite(**BASE, idOferta=1, semestreCurso=2, identificador="A", natureza="optativa",
                   encontros=[{"idSala": 1, "diaSemana": "Terça-feira", "horarioInicio": "08:00",
                               "horarioFim": "10:00"}])
    assert t.semestre is None and t.status is None  # a oferta e o default decidem
    assert t.encontros[0].idSala == 1


def test_validacoes_basicas():
    with pytest.raises(ValidationError):
        TurmaWrite(**{**BASE, "codigo": ""})
    with pytest.raises(ValidationError):
        TurmaWrite(**BASE, semestreCurso=0)
    with pytest.raises(ValidationError):
        EncontrosAdd(encontros=[])


def test_resposta_de_turma_sem_encontro_nao_quebra():
    r = TurmaRead(id="1", codigo="A", disciplina="D", professor="P", semestre="2026.1", vagas=10,
                  vagasOcupadas=0, status="planejada", idDisciplina=1, idProfessor=1)
    assert r.diaSemana is None and r.encontros == [] and r.alertas == []


def test_patch_de_notas_distingue_campo_omitido_de_campo_nulo():
    assert NotaFrequenciaUpdate(nota_1=8).model_fields_set == {"nota_1"}
    assert NotaFrequenciaUpdate(nota_2=None).model_fields_set == {"nota_2"}
    assert NotaFrequenciaUpdate().model_fields_set == set()


def test_chamada_faltas_nao_pode_ser_negativa():
    ChamadaWrite(registros=[{"idMatriculaTurma": 1, "faltas": 0}])
    with pytest.raises(ValidationError):
        ChamadaWrite(registros=[{"idMatriculaTurma": 1, "faltas": -1}])
    assert ChamadaWrite(registros=[{"idMatriculaTurma": 1}]).registros[0].faltas == 0
