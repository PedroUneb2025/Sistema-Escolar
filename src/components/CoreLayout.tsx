import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { isDemoSession } from '../services/demoMode';
import { Icon } from './Icon';
import type { IconName } from './Icon';

interface NavigationItem {
  to: string;
  label: string;
  icon: IconName;
  end?: boolean;
}

const studentNavigation: NavigationItem[] = [
  { to: '/aluno/dashboard', label: 'Início', icon: 'home', end: true },
  { to: '/aluno/matriculas', label: 'Matrícula online', icon: 'book' },
  { to: '/aluno/consulta', label: 'Consulta acadêmica (Notas & Horários)', icon: 'chart' },
  { to: '/aluno/comprovante', label: 'Comprovante de matrícula', icon: 'file' },
  { to: '/aluno/documentos', label: 'Documentos', icon: 'file' },
];

const staffNavigation: NavigationItem[] = [
  { to: '/secretaria/gestao', label: 'Visão geral', icon: 'home', end: true },
  { to: '/turmas', label: 'Turmas e disciplinas', icon: 'book' },
  { to: '/alunos', label: 'Alunos', icon: 'users' },
  { to: '/professores', label: 'Professores', icon: 'users' },

];

const roleLabels: Record<string, string> = {
  admin: 'Administrador',
  secretaria: 'Secretaria',
  coordenacao: 'Coordenação',
  professor: 'Professor',
  aluno: 'Estudante',
  financeiro: 'Financeiro',
};


function getDisplayName(email: string | undefined) {
  if (!email) return '';
  const [handle] = email.split('@');
  return handle.charAt(0).toUpperCase() + handle.slice(1);
}

function getPrimaryRoleLabel(perfis: string[] | undefined) {
  const perfil = perfis?.[0];
  return perfil ? (roleLabels[perfil] ?? perfil) : '';
}

export function CoreLayout() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const { logout, user } = useAuth();
  const canManageCurriculum = user?.perfis.some((role) => ['admin', 'secretaria', 'coordenacao'].includes(role));
  const { pathname } = useLocation();
  const canManageUsers = user?.perfis.some(role => role === 'admin' || role === 'secretaria');
  const staffItems = staffNavigation.filter(item =>
    canManageUsers || !['/alunos', '/professores', '/configuracoes'].includes(item.to));
  const principais: NavigationItem[] = canManageCurriculum ? [...staffItems,
    { to: '/ofertas', label: 'Ofertas e Grade', icon: 'chart' as const },
    { to: '/curriculo/organizacao', label: 'Organização acadêmica', icon: 'book' as const },
    { to: '/curriculo/cursos', label: 'Cursos', icon: 'book' as const },
    { to: '/curriculo/disciplinas', label: 'Disciplinas', icon: 'book' as const },
    { to: '/curriculo/matrizes', label: 'Matrizes curriculares', icon: 'book' as const },
  ] : user?.perfis.includes('aluno') ? studentNavigation : user?.perfis.includes('professor') ? [] : staffItems;
  const navigation: NavigationItem[] = [...principais];
  if (user?.perfis.includes('professor')) navigation.push({ to: '/professor/turmas', label: 'Minhas turmas', icon: 'book' });
  navigation.push({ to: '/configuracoes', label: 'Configurações', icon: 'settings' });
  const displayName = getDisplayName(user?.email);

  useEffect(() => {
    document.body.style.overflow = isSidebarOpen ? 'hidden' : '';

    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setIsSidebarOpen(false);
    };

    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.body.style.overflow = '';
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, [isSidebarOpen]);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Pular para o conteúdo principal</a>

      <aside
        className={`sidebar ${isSidebarOpen ? 'sidebar--open' : ''}`}
        id="app-sidebar"
        aria-label="Menu principal"
      >
        <div className="sidebar__top">
          <Link to="/" className="brand" aria-label="Hive64" style={{ display: 'flex', alignItems: 'center' }}>
            <img
              src={`${import.meta.env.BASE_URL}logo-hive64-horizontal.svg`}
              alt="Hive64"
              style={{ height: '36px', width: 'auto', maxWidth: '175px', objectFit: 'contain' }}
            />
          </Link>
          <button
            className="sidebar__close"
            type="button"
            onClick={() => setIsSidebarOpen(false)}
            aria-label="Fechar menu"
          >
            <Icon name="close" />
          </button>
        </div>

        <nav className="sidebar__nav" aria-label="Navegação acadêmica">
          <span className="sidebar__label">Menu acadêmico</span>
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setIsSidebarOpen(false)}
              className={({ isActive }) => `sidebar-link ${isActive ? 'sidebar-link--active active' : ''}`}
            >
              <Icon name={item.icon} />
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__footer">
          <div className="sidebar-profile">
            <span className="sidebar-profile__avatar" aria-hidden="true">{displayName.charAt(0)}</span>
            <div><strong>{displayName}</strong><small>{getPrimaryRoleLabel(user?.perfis)}</small></div>
          </div>
          <button className="logout-button" type="button" onClick={logout}>
            <Icon name="logout" /><span>Sair da conta</span>
          </button>
        </div>
      </aside>

      <button
        className={`sidebar-backdrop ${isSidebarOpen ? 'sidebar-backdrop--visible' : ''}`}
        type="button"
        onClick={() => setIsSidebarOpen(false)}
        tabIndex={isSidebarOpen ? 0 : -1}
        aria-label="Fechar menu"
      />

      <div className="app-shell__body">
        <header className="app-header">
          <div className="app-header__start">
            <button
              className="header-menu-button"
              type="button"
              onClick={() => setIsSidebarOpen(true)}
              aria-controls="app-sidebar"
              aria-expanded={isSidebarOpen}
              aria-label="Abrir menu de navegação"
            >
              <Icon name="menu" />
            </button>
            <div><span className="app-header__eyebrow">Sistema acadêmico</span><strong>{navigation.find(item => pathname === item.to || pathname.startsWith(item.to + '/'))?.label ?? 'Sistema acadêmico'}</strong></div>
          </div>

          <div className="app-header__actions">
            <button className="notification-button" type="button" aria-label="Notificações, uma não lida">
              <Icon name="bell" /><span aria-hidden="true" />
            </button>
            <div className="user-summary">
              <span className="user-summary__avatar" aria-hidden="true">{displayName.charAt(0)}</span>
              <span className="user-summary__text">
                <strong>{displayName}</strong><small>{getPrimaryRoleLabel(user?.perfis)}</small>
              </span>
            </div>
          </div>
        </header>

        <main className="app-content" id="main-content" tabIndex={-1}>
          {isDemoSession() && <div className="form-alert" role="status">Modo de teste — dados fictícios salvos somente nesta aba. Ao sair da conta, os testes serão apagados.</div>}
          <Outlet />
        </main>

        <footer className="app-footer">
          <p>© 2026 UNEB · Campus II — Alagoinhas</p>
          <p>Protótipo acadêmico sem vínculo com o portal oficial.</p>
        </footer>
      </div>
    </div>
  );
}
