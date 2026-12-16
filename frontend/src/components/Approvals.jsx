import { useEffect, useState } from 'react'
import { api } from '../api'
import Badge from './Badge'
import Checks from './Checks'
import TypeBadge from './TypeBadge'

export const needsHuman = (d) =>
  d.status === 'AWAITING_APPROVAL' || d.status === 'ROLLBACK_PROPOSED' ||
  (d.status === 'NOT_READY' && d.readiness?.can_override)

function Item({ dep, onAct, busy }) {
  const [comment, setComment] = useState('')
  const rollback = dep.status === 'ROLLBACK_PROPOSED'
  const exception = dep.status === 'NOT_READY'
  const rollbackText = [...dep.events].reverse().find((e) => e.status === 'ROLLBACK_PROPOSED')?.message
  const failedChecks = dep.readiness?.checks?.filter((c) => !c.passed) || []

  return (
    <div className="card approval">
      <div className="head">
        <div>
          <strong>#{dep.id} {dep.app} {dep.version}</strong>{' '}
          <span className="muted">{dep.from_env} &rarr; {dep.to_env}</span>{' '}
          <TypeBadge type={dep.component_type} />
        </div>
        <div>
          <Badge value={dep.status} /> {dep.risk_level && !rollback && <Badge value={dep.risk_level} />}
        </div>
      </div>

      {exception && (
        <div className="ai warn">
          <div className="label">Readiness Agent: exceptions need human review</div>
          <Checks checks={failedChecks} />
          <p className="muted">Override only if you know why. A reason is required and is saved in the audit trail.</p>
        </div>
      )}

      {rollback && (
        <>
          <div className="ai">
            <div className="label">Closure Agent: rollback recommendation</div>
            {rollbackText}
          </div>
          <Checks title="Post-deployment checks" checks={dep.validation?.checks} />
        </>
      )}

      {!rollback && !exception && (
        <div className="ai">
          <div className="label">Approval Agent: deployment summary</div>
          <div style={{ whiteSpace: 'pre-line' }}>{dep.deployment_summary || dep.risk_summary}</div>
        </div>
      )}

      <div className="actions">
        <input placeholder={exception ? 'Reason (required)' : 'Comment (optional)'} value={comment}
               onChange={(e) => setComment(e.target.value)} />
        {rollback && (
          <button className="btn danger" disabled={busy}
                  onClick={() => onAct('approveRollback', dep.id, comment)}>Approve rollback</button>
        )}
        {exception && (
          <>
            <button className="btn primary" disabled={busy || !comment.trim()}
                    onClick={() => onAct('override', dep.id, comment)}>Override &amp; continue</button>
            <button className="btn" disabled={busy || !comment.trim()}
                    onClick={() => onAct('rejectException', dep.id, comment)}>Reject</button>
          </>
        )}
        {!rollback && !exception && (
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

// The list endpoint has no events, so load the full record for each card
function ItemWithEvents({ dep, onAct, busy }) {
  const [full, setFull] = useState({ ...dep, events: [] })
  useEffect(() => { api.deployment(dep.id).then(setFull) }, [dep.id, dep.status])
  return <Item dep={full} onAct={onAct} busy={busy} />
}

export default function Approvals({ deployments, onAct, busy }) {
  const pending = deployments.filter(needsHuman)
  if (!pending.length) return <div className="card empty">Nothing is waiting for a human decision.</div>
  return pending.map((d) => <ItemWithEvents key={d.id} dep={d} onAct={onAct} busy={busy} />)
}
