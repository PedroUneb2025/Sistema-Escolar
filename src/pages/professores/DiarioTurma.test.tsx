import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DiarioTurma } from './DiarioTurma';
import { diarioService } from '../../services/diarioService';
import { turmaService } from '../../services/turmaService';

describe('DiarioTurma (SCRUM-99, SCRUM-102, SCRUM-108)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();

    vi.spyOn(turmaService, 'obterPorId').mockResolvedValue({
      id: '10',
      codigo: 'INF101-T01',
      disciplina: 'Algoritmos',
      professor: 'Prof. Carlos',
      semestre: '2026.2',
      diaSemana: 'Segunda-feira',
      horarioInicio: '08:00',
      horarioFim: '10:00',
      sala: 'Lab 1',
      vagas: 40,
      vagasOcupadas: 1,
      status: 'em andamento',
      cargaHoraria: 60,
    });

    vi.spyOn(diarioService, 'obterChamada').mockResolvedValue({
      idTurma: 10,
      data: '2026-12-07',
      conteudoMinistrado: 'Vetores',
      cargaHoraria: null,
      aviso: 'Disciplina sem carga horária definida: frequência não calculada.',
      registros: [
        {
          idMatriculaTurma: 101,
          idAluno: 1,
          matricula: '2026001',
          nome: 'Maria Silva',
          faltas: 0,
          justificativa: null,
          frequencia: 95,
        },
      ],
    });

    vi.spyOn(diarioService, 'listarAlunosTurma').mockResolvedValue({
      id_turma: 10,
      codigo_turma: 'INF101-T01',
      semestre_letivo: '2026.2',
      disciplina_nome: 'Algoritmos',
      vagas_totais: 40,
      total_alunos: 1,
      alunos: [
        {
          id_matricula_turma: 101,
          id_aluno: 1,
          matricula: '2026001',
          nome_completo: 'Maria Silva',
          situacao: 'matriculado',
          nota_final: null,
          frequencia: 95,
        },
      ],
    });

    vi.spyOn(diarioService, 'obterResumo').mockResolvedValue({
      idTurma: 10,
      totalAlunos: 1,
      mediaNotas: 8.5,
      frequenciaMedia: 95,
      contagemPorSituacao: { matriculado: 1 },
      situacaoPrevista: { aprovado: 1 },
    });
  });

  function renderDiario() {
    return render(
      <MemoryRouter initialEntries={['/professor/turmas/10']}>
        <Routes>
          <Route path="/professor/turmas/:id" element={<DiarioTurma />} />
        </Routes>
      </MemoryRouter>,
    );
  }

  it('renderiza tela de chamada com aviso de carga horária e salva chamada (SCRUM-99)', async () => {
    const salvarSpy = vi.spyOn(diarioService, 'salvarChamada').mockResolvedValue({
      idTurma: 10,
      data: '2026-12-07',
      conteudoMinistrado: 'Matrizes',
      cargaHoraria: 60,
      aviso: null,
      registros: [
        {
          idMatriculaTurma: 101,
          idAluno: 1,
          matricula: '2026001',
          nome: 'Maria Silva',
          faltas: 2,
          justificativa: 'Atestado',
          frequencia: 96.7,
        },
      ],
    });

    const user = userEvent.setup();
    renderDiario();

    expect(await screen.findByText('INF101-T01 — Algoritmos')).toBeVisible();
    expect(
      await screen.findByText('Disciplina sem carga horária definida: frequência não calculada.'),
    ).toBeVisible();

    const faltasInput = screen.getByLabelText('Faltas de Maria Silva');
    await user.clear(faltasInput);
    await user.type(faltasInput, '2');

    await user.click(screen.getByRole('button', { name: /Salvar chamada/i }));

    await waitFor(() => {
      expect(salvarSpy).toHaveBeenCalledTimes(1);
    });
    expect(await screen.findByText(/Chamada de .* salva com sucesso/i)).toBeVisible();
  });

  it('calcula média na tabela de notas e envia PATCH ao salvar (SCRUM-102)', async () => {
    const patchSpy = vi.spyOn(diarioService, 'lancarNota').mockResolvedValue({
      id_matricula_turma: 101,
      id_turma: 10,
      id_aluno: 1,
      situacao: 'matriculado',
      nota_1: 8,
      nota_2: 9,
      nota_3: null,
      nota_final: 8.5,
      frequencia: 95,
      situacao_prevista: 'aprovado',
    });

    const user = userEvent.setup();
    renderDiario();

    await screen.findByText('INF101-T01 — Algoritmos');
    await user.click(screen.getByRole('tab', { name: 'Notas e Média Final' }));

    await user.type(screen.getByLabelText('Nota 1 de Maria Silva'), '8');
    await user.type(screen.getByLabelText('Nota 2 de Maria Silva'), '9');

    expect(screen.getAllByText('8.50').length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByRole('button', { name: 'Salvar' }));

    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith('10', 101, { nota_1: 8, nota_2: 9 });
    });
    expect(await screen.findByText('Notas salvas')).toBeVisible();
  });

  it('exibe modal de confirmação e encerra a turma (SCRUM-108)', async () => {
    const encerrarSpy = vi.spyOn(diarioService, 'encerrarTurma').mockResolvedValue({
      idTurma: 10,
      status: 'encerrada',
      encerradaPor: 'prof@uneb.br',
      encerradaEm: '2026-12-07T18:00:00Z',
      contagem: { aprovado: 1, reprovado_nota: 0, reprovado_falta: 0 },
      matriculas: [],
    });

    const user = userEvent.setup();
    renderDiario();

    const btnEncerrar = await screen.findByRole('button', { name: /Encerrar turma/i });
    await user.click(btnEncerrar);

    expect(screen.getByRole('dialog')).toBeVisible();
    expect(screen.getByText('Confirmar encerramento da turma')).toBeVisible();

    await user.click(screen.getByRole('button', { name: 'Confirmar encerramento' }));

    await waitFor(() => {
      expect(encerrarSpy).toHaveBeenCalledWith('10');
    });
    expect(await screen.findByText(/Turma encerrada por prof@uneb.br/i)).toBeVisible();
  });
});
