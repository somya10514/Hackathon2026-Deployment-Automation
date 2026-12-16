const TONE = {
  SUCCESS: 'ok', CLOSED: 'ok', ROLLED_BACK: 'warn', APPROVED: 'info',
  AWAITING_APPROVAL: 'warn', ROLLBACK_PROPOSED: 'bad', FAILED: 'bad',
  NOT_READY: 'bad', REJECTED: 'bad', DEPLOYING: 'info', VALIDATING: 'info',
  LOW: 'ok', MEDIUM: 'warn', HIGH: 'bad',
}

export default function Badge({ value }) {
  if (!value) return <span className="muted">-</span>
  return <span className={`badge ${TONE[value] || ''}`}>{value.replaceAll('_', ' ')}</span>
}
