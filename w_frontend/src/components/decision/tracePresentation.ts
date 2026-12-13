import type {
  DecisionTraceFinding,
  DecisionTracePresentation,
  DecisionTraceStep,
} from '../../types'

function finding(
  label: string,
  value: unknown,
  opts?: { verified?: boolean; note?: string | null },
): DecisionTraceFinding {
  const verified =
    opts?.verified ??
    !(value === null || value === undefined || value === '' || value === 'not verified')
  let display: string
  if (value === null || value === undefined || value === '') {
    display = 'not verified'
  } else if (typeof value === 'boolean') {
    display = value ? 'yes' : 'no'
  } else if (Array.isArray(value)) {
    display = value.length ? value.map(String).join(', ') : 'not verified'
  } else {
    display = String(value)
  }
  return {
    label,
    value: display,
    verified: verified && display !== 'not verified',
    note: opts?.note ?? null,
  }
}

function inr(value: unknown): string | null {
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return `INR ${new Intl.NumberFormat('en-IN').format(Math.trunc(value))}`
}

const ACTION_LABELS: Record<string, string> = {
  closed: 'Reservation closed — review price separately',
  escalate: 'Escalate missed supplier window',
  pause_contact: 'Resolve VP pause internally',
  review_price: 'Review approved price figures',
  request_hold: 'Request capacity hold with supplier desk',
}

const FOLLOWUP_LABELS: Record<string, string> = {
  kept: 'Kept (HOLD receipt verified by promised due time)',
  late: 'Late (HOLD receipt verified after promised due time)',
  open: 'Open (no qualifying HOLD receipt yet; still within due time)',
  overdue: 'Overdue (no qualifying HOLD receipt; past due, before cut-off)',
  expired: 'Expired (no qualifying HOLD receipt by agreement cut-off)',
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function hasPresentation(
  presentation: DecisionTracePresentation | undefined,
): presentation is DecisionTracePresentation {
  return Boolean(
    presentation &&
      typeof presentation.checked === 'string' &&
      presentation.checked.length > 0 &&
      Array.isArray(presentation.findings),
  )
}

/** Step 1 — Identity resolution */
export function renderIdentityPresentation(
  step: DecisionTraceStep,
): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : {}
  const accessGranted = r.accessGranted === true
  const accessState =
    typeof r.accessState === 'string' ? r.accessState : 'unavailable'
  const org = r.org
  const viewerName = r.viewerName
  const viewer = r.viewer
  const task = r.task
  const room = r.room

  let accessLabel: string
  let accessNote: string
  if (accessGranted) {
    accessLabel = 'Grant verified'
    accessNote = r.accessId
      ? `Latest access row state is 'grant' (ID ${String(r.accessId)}).`
      : "Latest access row state is 'grant'."
  } else if (accessState === 'unavailable') {
    accessLabel = 'Access record unavailable'
    accessNote =
      'No access row for this org/room/viewer at this checkpoint. Room ID alone does not imply a grant.'
  } else {
    accessLabel = `Access not granted (state: ${accessState})`
    accessNote =
      "Latest access row is present but state is not 'grant'. Protected groups remain hidden."
  }

  const identityComplete = Boolean(org && viewer && task && room)
  const warnings: string[] = []
  let outcome: string
  if (identityComplete && accessGranted) {
    outcome = 'Identity resolved · room access granted'
  } else if (identityComplete) {
    outcome = 'Identity resolved · room access not granted'
    warnings.push(
      'Identity context is available, but protected information stays hidden until a current grant is verified.',
    )
    warnings.push(
      'Without a current room grant the engine returns null for all five protected groups.',
    )
  } else {
    outcome = 'Identity incomplete'
    warnings.push('One or more identity fields are not verified.')
  }

  const findings: DecisionTraceFinding[] = [
    finding('Organisation', org),
    finding('Viewer', viewerName || viewer),
    finding('Viewer staff ID', viewer),
    finding('Task reference', task),
    finding('Workspace / room reference', room, {
      note: 'Room identifier only — not an access grant.',
    }),
    finding('Room access grant', accessLabel, {
      verified: accessGranted,
      note: accessNote,
    }),
  ]
  if (r.accessId) {
    findings.push(
      finding('Access record ID', r.accessId, {
        verified: true,
        note: r.accessAt ? `Recorded at ${String(r.accessAt)}` : null,
      }),
    )
  }

  return {
    checked:
      'Resolve trusted question identity and task context, then check the latest room access grant before protected engine groups are revealed.',
    outcome,
    findings,
    whyItMatters:
      'Identity and context resolution happens before protected information is revealed. Organisation, viewer, task and room identify the case; a separate access-grant check authorises reading agreement, price, approval, follow-up and next-action groups.',
    evidence: r.accessId
      ? [
          {
            id: String(r.accessId),
            title: 'Room access grant',
            category: null,
            inEvidenceExplorer: false,
          },
        ]
      : [],
    warnings,
  }
}

