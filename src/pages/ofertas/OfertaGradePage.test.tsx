import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { OfertaGradePage } from './OfertaGradePage';
import { ofertaService } from '../../services/ofertaService';
import { turmaService } from '../../services/turmaService';

describe('OfertaGradePage (SCRUM-117, 120, 123, 126, 129, 132, 135)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();

    vi.spyOn(ofertaService, 'listarOfertas').mockResolvedValue([
      {
        id: 1,
        idCurso: 1,
        cursoCodigo: 'SI',
        cursoNome: 'Sistemas de Informação',
        idPeriodo: 1,
        periodo: '2026.2',
        totalMaterias: 2,
      },
    ]);
    vi.spyOn(ofertaService, 'listarCursos').mockResolvedValue([
      { id_curso: 1, codigo: 'SI', nome: 'Sistemas de Informação' },
    ]);
    vi.spyOn(ofertaService, 'listarPeriodos').mockResolvedValue([
      { id: 1, codigo: '2026.2', dataInicio: '2026-08-01', dataFim: '2026-12-20', atual: true },
    ]);
    vi.spyOn(turmaService, 'opcoes').mockResolvedValue({
      disciplinas: [{ id_disciplina: 10, codigo: 'MAT101', nome: 'Cálculo I' }],
      professores: [{ id_professor: 20, nome_completo: 'Prof. Ana' }],
      salas: [{ id_sala: 30, codigo: 'Lab 01' }],
    });
    vi.spyOn(ofertaService, 'listarProfessoresOferta').mockResolvedValue([
      {
        idProfessor: 20,
        nome: 'Prof. Ana',
        matriculaFuncional: 'P001',
        titulacao: 'Doutora',
        idDepartamento: 1,
        departamento: 'DCET',
        doDepartamento: true,
      },
    ]);
    vi.spyOn(turmaService, 'listar').mockResolvedValue([
      {
        id: '101',
        codigo: 'MAT101-A',
        disciplina: 'Cálculo I',
        professor: 'Prof. Ana',
        semestre: '2026.2',
        diaSemana: 'Segunda-feira',
        horarioInicio: '08:00',
        horarioFim: '10:00',
        sala: 'Lab 01',
        vagas: 40,
        vagasOcupadas: 38,
        status: 'planejada',
        natureza: 'obrigatoria',
        semestreCurso: 1,
        identificador: 'A',
        encontros: [
          {
            id: 1,
            diaSemana: 'Segunda-feira',
            horarioInicio: '08:00',
            horarioFim: '10:00',
            idSala: 30,
            sala: 'Lab 01',
          },
        ],
      },
    ]);
    vi.spyOn(ofertaService, 'obterGrade').mockResolvedValue({
      idOferta: 1,
      idCurso: 1,
      cursoNome: 'Sistemas de Informação',
      periodo: '2026.2',
      aulas: [
        {
          idTurma: 101,
          codigo: 'MAT101-A',
          disciplina: 'Cálculo I',
          natureza: 'obrigatoria',
          semestreCurso: 1,
          identificador: 'A',
          status: 'planejada',
          professor: 'Prof. Ana',
          sala: 'Lab 01',
          diaSemana: 'Segunda-feira',
          diaSemanaNumero: 1,
          horarioInicio: '08:00',
          horarioFim: '10:00',
          vagas: 40,
          vagasOcupadas: 38,
          alertas: ['Turma quase lotada (95% das vagas ocupadas).'],
        },
        {
          idTurma: 102,
          codigo: 'OPT202-A',
          disciplina: 'Tópicos Especiais',
          natureza: 'optativa',
          semestreCurso: 1,
          identificador: 'A',
          status: 'aberta',
          professor: 'Prof. João',
          sala: 'Sala 02',
          diaSemana: 'Segunda-feira',
          diaSemanaNumero: 1,
          horarioInicio: '08:00',
          horarioFim: '10:00',
          vagas: 30,
          vagasOcupadas: 10,
          alertas: [],
        },
      ],
      choques: [
        {
          semestreCurso: 1,
          identificador: 'A',
          diaSemana: 'Segunda-feira',
          horarioInicio: '08:00',
          horarioFim: '10:00',
          bloqueia: false,
          materias: ['MAT101-A', 'OPT202-A'],
          mensagem: 'Atenção, choque na grade (1º semestre, turma A): Cálculo I e Tópicos Especiais.',
        },
      ],
      buracos: [],
      alertas: [
        'Atenção, choque na grade (1º semestre, turma A): Cálculo I e Tópicos Especiais.',
        'Cálculo I (MAT101-A): Turma quase lotada (95% das vagas ocupadas).',
      ],
    });
  });

  it('renderiza matérias ofertadas, alertas de choque/lotação e grade visual semanal com conflitos', async () => {
    render(
      <MemoryRouter>
        <OfertaGradePage />
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'Ofertas e Grade Semanal' })).toBeVisible();
    expect(await screen.findByText('Alertas da Grade e Lotação (2)')).toBeVisible();
    expect(
      screen.getByText('Cálculo I (MAT101-A): Turma quase lotada (95% das vagas ocupadas).'),
    ).toBeVisible();

    const celulaObr = screen.getByTestId('grade-celula-MAT101-A');
    const celulaOpt = screen.getByTestId('grade-celula-OPT202-A');
    expect(celulaObr).toHaveTextContent('⚠️ Choque');
    expect(celulaOpt).toHaveTextContent('Optativa');
  });

  it('permite alterar status da matéria via seletor de status (SCRUM-123)', async () => {
    const alterarSpy = vi.spyOn(turmaService, 'alterarStatus').mockResolvedValue({
      id: '101',
      codigo: 'MAT101-A',
      disciplina: 'Cálculo I',
      professor: 'Prof. Ana',
      semestre: '2026.2',
      diaSemana: 'Segunda-feira',
      horarioInicio: '08:00',
      horarioFim: '10:00',
      sala: 'Lab 01',
      vagas: 40,
      vagasOcupadas: 38,
      status: 'aberta',
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <OfertaGradePage />
      </MemoryRouter>,
    );

    const selectStatus = await screen.findByLabelText('Status da matéria MAT101-A');
    await user.selectOptions(selectStatus, 'aberta');

    await waitFor(() => {
      expect(alterarSpy).toHaveBeenCalledWith('101', 'aberta');
    });
  });

  it('exibe mensagem de conflito 409 ao adicionar matéria com choque de professor/sala (SCRUM-126)', async () => {
    vi.spyOn(turmaService, 'criar').mockRejectedValueOnce(
      new Error('Conflito de horário: o professor Prof. Ana já ministra a matéria Física I (turma FIS101-A).'),
    );

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <OfertaGradePage />
      </MemoryRouter>,
    );

    await screen.findByLabelText('Disciplina');
    await user.selectOptions(screen.getByLabelText('Disciplina'), '10');
    await user.type(screen.getByLabelText('Código da turma'), 'MAT101-B');
    await user.selectOptions(screen.getByLabelText('Professor responsável'), '20');
    await user.selectOptions(screen.getByLabelText('Sala #1'), '30');

    await user.click(screen.getByRole('button', { name: 'Adicionar à oferta' }));

    const alerta = await screen.findByTestId('oferta-conflict-alert');
    expect(alerta).toBeVisible();
    expect(alerta).toHaveTextContent('FIS101-A');
  });
});
