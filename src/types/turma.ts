export type DiaSemana =
  | 'Segunda-feira'
  | 'Terça-feira'
  | 'Quarta-feira'
  | 'Quinta-feira'
  | 'Sexta-feira'
  | 'Sábado';

// Ciclo de vida da matéria: planejada -> aberta (aceita matrícula) -> em andamento -> encerrada.
// 'cancelada' vale a partir de qualquer uma. 'fechada' é o nome antigo (a API devolve 'em andamento').
export type StatusTurma =
  | 'planejada'
  | 'aberta'
  | 'em andamento'
  | 'encerrada'
  | 'cancelada'
  | 'fechada';

export type NaturezaTurma = 'obrigatoria' | 'optativa';

export interface Encontro {
  id?: number;
  diaSemana: DiaSemana;
  diaSemanaNumero?: number;
  horarioInicio: string;
  horarioFim: string;
  idSala: number;
  sala?: string;
}

export interface EncontroWrite {
  diaSemana: DiaSemana;
  horarioInicio: string;
  horarioFim: string;
  idSala: number;
}

export interface Turma {
  id: string;
  idDisciplina?: number;
  idProfessor?: number;
  idSala?: number;
  codigo: string;          // Ex: "MAT0123-T01"
  disciplina: string;      // Ex: "Cálculo Diferencial e Integral I"
  professor: string;       // Ex: "Prof. Dr. Carlos Eduardo"
  semestre: string;        // Ex: "2026.1"
  diaSemana: DiaSemana;
  horarioInicio: string;   // Ex: "08:00"
  horarioFim: string;      // Ex: "10:00"
  sala: string;            // Ex: "Pavilhão 2 - Sala 104"
  vagas: number;           // Ex: 40
  vagasOcupadas: number;   // Ex: 28
  status: StatusTurma;
  idOferta?: number | null;
  semestreCurso?: number | null;
  identificador?: string | null;
  natureza?: NaturezaTurma | null;
  cargaHoraria?: number | null;
  encontros?: Encontro[];
  alertas?: string[];
}

export type TurmaFormData = Omit<Turma, 'id' | 'vagasOcupadas' | 'disciplina' | 'professor' | 'sala' | 'idDisciplina' | 'idProfessor' | 'idSala' | 'encontros' | 'alertas'> & {
  idDisciplina: number;
  idProfessor: number;
  idSala: number;
  encontros?: EncontroWrite[];
};

export interface TurmaFiltros {
  busca: string;
  semestre: string;
  status: string;
}

export interface ScheduleConflictErrorDetails {
  tipo: 'conflito_horario';
  mensagem: string;
  conflitoCom?: {
    turmaId: string;
    codigo: string;
    disciplina: string;
    professor: string;
    sala: string;
    diaSemana: string;
    horarioInicio: string;
    horarioFim: string;
  };
}