function renderAgreement(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : null
  if (!r) {
    return {
      checked:
        'Verify the signed task source agreement and in-effect signed amendments.',
      outcome: 'Blocked — agreement not established',
      findings: [finding('Agreement', null)],
      whyItMatters:
        'Agreement terms define lot, desk, cut-off and baseline annual charges for later steps.',
      evidence: [],
      warnings: ['Agreement group is null at this checkpoint.'],
    }
  }
  const riders = Array.isArray(r.riders) ? r.riders.map(String) : []
  return {
    checked:
      'Verify the signed task source agreement and in-effect signed amendments; extract lot, booking desk, cut-off; compute original (Fleet) and current annual charges.',
    outcome: 'Agreement verified',
    findings: [
      finding('Selected signed agreement', r.source),
      finding('Applicable signed amendments (riders)', riders.length ? riders : null, {
        verified: riders.length > 0,
      }),
      finding('Lot / schedule code', r.lot),
      finding('Booking desk', r.desk),
      finding('Agreement cut-off', r.cutoff),
      finding('Original annual charge', inr(r.original), {
        note: 'GUIDE: Fleet line only, annualised; whole INR.',
        verified: typeof r.original === 'number',
      }),
      finding('Current annual charge', inr(r.current), {
        note: 'GUIDE: original + Standby vehicles − Service credit.',
        verified: typeof r.current === 'number',
      }),
    ],
    whyItMatters:
      'These terms define the lot, supplier desk, cut-off and baseline annual charges used by price, receipt and next-action steps.',
    evidence: [
      ...(typeof r.source === 'string'
        ? [{ id: r.source, title: 'Signed agreement', inEvidenceExplorer: false }]
        : []),
      ...riders.map((id) => ({
        id,
        title: 'Signed amendment',
        inEvidenceExplorer: false,
      })),
    ],
    warnings: riders.length ? [] : ['No signed in-effect amendments were selected.'],
  }
}

function renderFinancial(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : null
  if (!r) {
    return {
      checked: 'Select the highest eligible supplier quotation and compare totals.',
      outcome: 'Blocked — price not established',
      findings: [finding('Price group', null)],
      whyItMatters: 'Financial figures come only from the eligible quotation.',
      evidence: [],
      warnings: ['Price group is null at this checkpoint.'],
    }
  }
  return {
    checked:
      'Select the highest eligible supplier quotation on this parent/lot and compare annual and year-one totals to the current agreement charge.',
    outcome: 'Price comparison available',
    findings: [
      finding('Quotation document', r.quote),
      finding('Qualifying supplier letter (mail)', r.letter),
      finding('Proposed annual', inr(r.annual), {
        verified: typeof r.annual === 'number',
        note: 'GUIDE: Fleet + mandatory Dispatch; whole INR.',
      }),
      finding('Increase vs current', inr(r.increase), {
        verified: typeof r.increase === 'number',
      }),
      finding(
        'Increase (basis points)',
        typeof r.bps === 'number' ? `${r.bps} bps` : null,
        { verified: typeof r.bps === 'number' },
      ),
      finding('Year-one total', inr(r.year_one), {
        verified: typeof r.year_one === 'number',
        note: 'GUIDE: annual plus mobilisation once.',
      }),
    ],
    whyItMatters:
      'Financial figures come only from the eligible quotation and agreement current charge. They do not confirm reservation security.',
    evidence: [
      ...(typeof r.quote === 'string'
        ? [{ id: r.quote, title: 'Quotation', inEvidenceExplorer: false }]
        : []),
      ...(typeof r.letter === 'string'
        ? [{ id: r.letter, title: 'Supplier letter', inEvidenceExplorer: false }]
        : []),
    ],
    warnings: [],
  }
}

function renderApprovals(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : {}
  const warnings: string[] = []
  if (r.cleared === false) {
    warnings.push('Approvals are not cleared — price is not fully authorised at this checkpoint.')
  }
  if (r.finance == null) warnings.push('Finance sign-off on the exact quote is not verified.')
  if (r.vp == null) warnings.push('VP sign-off on the exact quote is not verified.')
  if (r.paused === true) warnings.push('VP pause is active — supplier contact should wait.')

  return {
    checked:
      'Apply the latest policy limit to the exact quote; verify Finance and VP sign-offs; detect pause instructions. Chat cannot approve price.',
    outcome:
      r.cleared === true
        ? 'Completed — approvals cleared'
        : r.paused === true
          ? 'Open — supplier contact paused'
          : 'Open — approvals not cleared',
    findings: [
      finding('Policy record', r.policy),
      finding('Finance sign-off', r.finance),
      finding('VP sign-off', r.vp),
      finding('Over policy limit', r.over_limit),
      finding('Overall cleared', r.cleared),
      finding('Supplier contact paused', r.paused),
      finding('Pause / instruction record', r.instruction),
    ],
    whyItMatters:
      'Price approval is separate from HOLD receipt verification. cleared is true only when required votes satisfy policy for the exact quote.',
    evidence: [r.policy, r.finance, r.vp, r.instruction]
      .filter((id): id is string => typeof id === 'string')
      .map((id) => ({ id, title: 'Approval evidence', inEvidenceExplorer: false })),
    warnings,
  }
}

