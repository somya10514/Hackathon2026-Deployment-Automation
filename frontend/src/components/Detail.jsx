import { useEffect, useState } from 'react'
import { api } from '../api'
import Badge from './Badge'

export default function Detail({ id, onBack, refreshKey }) {
  const [dep, setDep] = useState(null)

  useEffect(() => { api.deployment(id).then(setDep) }, [id, refreshKey])
  if (!dep) return <div className="card empty">Loading...</div>

  return (
    <div>
      <button className="back" onClick={onBack}>&larr; Back to history</button>
      <div className="card">
        <div className="approval"><div className="head">
          <h2 style={{ margin: 0 }}>#{dep.id} {dep.app} {dep.version}: {dep.from_env} &rarr; {dep.to_env}</h2>
          <div><Badge value={dep.status} /> <Badge value={dep.risk_level} /></div>
        </div></div>
        {dep.risk_summary && (
          <div className="ai"><div className="label">AI risk assessment</div>{dep.risk_summary}</div>
        )}
        <p className="muted">
          Approver: {dep.approver || 'n/a'}
          {dep.approval_comment ? ` ("${dep.approval_comment}")` : ''}
        </p>
        {dep.report_path && (
          <a className="btn" href={`/api/deployments/${dep.id}/report`}>Download Word report</a>
        )}
      </div>

      <div className="card">
        <h2>Audit trail</h2>
        <ul className="timeline">
          {dep.events.map((e) => (
            <li key={e.id}>
              <span className="muted">{e.ts.replace('T', ' ')}</span>
              <Badge value={e.status} />
              <span className="muted">{e.actor}</span>
              <span>{e.message}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}
