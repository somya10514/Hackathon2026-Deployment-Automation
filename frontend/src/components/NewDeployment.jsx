import { useEffect, useState } from 'react'
import { api } from '../api'

const ENVS = ['dev', 'qa', 'uat', 'prod']
const csv = (s) => s.split(',').map((x) => x.trim()).filter(Boolean)

export default function NewDeployment({ onCreated, busy, setBusy, setError }) {
  const [versions, setVersions] = useState([])
  const [version, setVersion] = useState('')
  const [toEnv, setToEnv] = useState('dev')
  const [changes, setChanges] = useState('')
  const [deps, setDeps] = useState('flask, requests')
  const [unit, setUnit] = useState('passed')

  useEffect(() => {
    api.versions().then((v) => { setVersions(v); setVersion(v[v.length - 1] || '') })
  }, [])

  // A new build enters at DEV; everything else is promoted from the previous environment
  const fromEnv = toEnv === 'dev' ? 'build' : ENVS[ENVS.indexOf(toEnv) - 1]

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const dep = await api.submit({
        version, from_env: fromEnv, to_env: toEnv,
        config_changes: csv(changes), dependencies: csv(deps),
        test_results: { unit },
      })
      onCreated(dep)
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <div className="card">
      <h2>Request a deployment</h2>
      <form className="new" onSubmit={submit}>
        <label>Version
          <select value={version} onChange={(e) => setVersion(e.target.value)}>
            {versions.map((v) => <option key={v}>{v}</option>)}
          </select>
        </label>
        <label>Target environment
          <select value={toEnv} onChange={(e) => setToEnv(e.target.value)}>
            {ENVS.map((v) => <option key={v} value={v}>{v.toUpperCase()}</option>)}
          </select>
        </label>
        <label>Promoting from
          <input value={fromEnv} disabled />
        </label>
        <label>Upstream unit tests
          <select value={unit} onChange={(e) => setUnit(e.target.value)}>
            <option>passed</option><option>failed</option>
          </select>
        </label>
        <label className="wide">Config changes (comma separated)
          <input value={changes} onChange={(e) => setChanges(e.target.value)}
                 placeholder="e.g. db_pool_size added" />
        </label>
        <label className="wide">Dependencies (comma separated)
          <input value={deps} onChange={(e) => setDeps(e.target.value)} />
        </label>
        <div className="wide actions">
          <button className="btn primary" disabled={busy || !version}>Submit for readiness check</button>
          <span className="muted">The AI writes a risk summary; a human must approve before anything deploys.</span>
        </div>
      </form>
    </div>
  )
}
