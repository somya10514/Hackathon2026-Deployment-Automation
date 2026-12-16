import { useEffect, useState } from 'react'
import { api } from '../api'
import Badge from './Badge'

function Item({ dep, onAct, busy }) {
  const [comment, setComment] = useState('')
  const rollback = dep.status === 'ROLLBACK_PROPOSED'
  const aiText = rollback
    ? [...dep.events].reverse().find((e) => e.status === 'ROLLBACK_PROPOSED')?.message
    : dep.risk_summary

  return (
    <div className="card approval">
      <div className="head">
        <div>
          <strong>#{dep.id} {dep.app} {dep.version}</strong>{' '}
          <span className="muted">{dep.from_env} &rarr; {dep.to_env}</span>
        </div>
        <div>
          <Badge value={dep.status} /> {!rollback && <Badge value={dep.risk_level} />}
        </div>
      </div>
      <div className="ai">
        <div className="label">{rollback ? 'AI rollback recommendation' : 'AI risk assessment'}</div>
        {aiText}
      </div>
      {dep.config_changes?.length > 0 && (
        <p className="muted">Config changes: {dep.config_changes.join(', ')}</p>
      )}
      <div className="actions">
        <input placeholder="Comment (optional)" value={comment}
               onChange={(e) => setComment(e.target.value)} />
        {rollback ? (
          <button className="btn danger" disabled={busy}
                  onClick={() => onAct('approveRollback', dep.id, comment)}>Approve rollback</button>
        ) : (
          <>
            <button className="btn ok" disabled={busy}
                    onClick={() => onAct('approveAndRun', dep.id, comment)}>Approve &amp; deploy</button>
            <button className="btn" disabled={busy}
                    onClick={() => onAct('reject', dep.id, comment)}>Reject</button>
          </>
        )}
      </div>
    </div>
  )
}

export default function Approvals({ deployments, onAct, busy }) {
  const pending = deployments.filter(
    (d) => d.status === 'AWAITING_APPROVAL' || d.status === 'ROLLBACK_PROPOSED')
  if (!pending.length) return <div className="card empty">Nothing is waiting for approval.</div>

  return pending.map((d) => <ItemWithEvents key={d.id} dep={d} onAct={onAct} busy={busy} />)
}

// The list endpoint has no events, so load them for the rollback text
function ItemWithEvents({ dep, onAct, busy }) {
  const [full, setFull] = useState({ ...dep, events: [] })
  useEffect(() => { api.deployment(dep.id).then(setFull) }, [dep.id, dep.status])
  return <Item dep={full} onAct={onAct} busy={busy} />
}
