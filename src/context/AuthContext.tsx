import { useCallback, useEffect, useMemo, useState } from 'react';
import { AuthContext } from './auth-context';
import type { ReactNode } from 'react';
import { fetchCurrentUser, loginRequest, type MeResponse } from '../services/api';
import type { AuthContextValue, AuthState, LoginCredentials, User, UserRole } from '../types/auth';

import { DEMO_ENABLED, isDemoSession, startDemoSession, endDemoSession } from '../services/demoMode';
import { getApiError } from '../services/apiError';

const demoUser: User = { id: 'demo', email: 'secretaria@exemplo.com', status: 'ativo', perfis: ['secretaria'] };
const demoAluno: User = { id: 'aluno-demo', email: 'aluno@uneb.br', nome: 'Aluno Demonstração', status: 'ativo', perfis: ['aluno'] };
const demoDirecao: User = { id: 'direcao-demo', email: 'direcao@uneb.br', nome: 'Direção Acadêmica', status: 'ativo', perfis: ['admin', 'secretaria', 'coordenacao'] };

function toUser(me: MeResponse): User {
  if (!me || !me.id_usuario || !me.email || !Array.isArray(me.perfis) || me.status !== 'ativo') {
    throw new Error('Usuário inválido ou inativo.');
  }

  const perfisFormatados = me.perfis.map((p) => {
    const perfilLimpo = p.replace(/^ROLE_/i, '').toLowerCase();
    return perfilLimpo as UserRole;
  });

  return {
    id: String(me.id_usuario),
    email: me.email,
    status: me.status,
    perfis: perfisFormatados,
  };
}

const AUTH_STORAGE_KEYS = {
  token: '@UNEB:token',
  user: '@UNEB:user',
} as const;

const initialAuthState: AuthState = {
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: true,
};


function clearStoredSession() {
  localStorage.removeItem('@UNEB:expira_em');
  sessionStorage.removeItem('@UNEB:expira_em');
  localStorage.removeItem(AUTH_STORAGE_KEYS.token);
  localStorage.removeItem(AUTH_STORAGE_KEYS.user);
  sessionStorage.removeItem(AUTH_STORAGE_KEYS.token);
  sessionStorage.removeItem(AUTH_STORAGE_KEYS.user);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(initialAuthState);

  const logout = useCallback(() => {
    clearStoredSession();
    endDemoSession();
    setState({ ...initialAuthState, isLoading: false });
  }, []);

  const loginDemo = useCallback(() => {
    if (!DEMO_ENABLED) return;
    clearStoredSession();
    startDemoSession();
    setState({ user: demoUser, token: null, isAuthenticated: true, isLoading: false });
  }, []);

  const loginDiretoAluno = useCallback(() => {
    if (!DEMO_ENABLED) return;
    clearStoredSession();
    sessionStorage.setItem(AUTH_STORAGE_KEYS.token, 'temp-token-aluno');
    sessionStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(demoAluno));
    setState({ user: demoAluno, token: 'temp-token-aluno', isAuthenticated: true, isLoading: false });
  }, []);

  const loginDiretoDirecao = useCallback(() => {
    if (!DEMO_ENABLED) return;
    clearStoredSession();
    sessionStorage.setItem(AUTH_STORAGE_KEYS.token, 'temp-token-direcao');
    sessionStorage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(demoDirecao));
    setState({ user: demoDirecao, token: 'temp-token-direcao', isAuthenticated: true, isLoading: false });
  }, []);

  useEffect(() => {
    let active = true;
    const token = sessionStorage.getItem(AUTH_STORAGE_KEYS.token) ?? localStorage.getItem(AUTH_STORAGE_KEYS.token);
    const storedUserRaw = sessionStorage.getItem(AUTH_STORAGE_KEYS.user) ?? localStorage.getItem(AUTH_STORAGE_KEYS.user);
    
    window.addEventListener('auth:expired', logout);

    if (DEMO_ENABLED && token?.startsWith('temp-token-') && storedUserRaw) {
      try {
        const parsed = JSON.parse(storedUserRaw) as User;
        setState({ user: parsed, token, isAuthenticated: true, isLoading: false });
        return () => window.removeEventListener('auth:expired', logout);
      } catch {
        // ignora e continua
      }
    }

    if (isDemoSession()) {
      setState({ user: demoUser, token: null, isAuthenticated: true, isLoading: false });
    } else if (token && !/^(mock-|temp-token-)/.test(token)) {
      fetchCurrentUser()
        .then((me) => {
          if (active) setState({ user: toUser(me), token, isAuthenticated: true, isLoading: false });
        })
        .catch(() => {
          if (active) logout();
        });
    } else {
      logout();
    }

    return () => {
      active = false;
      window.removeEventListener('auth:expired', logout);
    };
  }, [logout]);

  const login = useCallback(
    async ({ email, password, remember = false }: LoginCredentials) => {
      endDemoSession();
      clearStoredSession();
      setState({ ...initialAuthState, isLoading: true });

      try {
        const { access_token: token, expira_em } = await loginRequest(email.trim(), password);

        if (!token || typeof token !== 'string') {
          throw new Error('Resposta de autenticação inválida.');
        }

        const storage = remember ? localStorage : sessionStorage;
        storage.setItem(AUTH_STORAGE_KEYS.token, token);

        if (expira_em) storage.setItem('@UNEB:expira_em', expira_em);
        const meData = await fetchCurrentUser();
        const user = toUser(meData);
        
        storage.setItem(AUTH_STORAGE_KEYS.user, JSON.stringify(user));
        
        setState({ user, token, isAuthenticated: true, isLoading: false });
        return user;
      } catch (error) {
        logout();
        throw new Error(getApiError(error, 'Não foi possível entrar. Tente novamente.'), { cause: error });
      }
    },
    [logout],
  );

  const [avisar, setAvisar] = useState(false);
  useEffect(() => {
    setAvisar(false);
    if (!state.token) return;
    const valor = sessionStorage.getItem('@UNEB:expira_em') ?? localStorage.getItem('@UNEB:expira_em');
    if (!valor) return;
    const fim = Date.parse(valor);
    const verificar = () => {
      if (Date.now() >= fim) logout();
      else setAvisar(fim - Date.now() <= 60_000);
    };
    verificar();
    const aviso = window.setTimeout(verificar, Math.max(0, fim - Date.now() - 60_000));
    const sair = window.setTimeout(verificar, Math.max(0, fim - Date.now()));
    window.addEventListener('focus', verificar);
    return () => {
      window.clearTimeout(aviso);
      window.clearTimeout(sair);
      window.removeEventListener('focus', verificar);
    };
  }, [state.token, logout]);

  const temPerfil = useCallback(
    (perfilRequerido: UserRole): boolean => {
      if (!state.user?.perfis) return false;
      return state.user.perfis.includes(perfilRequerido);
    },
    [state.user],
  );

  const temAlgumPerfil = useCallback(
    (perfisPermitidos: UserRole[]): boolean => {
      if (!state.user?.perfis) return false;
      return state.user.perfis.some((p) => perfisPermitidos.includes(p));
    },
    [state.user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, login, loginDemo, loginDiretoAluno, loginDiretoDirecao, logout, temPerfil, temAlgumPerfil }),
    [login, loginDemo, loginDiretoAluno, loginDiretoDirecao, logout, temPerfil, temAlgumPerfil, state],
  );

  return <AuthContext.Provider value={value}>{avisar && state.user && <p role="status">Sua sessão termina em menos de um minuto. Salve o que estiver editando.</p>}{children}</AuthContext.Provider>;
}
