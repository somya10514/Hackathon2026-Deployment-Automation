import { useEffect, useState } from 'react'
import { api } from '../api'
import Badge from './Badge'
import Checks from './Checks'
import TypeBadge from './TypeBadge'

function Event({ e }) {
  const isAgent = e.actor.endsWith('Agent')
  const log = e.detail?.log
  return (
    <li>
      <span className="muted">{e.ts.replace('T', ' ')}</span>
      <Badge value={e.status} />
      <span className={isAgent ? 'chip agent' : 'chip human'}>{e.actor}</span>
      <span>
        {e.message}
        {log && <ul className="steps">{log.map((l, i) => <li key={i}>{l}</li>)}</ul>}
      </span>
    </li>
  )
}

export default function Detail({ id, onBack, refreshKey }) {
  const [dep, setDep] = useState(null)

  useEffect(() => { api.deployment(id).then(setDep) }, [id, refreshKey])
  if (!dep) return <div className="card empty">Loading...</div>

  return (
    <div>
      <button className="back" onClick={onBack}>&larr; Back to history</button>
      <div className="card">
        <div className="approval"><div className="head">
          <h2 style={{ margin: 0 }}>
            #{dep.id} {dep.app} {dep.version}: {dep.from_env} &rarr; {dep.to_env}{' '}
            <TypeBadge type={dep.component_type} />
          </h2>
          <div><Badge value={dep.status} /> {dep.risk_level && <Badge value={dep.risk_level} />}</div>
        </div></div>
        {dep.deployment_summary && (
          <div className="ai">
            <div className="label">Approval Agent: deployment summary</div>
            <div style={{ whiteSpace: 'pre-line' }}>{dep.deployment_summary}</div>
          </div>
        )}
        <p className="muted">
          Approver: {dep.approver || 'n/a'}
          {dep.approval_comment ? ` ("${dep.approval_comment}")` : ''}
        </p>
        {dep.report_path && (
          <a className="btn" href={`/api/deployments/${dep.id}/report`}>Download Word report</a>
        )}
      </div>

      <div className="two">
        <div className="card">
          <h2>Readiness checks</h2>
          <Checks checks={dep.readiness?.checks} />
          {!dep.readiness && <p className="muted">Not run.</p>}
        </div>
        <div className="card">
          <h2>Post-deployment checks</h2>
          <Checks checks={dep.validation?.checks} />
          {!dep.validation && <p className="muted">Not run yet.</p>}
        </div>
      </div>

      <div className="card">
        <h2>Audit trail</h2>
        <ul className="timeline">
          {dep.events.map((e) => <Event key={e.id} e={e} />)}
        </ul>
      </div>
    </div>
  )
}
