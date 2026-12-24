import type { ReactNode } from 'react'
import { AlertCircle, LoaderCircle } from 'lucide-react'

export function Notice({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return <div className="notice" role="alert"><AlertCircle size={17} aria-hidden="true" /><div>{children}</div>{action}</div>
}

export function Spinner({ size = 16 }: { size?: number }) {
  return <LoaderCircle className="spinner" size={size} aria-hidden="true" />
}

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return <div className="empty panel"><span className="empty-icon" aria-hidden="true">{icon}</span><h3>{title}</h3><div>{children}</div></div>
}
