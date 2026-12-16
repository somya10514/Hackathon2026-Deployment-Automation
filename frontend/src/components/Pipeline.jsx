import Badge from './Badge'

export default function Pipeline({ envs }) {
  return (
    <div className="card">
      <h2>Environments</h2>
      <div className="pipeline">
        {envs.map((e) => (
          <div key={e.env} className="card env">
            <div className="name">{e.env.toUpperCase()}</div>
            <div className="ver">{e.current_version || '-'}</div>
            {e.current_version ? (
              e.validated ? <span className="badge ok">Validated</span>
                          : <span className="badge warn">Not validated</span>
            ) : <span className="badge">Empty</span>}
            {e.previous_version && (
              <div className="muted" style={{ marginTop: 8 }}>
                Rollback target: {e.previous_version}
              </div>
            )}
          </div>
        ))}
      </div>
      <p className="muted" style={{ marginTop: 14 }}>
        A version moves DEV &rarr; QA &rarr; UAT &rarr; PROD. Every move needs a human approval.
      </p>
    </div>
  )
}

export { Badge }
