import { api } from './api';

export interface RegistroChamadaRead {
  idMatriculaTurma: number;
  idAluno: number;
  matricula: string;
  nome: string;
  faltas: number;
  justificativa: string | null;
  frequencia: number | null;
}

export interface ChamadaRead {
  idTurma: number;
  data: string;
  conteudoMinistrado: string | null;
  cargaHoraria: number | null;
  aviso: string | null;
  registros: RegistroChamadaRead[];
}

export interface RegistroChamadaWrite {
  idMatriculaTurma: number;
  faltas: number;
  justificativa?: string | null;
}

export interface ChamadaWrite {
  conteudoMinistrado?: string | null;
  registros: RegistroChamadaWrite[];
}

export interface AlunoNaTurma {
  id_matricula_turma: number;
  id_aluno: number;
  matricula: string;
  nome_completo: string;
  situacao: string;
  nota_final: number | null;
  frequencia: number | null;
}

export interface TurmaAlunosRead {
  id_turma: number;
  codigo_turma: string;
  semestre_letivo: string;
  disciplina_nome: string;
  vagas_totais: number;
  total_alunos: number;
  alunos: AlunoNaTurma[];
}

export interface NotaFrequenciaUpdate {
  nota_1?: number | null;
  nota_2?: number | null;
  nota_3?: number | null;
  nota_final?: number | null;
  frequencia?: number | null;
}

export interface MatriculaNotasRead {
  id_matricula_turma: number;
  id_turma: number;
  id_aluno: number;
  situacao: string;
  nota_1: number | null;
  nota_2: number | null;
  nota_3: number | null;
  nota_final: number | null;
  frequencia: number | null;
  situacao_prevista: string | null;
}

export interface ResumoTurmaRead {
  idTurma: number;
  totalAlunos: number;
  mediaNotas: number | null;
  frequenciaMedia: number | null;
  contagemPorSituacao: Record<string, number>;
  situacaoPrevista: Record<string, number>;
}

export interface EncerramentoRead {
  idTurma: number;
  status: string;
  encerradaPor: string;
  encerradaEm: string;
  contagem: Record<string, number>;
  matriculas: {
    idMatriculaTurma: number;
    idAluno: number;
    situacao: string;
    notaFinal: number | null;
    frequencia: number | null;
  }[];
}

export const diarioService = {
  async obterChamada(idTurma: string | number, dataAula: string): Promise<ChamadaRead> {
    return (await api.get(`/turmas/${idTurma}/chamadas/${dataAula}`)).data;
  },
  async salvarChamada(
    idTurma: string | number,
    dataAula: string,
    payload: ChamadaWrite,
  ): Promise<ChamadaRead> {
    return (await api.put(`/turmas/${idTurma}/chamadas/${dataAula}`, payload)).data;
  },
  async listarAlunosTurma(idTurma: string | number): Promise<TurmaAlunosRead> {
    return (await api.get(`/relatorios/turmas/${idTurma}/alunos`)).data;
  },
  async lancarNota(
    idTurma: string | number,
    idMatriculaTurma: number,
    payload: NotaFrequenciaUpdate,
  ): Promise<MatriculaNotasRead> {
    return (await api.patch(`/turmas/${idTurma}/matriculas/${idMatriculaTurma}`, payload)).data;
  },
  async obterResumo(idTurma: string | number): Promise<ResumoTurmaRead> {
    return (await api.get(`/turmas/${idTurma}/resumo`)).data;
  },
  async encerrarTurma(idTurma: string | number): Promise<EncerramentoRead> {
    return (await api.post(`/turmas/${idTurma}/encerrar`)).data;
  },
};
