import { useEffect, useState } from 'react';
import { listarPaginas } from '../services/turmaService';
import { api } from '../services/api';
import { getApiError } from '../services/apiError';

export function useConsulta<T>(url: string | null, versao = 0, paginado = false): { dados?: T; erro?: string } {
  const [resultado, setResultado] = useState<{ chave: string; dados?: T; erro?: string }>();
  const chave = JSON.stringify([url, versao, paginado]);
  useEffect(() => {
    if (!url) return;
    const controle = new AbortController();
    const consulta = paginado ? listarPaginas(url, controle.signal) as Promise<T> : api.get<T>(url, { signal: controle.signal }).then(r => r.data);
    consulta.then(data => {
      if (!controle.signal.aborted) setResultado({ chave, dados: data });
    }).catch(err => {
      if (!controle.signal.aborted) setResultado({ chave, erro: getApiError(err, 'Falha ao consultar os dados.') });
    });
    return () => controle.abort();
  }, [url, chave, paginado]);
  return resultado?.chave === chave ? resultado : {};
}
