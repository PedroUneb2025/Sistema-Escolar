export interface CursoInput { codigo: string; nome: string; grau: string; turno?: string | null; duracao_semestres?: number | null; id_departamento?: number | null }
export interface Curso extends CursoInput { id_curso: number }
export interface DisciplinaInput { carga_horaria?: number | null; nome: string; ementa: string | null }
export interface Disciplina extends DisciplinaInput { codigo: string; id_disciplina: number }
export interface MatrizInput { id_curso: number; versao_ano: string; carga_horaria_total: number; ativo: boolean }
export interface Matriz extends MatrizInput { id_matriz: number }
export type MatrizUpdate = Pick<MatrizInput, 'carga_horaria_total' | 'ativo'>;
