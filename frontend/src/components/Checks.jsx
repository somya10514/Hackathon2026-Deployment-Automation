// A list of pass/fail checks (readiness or post-deployment)
export default function Checks({ title, checks }) {
  if (!checks?.length) return null
  return (
    <div style={{ marginTop: 12 }}>
      {title && <div className="label-sm">{title}</div>}
      <ul className="checklist">
        {checks.map((c, i) => (
          <li key={i} className={c.passed ? 'pass' : 'fail'}>
            <span className="mark">{c.passed ? '✓' : '✗'}</span>
            <span className="cname">{c.name}</span>
            <span className="cdetail muted">{c.detail}{!c.passed && c.blocking ? ' (blocking)' : ''}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
