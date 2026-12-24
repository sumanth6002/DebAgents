import { lazy, Suspense, useEffect, useRef } from 'react'
import { ChevronRight, History, PanelLeft, RefreshCw, Waypoints } from 'lucide-react'
import { CreatePage } from './components/CreatePage'
import { Sidebar } from './components/Sidebar'
import { Empty, Spinner } from './components/Ui'
import { useWorkspace } from './useWorkspace'

const DebatePage = lazy(() => import('./components/DebatePage'))

function DebateLoading({ error, retry }: { error?: string; retry: () => void }) {
  return <div className="workspace-content">{error
    ? <Empty icon={<History size={22} />} title="Could not open this debate"><p>{error}</p><button type="button" className="button secondary" onClick={retry}><RefreshCw size={15} aria-hidden="true" /> Try again</button></Empty>
    : <div className="panel loading-page" role="status"><Spinner size={23} /><h1>Loading saved debate</h1><p>Retrieving the current checkpoint.</p></div>}</div>
}

export default function App() {
  const workspace = useWorkspace()
  const drawer = useRef<HTMLDialogElement>(null)
  const { id, debate, run } = workspace
  const activeRun = run?.id === id ? run : undefined

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [id])

  const sidebar = {
    sessions: workspace.sessions, selected: id, loading: workspace.historyLoading, error: workspace.historyError,
    refresh: () => void workspace.refreshHistory(),
    open: (thread: string | null) => { workspace.navigate(thread); drawer.current?.close() },
  }
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content" onClick={(event) => {
        event.preventDefault()
        document.getElementById('main-content')?.focus()
      }}>Skip to workspace</a>
      <aside className="desktop-sidebar" aria-label="Workspace navigation"><Sidebar {...sidebar} /></aside>
      <dialog className="mobile-drawer" ref={drawer} aria-label="Workspace navigation" onClick={(event) => { if (event.target === event.currentTarget) drawer.current?.close() }}>
        <Sidebar {...sidebar} close={() => drawer.current?.close()} />
      </dialog>
      <div className="app-main">
        <header className="topbar">
          <div className="breadcrumb"><button className="icon-button mobile-menu" type="button" onClick={() => drawer.current?.showModal()} aria-label="Open session history"><PanelLeft size={19} /></button><Waypoints className="workspace-icon" size={17} aria-hidden="true" /><span>Workspace</span><ChevronRight size={13} aria-hidden="true" /><strong>{id ? 'Inquiry session' : 'New inquiry'}</strong></div>
          <div className="topbar-actions">
            {run?.id && run.id !== id && <button className="button subtle compact active-session-link" type="button" onClick={() => workspace.navigate(run.id)}><Spinner size={14} /> Live debate</button>}
            <span className={`api-status status-${workspace.health}`} role="status"><i aria-hidden="true" />{workspace.health === 'online' ? 'API connected' : workspace.health === 'offline' ? 'API unavailable' : 'Checking API'}</span>
          </div>
        </header>
        <main id="main-content" tabIndex={-1}>
          {!id ? <CreatePage busy={workspace.busy} starting={run?.kind === 'create' && !run.id} error={workspace.runError} submit={(input) => void workspace.execute({ kind: 'create', input })} />
            : debate ? <Suspense fallback={<DebateLoading retry={workspace.refreshDebate} />}><DebatePage key={id} debate={debate} run={activeRun ?? undefined} runError={workspace.runError} detailError={workspace.detailError} syncing={workspace.detailLoading} busy={workspace.busy}
              evaluation={workspace.evaluation} evaluating={workspace.evaluating} evaluationError={workspace.evaluationError}
              refresh={workspace.refreshDebate} resume={(input) => void workspace.execute({ kind: 'resume', debate, input })} recover={() => void workspace.execute({ kind: 'recover', debate })} evaluate={() => void workspace.evaluate(id)} /></Suspense>
            : <DebateLoading error={workspace.detailError} retry={workspace.refreshDebate} />}
        </main>
      </div>
    </div>
  )
}
