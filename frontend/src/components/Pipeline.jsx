import TypeBadge from './TypeBadge'

function Cell({ s }) {
  if (!s.current_version) return <td className="cell empty-cell">-</td>
  return (
    <td className="cell">
      <div className="ver">{s.current_version}</div>
      {s.validated ? <span className="badge ok">Validated</span>
                   : <span className="badge warn">Not validated</span>}
      {s.previous_version && <div className="muted">Rollback: {s.previous_version}</div>}
    </td>
  )
}

export default function Pipeline({ pipeline }) {
  const envs = pipeline[0]?.envs.map((e) => e.env) || []
  return (
    <div className="card">
      <h2>Components by environment</h2>
      <table className="matrix">
        <thead>
          <tr>
            <th>Component</th>
            {envs.map((e) => <th key={e}>{e.toUpperCase()}</th>)}
          </tr>
        </thead>
        <tbody>
          {pipeline.map((row) => (
            <tr key={row.app}>
              <td>
                <strong>{row.app}</strong>
                <div><TypeBadge type={row.component_type} /></div>
                <div className="muted">{row.description}</div>
              </td>
              {row.envs.map((s) => <Cell key={s.env} s={s} />)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted" style={{ marginTop: 14 }}>
        Each component moves DEV &rarr; QA &rarr; UAT &rarr; PROD. Every move needs a human approval.
      </p>
    </div>
  )
}
