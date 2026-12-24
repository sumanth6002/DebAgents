import { useState } from 'react'
import { ChevronDown, History, Plus, RefreshCw, Search, Waypoints, X } from 'lucide-react'
import { statuses } from '../debate'
import type { Session, SessionStatus } from '../types'
import { Spinner } from './Ui'

const dateFormat = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' })

function dateLabel(value: string | null) {
  if (!value) return ''
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '' : dateFormat.format(date)
}

export function Sidebar({ sessions, selected, loading, error, open, refresh, close }: {
  sessions: Session[]; selected: string | null; loading: boolean; error: string;
  open: (id: string | null) => void; refresh: () => void; close?: () => void;
}) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<SessionStatus | 'all'>('all')
  const search = query.trim().toLowerCase()
  const filtered = sessions.filter((session) => (filter === 'all' || session.status === filter) &&
    (session.topic.toLowerCase().includes(search) || session.thread_id.toLowerCase().includes(search)))

  return (
    <div className="sidebar-content">
      <div className="brand">
        <span className="brand-mark"><Waypoints size={22} strokeWidth={1.8} aria-hidden="true" /></span>
        <div><strong>DebAgents</strong><span>REASONING WORKSPACE</span></div>
        {close && <button type="button" className="icon-button close-drawer" aria-label="Close session history" onClick={close}><X size={19} /></button>}
      </div>
      <div className="sidebar-body">
        <button type="button" className={`button new-debate ${selected === null ? 'selected' : ''}`} onClick={() => open(null)}><Plus size={17} aria-hidden="true" /> New inquiry</button>
        <div className="history-heading"><History size={15} aria-hidden="true" /><h2>Session history</h2><button type="button" className="icon-button" aria-label="Refresh session history" title="Refresh history" onClick={refresh} disabled={loading}>{loading ? <Spinner size={14} /> : <RefreshCw size={14} />}</button></div>
        <div className="history-controls">
          <div className="search-wrap"><Search size={15} aria-hidden="true" /><input type="search" aria-label="Search sessions" placeholder="Search sessions…" value={query} onChange={(event) => setQuery(event.target.value)} /></div>
          <div className="select-wrap"><select aria-label="Filter sessions by status" value={filter} onChange={(event) => setFilter(event.target.value as typeof filter)}>
            <option value="all">All statuses</option>
            {Object.entries(statuses).map(([value, status]) => <option key={value} value={value}>{status.label}</option>)}
          </select><ChevronDown size={13} aria-hidden="true" /></div>
        </div>
        <nav className="sessions" aria-label="Saved debates" aria-busy={loading}>
          {error && <p className="history-error" role="alert">Session history is unavailable. Refresh to try again.</p>}
          {!error && !filtered.length && <p className="history-empty">{loading ? 'Loading saved debates…' : sessions.length ? 'No sessions match your filters.' : 'Your saved debates will appear here.'}</p>}
          {filtered.map((session) => {
            const status = statuses[session.status] ?? statuses.unknown
            return (
              <a className="session-link" key={session.thread_id} href={`#/debates/${encodeURIComponent(session.thread_id)}`}
                aria-current={selected === session.thread_id ? 'page' : undefined} title={session.topic}
                onClick={(event) => { if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) { event.preventDefault(); open(session.thread_id) } }}>
                <span className="session-title">{session.topic}</span>
                <span className="session-meta"><i className={`status-dot tone-${status.color}`} aria-hidden="true" />{status.label}<span className="session-date">{dateLabel(session.updated_at)}</span></span>
              </a>
            )
          })}
        </nav>
      </div>
      {sessions.length > 0 && <footer className="sidebar-footer"><span><History size={14} aria-hidden="true" /> {sessions.length} saved {sessions.length === 1 ? 'session' : 'sessions'}</span></footer>}
    </div>
  )
}
