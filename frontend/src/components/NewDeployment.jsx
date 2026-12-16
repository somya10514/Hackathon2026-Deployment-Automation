import { useEffect, useState } from 'react'
import { api } from '../api'
import TypeBadge from './TypeBadge'

const ENVS = ['dev', 'qa', 'uat', 'prod']
const csv = (s) => s.split(',').map((x) => x.trim()).filter(Boolean)

export default function NewDeployment({ onCreated, busy, setBusy, setError }) {
  const [apps, setApps] = useState([])
  const [appName, setAppName] = useState('')
  const [version, setVersion] = useState('')
  const [toEnv, setToEnv] = useState('dev')
  const [changes, setChanges] = useState('')
  const [deps, setDeps] = useState('')
  const [unit, setUnit] = useState('passed')

  const app = apps.find((a) => a.name === appName)

  useEffect(() => {
    api.apps().then((list) => {
      setApps(list)
      if (list[0]) pickApp(list[0], list[0].name)
    })
  }, [])

  function pickVersion(a, v) {
    setVersion(v)
    setDeps((a.versions.find((x) => x.version === v)?.dependencies || []).join(', '))
  }
  function pickApp(a, name) {
    setAppName(name)
    pickVersion(a, a.versions[a.versions.length - 1]?.version || '')
  }

  // A new build enters at DEV; everything else is promoted from the previous environment
  const fromEnv = toEnv === 'dev' ? 'build' : ENVS[ENVS.indexOf(toEnv) - 1]

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const dep = await api.submit({
        app: appName, version, from_env: fromEnv, to_env: toEnv,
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
        <label>Component
          <select value={appName} onChange={(e) => pickApp(apps.find((a) => a.name === e.target.value), e.target.value)}>
            {apps.map((a) => <option key={a.name}>{a.name}</option>)}
          </select>
        </label>
        <label>Version
          <select value={version} onChange={(e) => pickVersion(app, e.target.value)}>
            {app?.versions.map((v) => <option key={v.version}>{v.version}</option>)}
          </select>
        </label>
        {app && (
          <div className="wide muted">
            <TypeBadge type={app.component_type} /> {app.description}. Deploy method: {app.adapter}
            {app.workflow ? ` (${app.workflow})` : ''}.
          </div>
        )}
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
        <label>Dependencies (comma separated)
          <input value={deps} onChange={(e) => setDeps(e.target.value)} />
        </label>
        <label className="wide">Config changes (comma separated)
          <input value={changes} onChange={(e) => setChanges(e.target.value)}
                 placeholder="e.g. retries 2 -> 3" />
        </label>
        <div className="wide actions">
          <button className="btn primary" disabled={busy || !version}>Submit for readiness check</button>
          <span className="muted">The AI writes a risk summary; a human must approve before anything deploys.</span>
        </div>
      </form>
    </div>
  )
}
