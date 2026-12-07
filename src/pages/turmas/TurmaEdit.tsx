import { useEffect, useState } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import { TurmaForm } from './TurmaForm';
import { turmaService } from '../../services/turmaService';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { Icon } from '../../components/Icon';
import type { Turma, TurmaFormData } from '../../types/turma';

export function TurmaEdit() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [turma, setTurma] = useState<Turma | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [erroCarregamento, setErroCarregamento] = useState<string | null>(null);

  useEffect(() => {
    async function carregarTurma() {
      if (!id) return;
      setIsLoading(true);
      setErroCarregamento(null);

      try {
        const dados = await turmaService.obterPorId(id);
        setTurma(dados);
      } catch (error) {
        setErroCarregamento(
          error instanceof Error
            ? error.message
            : 'Não foi possível carregar os dados da turma para edição.',
        );
      } finally {
        setIsLoading(false);
      }
    }

    carregarTurma();
  }, [id]);

  const handleUpdateTurma = async (data: TurmaFormData) => {
    if (!id) return;
    setIsSubmitting(true);
    try {
      const atualizada = await turmaService.atualizar(id, data);
      navigate('/turmas', {
        state: {
          mensagemSucesso: `Turma ${data.codigo} atualizada com sucesso!`,
          alertas: atualizada?.alertas ?? [],
        },
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="loading-state-container">
        <LoadingSpinner />
        <p>Carregando dados da turma...</p>
      </div>
    );
  }

  if (erroCarregamento || !turma) {
    return (
      <div className="turma-error-state">
        <div className="error-card">
          <Icon name="alertTriangle" size={40} />
          <h3>Turma não encontrada</h3>
          <p>{erroCarregamento ?? 'A turma solicitada não foi localizada no sistema acadêmico.'}</p>
          <Link to="/turmas" className="primary-button">
            Voltar para listagem de turmas
          </Link>
        </div>
      </div>
    );
  }

  const initialData: TurmaFormData = {
    codigo: turma.codigo,
    idDisciplina: turma.idDisciplina ?? 0,
    idProfessor: turma.idProfessor ?? 0,
    semestre: turma.semestre,
    diaSemana: turma.diaSemana,
    horarioInicio: turma.horarioInicio,
    horarioFim: turma.horarioFim,
    idSala: turma.idSala ?? 0,
    vagas: turma.vagas,
    status: turma.status,
    encontros: turma.encontros?.map((e) => ({
      diaSemana: e.diaSemana,
      horarioInicio: e.horarioInicio,
      horarioFim: e.horarioFim,
      idSala: e.idSala,
    })),
  };

  return (
    <div className="turma-page">
      <TurmaForm
        formTitle={`Editar Turma: ${turma.codigo}`}
        formSubtitle={`Alteração de dados acadêmicos, horários e alocação física da turma.`}
        submitButtonText="Salvar Alterações"
        initialData={initialData}
        isSubmitting={isSubmitting}
        onSubmit={handleUpdateTurma}
      />
    </div>
  );
}

