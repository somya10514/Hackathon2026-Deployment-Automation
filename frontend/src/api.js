async function call(method, url, body) {
  const res = await fetch('/api' + url, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!res.ok) {
    let msg = res.statusText
    try { msg = (await res.json()).detail || msg } catch { /* ignore */ }
    throw new Error(msg)
  }
  return res.json()
}

export const api = {
  environments: () => call('GET', '/environments'),
  versions: () => call('GET', '/versions'),
  deployments: () => call('GET', '/deployments'),
  deployment: (id) => call('GET', `/deployments/${id}`),
  submit: (body) => call('POST', '/deployments', body),
  approve: (id, approver, comment) => call('POST', `/deployments/${id}/approve`, { approver, comment }),
  reject: (id, approver, comment) => call('POST', `/deployments/${id}/reject`, { approver, comment }),
  run: (id) => call('POST', `/deployments/${id}/run`),
  reviewExceptions: (id, reviewer, decision, reason) =>
    call('POST', `/deployments/${id}/review-exceptions`, { reviewer, decision, reason }),
  approveRollback: (id, approver, comment) =>
    call('POST', `/deployments/${id}/approve-rollback`, { approver, comment }),
  reset: () => call('POST', '/demo/reset'),
}
