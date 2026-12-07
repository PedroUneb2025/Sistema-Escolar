import { api } from './api';

export interface CursoOpcao {
  id_curso: number;
  codigo: string;
  nome: string;
}

export interface PeriodoOpcao {
  id: number;
  codigo: string;
  dataInicio: string;
  dataFim: string;
  atual: boolean;
}

export interface OfertaRead {
  id: number;
  idCurso: number;
  cursoCodigo: string;
  cursoNome: string;
  idPeriodo: number;
  periodo: string;
  totalMaterias: number;
}

export interface OfertaWrite {
  idCurso: number;
  idPeriodo: number;
}

export interface ProfessorDaOferta {
  idProfessor: number;
  nome: string;
  matriculaFuncional: string;
  titulacao: string | null;
  idDepartamento: number | null;
  departamento: string | null;
  doDepartamento: boolean | null;
}

export interface AulaDaGrade {
  idTurma: number;
  codigo: string;
  disciplina: string;
  natureza: string | null;
  semestreCurso: number | null;
  identificador: string | null;
  status: string;
  professor: string;
  sala: string;
  diaSemana: string;
  diaSemanaNumero: number;
  horarioInicio: string;
  horarioFim: string;
  vagas: number;
  vagasOcupadas: number;
  alertas: string[];
}

export interface ChoqueDaGrade {
  semestreCurso: number | null;
  identificador: string | null;
  diaSemana: string;
  horarioInicio: string;
  horarioFim: string;
  bloqueia: boolean;
  materias: string[];
  mensagem: string;
}

export interface BuracoDaGrade {
  semestreCurso: number | null;
  identificador: string | null;
  diaSemana: string;
  horarioInicio: string;
  horarioFim: string;
  minutos: number;
}

export interface GradeRead {
  idOferta: number;
  idCurso: number;
  cursoNome: string;
  periodo: string;
  aulas: AulaDaGrade[];
  choques: ChoqueDaGrade[];
  buracos: BuracoDaGrade[];
  alertas: string[];
}

export const ofertaService = {
  async listarOfertas(params?: { idCurso?: number; idPeriodo?: number }): Promise<OfertaRead[]> {
    return (await api.get('/ofertas', { params })).data;
  },
  async obterOferta(idOferta: number | string): Promise<OfertaRead> {
    return (await api.get(`/ofertas/${idOferta}`)).data;
  },
  async criarOferta(dados: OfertaWrite): Promise<OfertaRead> {
    return (await api.post('/ofertas', dados)).data;
  },
  async excluirOferta(idOferta: number | string): Promise<void> {
    await api.delete(`/ofertas/${idOferta}`);
  },
  async listarCursos(): Promise<CursoOpcao[]> {
    return (await api.get('/cursos')).data;
  },
  async listarPeriodos(): Promise<PeriodoOpcao[]> {
    return (await api.get('/periodos')).data;
  },
  async listarProfessoresOferta(
    idOferta: number | string,
    incluirOutros = false,
  ): Promise<ProfessorDaOferta[]> {
    return (
      await api.get(`/ofertas/${idOferta}/professores`, {
        params: { incluirOutros },
      })
    ).data;
  },
  async obterGrade(idOferta: number | string): Promise<GradeRead> {
    return (await api.get(`/ofertas/${idOferta}/grade`)).data;
  },
};
