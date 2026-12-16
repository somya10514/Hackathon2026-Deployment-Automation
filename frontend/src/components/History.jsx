import Badge from './Badge'

export default function History({ deployments, onOpen }) {
  if (!deployments.length) return <div className="card empty">No deployments yet.</div>
  return (
    <div className="card">
      <h2>Deployment history</h2>
      <table>
        <thead>
          <tr><th>#</th><th>Version</th><th>Route</th><th>Status</th><th>Risk</th><th>Approver</th><th>Updated</th></tr>
        </thead>
        <tbody>
          {deployments.map((d) => (
            <tr key={d.id} className="click" onClick={() => onOpen(d.id)}>
              <td>{d.id}</td>
              <td>{d.app} {d.version}</td>
              <td>{d.from_env} &rarr; {d.to_env}</td>
              <td><Badge value={d.status} /></td>
              <td><Badge value={d.risk_level} /></td>
              <td>{d.approver || '-'}</td>
              <td className="muted">{d.updated_at?.replace('T', ' ')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
