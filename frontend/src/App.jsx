import { useCallback, useEffect, useState } from 'react'
import './App.css'
import { api } from './api'
import Approvals, { needsHuman } from './components/Approvals'
import Detail from './components/Detail'
import History from './components/History'
import NewDeployment from './components/NewDeployment'
import Pipeline from './components/Pipeline'

export default function App() {
  const [tab, setTab] = useState('pipeline')
  const [pipeline, setPipeline] = useState([])
  const [deployments, setDeployments] = useState([])
  const [openId, setOpenId] = useState(null)
  const [approver, setApprover] = useState('boss')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [tick, setTick] = useState(0)

  const refresh = useCallback(async () => {
    try {
      const [p, d] = await Promise.all([api.pipeline(), api.deployments()])
      setPipeline(p); setDeployments(d); setTick((t) => t + 1)
    } catch (err) { setError('Cannot reach the API. Is the backend running? ' + err.message) }
  }, [])

  // Poll faster while something is deploying so the user can monitor execution
  const running = deployments.filter((d) => d.status === 'DEPLOYING' || d.status === 'VALIDATING')

  useEffect(() => {
    refresh()
    const t = setInterval(refresh, running.length ? 1000 : 4000)
    return () => clearInterval(t)
  }, [refresh, running.length])

  async function act(kind, id, comment) {
    setBusy(true); setError('')
    try {
      if (kind === 'approveAndRun') {
        await api.approve(id, approver, comment)
        await api.run(id) // starts the deployment in the background
      } else if (kind === 'reject') await api.reject(id, approver, comment)
      else if (kind === 'approveRollback') await api.approveRollback(id, approver, comment)
      else if (kind === 'override') await api.reviewExceptions(id, approver, 'override', comment)
      else if (kind === 'rejectException') await api.reviewExceptions(id, approver, 'reject', comment)
      await refresh()
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  async function reset() {
    if (!confirm('Reset the demo? This clears all deployments and puts v1.0 in DEV.')) return
    setBusy(true)
    try { await api.reset(); setOpenId(null); await refresh() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  const pending = deployments.filter(needsHuman).length

  const tabs = [
    ['pipeline', 'Pipeline'], ['approvals', 'Approvals'], ['new', 'New deployment'], ['history', 'History'],
  ]

  return (
    <div className="app">
      <div className="topbar">
        <h1>Deployment Control Tower</h1>
        <label>Signed in as
          <input value={approver} onChange={(e) => setApprover(e.target.value)} />
        </label>
        <button className="btn" onClick={reset} disabled={busy}>Reset demo</button>
      </div>

      <div className="tabs">
        {tabs.map(([key, label]) => (
          <button key={key} className={`tab ${tab === key ? 'active' : ''}`}
                  onClick={() => { setTab(key); setOpenId(null) }}>
            {label}{key === 'approvals' && pending > 0 && <span className="count">{pending}</span>}
          </button>
        ))}
      </div>

      {error && <div className="error">{error}</div>}

      {running.map((d) => (
        <div className="progress" key={d.id}>
          <span className="spinner" />
          <span>
            #{d.id} {d.app} {d.version} &rarr; {d.to_env.toUpperCase()}:{' '}
            <strong>{d.status === 'DEPLOYING' ? 'Deployment Agent is deploying...' : 'Validation Agent is running checks...'}</strong>
          </span>
        </div>
      ))}

      {tab === 'pipeline' && <Pipeline pipeline={pipeline} />}
      {tab === 'approvals' && <Approvals deployments={deployments} onAct={act} busy={busy} />}
      {tab === 'new' && (
        <NewDeployment busy={busy} setBusy={setBusy} setError={setError}
          onCreated={async (dep) => {
            await refresh()
            // Blocking problems can't be overridden, so show the reasons; otherwise a human decides
            if (dep.status === 'NOT_READY' && !dep.readiness?.can_override) { setOpenId(dep.id); setTab('history') }
            else setTab('approvals')
          }} />
      )}
      {tab === 'history' && (openId
        ? <Detail id={openId} refreshKey={tick} onBack={() => setOpenId(null)} />
        : <History deployments={deployments} onOpen={setOpenId} />)}
    </div>
  )
}