function renderReceipt(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : {}
  const state = typeof r.state === 'string' ? r.state : null
  const receipt = r.receipt
  const warnings: string[] = []
  if (!receipt) {
    warnings.push('Qualifying HOLD receipt is not verified at this checkpoint.')
    if (state === 'overdue' || state === 'expired' || state === 'open') {
      warnings.push('Do not treat buses as secured until a qualifying receipt is verified.')
    }
  }
  return {
    checked:
      'Verify a delivered booking-desk HOLD receipt for the exact lot, sent by then-owner or lead, strictly before agreement cut-off.',
    outcome: receipt ? 'Verified' : 'Unresolved — receipt not verified',
    findings: [
      finding('Reservation state', state ? FOLLOWUP_LABELS[state] || state : null, {
        verified: Boolean(state),
      }),
      finding('Qualifying HOLD receipt', receipt),
      finding('Task due time', r.due),
    ],
    whyItMatters:
      'Only a delivered mail starting with HOLD <exact lot> / to the agreement desk from the then-owner or lead counts. Ordinary supplier mail does not close reservation security.',
    evidence:
      typeof receipt === 'string'
        ? [{ id: receipt, title: 'HOLD receipt', inEvidenceExplorer: false }]
        : [],
    warnings,
  }
}

function renderOwnership(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : {}
  return {
    checked:
      'Resolve the responsible owner at this checkpoint (task owner or latest accepted handoff).',
    outcome: r.owner ? 'Owner resolved' : 'Owner not verified',
    findings: [
      finding('Responsible owner', r.owner),
      finding('Accepted handoff', r.handoff ?? 'None — task owner retained', {
        verified: true,
      }),
    ],
    whyItMatters:
      'Ownership drives reminder targeting and who may send a qualifying HOLD receipt.',
    evidence:
      typeof r.handoff === 'string'
        ? [{ id: r.handoff, title: 'Handoff', inEvidenceExplorer: false }]
        : [],
    warnings: r.owner ? [] : ['Owner is not verified in engine follow-up output.'],
  }
}

function renderNextAction(step: DecisionTraceStep): DecisionTracePresentation {
  const r = isRecord(step.result) ? step.result : {}
  const action = typeof r.action === 'string' ? r.action : null
  return {
    checked:
      'Apply the ordered GUIDE decision table using receipt, cut-off expiry, pause and clearance.',
    outcome: action ? ACTION_LABELS[action] || action : 'not verified',
    findings: [
      finding('Recommended action', action ? ACTION_LABELS[action] || action : null, {
        verified: Boolean(action),
        note: action ? `Engine verb: ${action}` : null,
      }),
      finding('Reminder proposal', r.reminder),
      finding('Reminder ring time', r.ring),
      finding('Reminder ledger ID', r.ledger),
    ],
    whyItMatters:
      'Order: closed (receipt) → escalate (past cut-off) → pause_contact → review_price (cleared) → request_hold.',
    evidence:
      typeof r.ledger === 'string'
        ? [{ id: r.ledger, title: 'Reminder ledger', inEvidenceExplorer: false }]
        : [],
    warnings: action ? [] : ['Next-action group did not return an action for this checkpoint.'],
  }
}

/**
 * Resolve a structured presentation for a Decision Trace step.
 * Prefers backend `presentation` when present; otherwise maps known `result` schemas.
 */
export function resolveStepPresentation(
  step: DecisionTraceStep,
): DecisionTracePresentation | null {
  if (hasPresentation(step.presentation)) {
    // For identity, always ensure access is not implied from room alone if
    // backend presentation predates access fields — merge client identity renderer
    // when access fields exist on result but presentation still uses old copy.
    if (step.step === 1 && isRecord(step.result) && 'accessGranted' in step.result) {
      const fromBackend = step.presentation
      const hasAccessFinding = fromBackend.findings.some((f) =>
        f.label.toLowerCase().includes('room access'),
      )
      if (hasAccessFinding) return fromBackend
      return renderIdentityPresentation(step)
    }
    return step.presentation
  }

  switch (step.step) {
    case 1:
      return renderIdentityPresentation(step)
    case 2:
      return renderAgreement(step)
    case 3:
      return renderFinancial(step)
    case 4:
      return renderApprovals(step)
    case 5:
      return renderReceipt(step)
    case 6:
      return renderOwnership(step)
    case 7:
      return renderNextAction(step)
    default:
      return null
  }
}

export function isIdentityResult(result: unknown): boolean {
  return (
    isRecord(result) &&
    'org' in result &&
    'viewer' in result &&
    'task' in result &&
    'room' in result
  )
}
