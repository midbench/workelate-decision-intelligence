/**
 * Typed mock presentation data for initial visual development only.
 * Components must not read this module directly — use the API service layer.
 * Replace USE_MOCK_API=false and point VITE_API_BASE_URL at FastAPI when ready.
 */
import type {
  DashboardPayload,
  DashboardQuery,
  DraftsSnapshot,
  EvidenceRecord,
  ReminderSnapshot,
  SimulatedTime,
} from '../types'

const DEADLINE = '2026-12-14T17:00:00+05:30'

const TIME_LABELS: Record<SimulatedTime, string> = {
  '16:12': '4:12 PM',
  '16:24': '4:24 PM',
  '16:36': '4:36 PM',
  '16:43': '4:43 PM',
  '16:48': '4:48 PM',
  '17:01': '5:01 PM',
}

function countdownFor(timestamp: SimulatedTime): { label: string; minutes: number } {
  const map: Record<SimulatedTime, { label: string; minutes: number }> = {
    '16:12': { label: '48 min remaining', minutes: 48 },
    '16:24': { label: '36 min remaining', minutes: 36 },
    '16:36': { label: '24 min remaining', minutes: 24 },
    '16:43': { label: '17 min remaining', minutes: 17 },
    '16:48': { label: '12 min remaining', minutes: 12 },
    '17:01': { label: '1 min past deadline', minutes: -1 },
  }
  return map[timestamp]
}

function evidenceFor(timestamp: SimulatedTime, dataset: number): EvidenceRecord[] {
  const scale = dataset === 10000 ? ' (10k corpus)' : ''
  const base: EvidenceRecord[] = [
    {
      id: 'ev-c1',
      sourceId: 'CTR-TW-2025-0841',
      category: 'contracts',
      title: 'Annual night-shift transport MSA',
      timestamp: '2025-04-02T11:20:00+05:30',
      sender: 'Legal / Procurement',
      status: 'active',
      summary: `Master service agreement covering Pune night-shift buses${scale}.`,
    },
    {
      id: 'ev-c2',
      sourceId: 'CTR-AMD-2026-0112',
      category: 'contracts',
      title: 'Rate amendment — Q4 2026',
      timestamp: '2026-11-18T16:05:00+05:30',
      sender: 'VendorOps Desk',
      status: timestamp >= '16:24' ? 'flagged' : 'pending',
      summary: 'Proposed rate uplift for 12 reserved coaches; approval threshold unclear.',
    },
    {
      id: 'ev-e1',
      sourceId: 'EML-88421',
      category: 'emails',
      title: 'Supplier hold request — 5 PM cutoff',
      timestamp: '2026-12-14T09:14:00+05:30',
      sender: 'ops@puneexpress.co.in',
      status: 'verified',
      summary: 'Supplier requires confirmation by 17:00 IST or inventory is released.',
    },
    {
      id: 'ev-e2',
      sourceId: 'EML-88455',
      category: 'emails',
      title: 'Finance query on year-one impact',
      timestamp: '2026-12-14T13:42:00+05:30',
      sender: 'finance-ops@tamarind.works',
      status: timestamp >= '16:36' ? 'verified' : 'pending',
      summary: 'Request for annualised cost delta before price approval.',
    },
    {
      id: 'ev-ch1',
      sourceId: 'CHAT-OPS-4412',
      category: 'chats',
      title: 'Fleet desk — reservation check',
      timestamp: '2026-12-14T15:58:00+05:30',
      sender: 'Ravi Mehta',
      status: timestamp >= '16:12' ? 'verified' : 'pending',
      summary: 'Internal thread confirming whether 12 coaches are soft-held.',
    },
    {
      id: 'ev-ch2',
      sourceId: 'CHAT-VP-902',
      category: 'chats',
      title: 'VP escalation ping',
      timestamp: '2026-12-14T16:18:00+05:30',
      sender: 'Leena Das',
      status: timestamp >= '16:24' ? 'active' : 'pending',
      summary: 'Short escalation asking for expedited VP sign-off.',
    },
    {
      id: 'ev-s1',
      sourceId: 'SIG-VP-7781',
      category: 'sign_offs',
      title: 'VP commercial exception',
      timestamp: '2026-12-14T16:40:00+05:30',
      sender: 'Ananya Krishnan (VP Ops)',
      status: timestamp >= '16:43' ? 'verified' : 'pending',
      summary: 'Conditional approval subject to Finance concurrence.',
    },
    {
      id: 'ev-s2',
      sourceId: 'SIG-FIN-3310',
      category: 'sign_offs',
      title: 'Finance price gate',
      timestamp: '2026-12-14T16:46:00+05:30',
      sender: 'Suresh Iyer (Finance)',
      status: timestamp >= '16:48' ? 'verified' : 'pending',
      summary: 'Year-one spend acknowledged within revised envelope.',
    },
    {
      id: 'ev-d1',
      sourceId: 'DLV-PUN-1206',
      category: 'delivery_logs',
      title: 'Roster confirmation — night shift',
      timestamp: '2026-12-13T22:10:00+05:30',
      sender: 'Workforce Systems',
      status: 'verified',
      summary: 'Headcount confirming need for 12 buses on Monday night shift.',
    },
    {
      id: 'ev-d2',
      sourceId: 'DLV-PUN-1214',
      category: 'delivery_logs',
      title: 'Depot availability snapshot',
      timestamp: '2026-12-14T14:05:00+05:30',
      sender: 'Pune Express Control',
      status: timestamp >= '16:36' ? 'flagged' : 'active',
      summary: 'Soft hold expires at 17:00 unless PO / confirmation is issued.',
    },
  ]

  if (timestamp < '16:24') {
    return base.filter((r) => !['ev-ch2', 'ev-s1', 'ev-s2'].includes(r.id))
  }
  if (timestamp < '16:43') {
    return base.filter((r) => !['ev-s1', 'ev-s2'].includes(r.id))
  }
  if (timestamp < '16:48') {
    return base.filter((r) => r.id !== 'ev-s2')
  }
  return base
}

function decisionFor(timestamp: SimulatedTime) {
  const countdown = countdownFor(timestamp)

  if (timestamp === '17:01') {
    return {
      bookingStatus: 'missed' as const,
      currentOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      deadlineAt: DEADLINE,
      countdownLabel: countdown.label,
      countdownMinutes: countdown.minutes,
      recommendedAction: 'Escalate post-deadline recovery',
      recommendedActionDetail:
        'Supplier cutoff has passed. Confirm whether soft hold can be reinstated and document the miss.',
      urgency: 'critical' as const,
      busesRequired: 12,
      location: 'Pune',
      shift: 'Night Shift',
    }
  }

  if (timestamp >= '16:48') {
    return {
      bookingStatus: 'at_risk' as const,
      currentOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      deadlineAt: DEADLINE,
      countdownLabel: countdown.label,
      countdownMinutes: countdown.minutes,
      recommendedAction: 'Issue supplier confirmation now',
      recommendedActionDetail:
        'Approvals are in place. Send the supplier confirmation draft before the 5 PM release.',
      urgency: 'critical' as const,
      busesRequired: 12,
      location: 'Pune',
      shift: 'Night Shift',
    }
  }

  if (timestamp >= '16:43') {
    return {
      bookingStatus: 'partially_confirmed' as const,
      currentOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      deadlineAt: DEADLINE,
      countdownLabel: countdown.label,
      countdownMinutes: countdown.minutes,
      recommendedAction: 'Secure Finance concurrence',
      recommendedActionDetail:
        'VP exception is recorded. Finance price gate is the remaining blocker before confirmation.',
      urgency: 'high' as const,
      busesRequired: 12,
      location: 'Pune',
      shift: 'Night Shift',
    }
  }

  if (timestamp >= '16:36') {
    return {
      bookingStatus: 'unconfirmed' as const,
      currentOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      deadlineAt: DEADLINE,
      countdownLabel: countdown.label,
      countdownMinutes: countdown.minutes,
      recommendedAction: 'Chase pending approvals',
      recommendedActionDetail:
        'Evidence package is assembled. Push VP and Finance for sign-off before drafting confirmation.',
      urgency: 'high' as const,
      busesRequired: 12,
      location: 'Pune',
      shift: 'Night Shift',
    }
  }

  if (timestamp >= '16:24') {
    return {
      bookingStatus: 'unconfirmed' as const,
      currentOwner: 'VendorOps Desk',
      ownerRole: 'Shared ownership',
      deadlineAt: DEADLINE,
      countdownLabel: countdown.label,
      countdownMinutes: countdown.minutes,
      recommendedAction: 'Validate rate amendment',
      recommendedActionDetail:
        'Rate uplift flagged in amendment CTR-AMD-2026-0112. Confirm policy threshold before escalation.',
      urgency: 'medium' as const,
      busesRequired: 12,
      location: 'Pune',
      shift: 'Night Shift',
    }
  }

  return {
    bookingStatus: 'unknown' as const,
    currentOwner: 'Leena Das',
    ownerRole: 'Procurement Lead',
    deadlineAt: DEADLINE,
    countdownLabel: countdown.label,
    countdownMinutes: countdown.minutes,
    recommendedAction: 'Verify bus reservation status',
    recommendedActionDetail:
      'Confirm whether the 12 Pune night-shift coaches are soft-held, then assemble pricing evidence.',
    urgency: 'medium' as const,
    busesRequired: 12,
    location: 'Pune',
    shift: 'Night Shift',
  }
}

function financialsFor(timestamp: SimulatedTime, dataset: number) {
  // Presentation scaffolding only — values arrive via API in production.
  const original = dataset === 10000 ? 48_600_000 : 18_400_000
  const current = dataset === 10000 ? 51_200_000 : 19_150_000
  const proposed =
    timestamp >= '16:24'
      ? dataset === 10000
        ? 56_840_000
        : 21_450_000
      : current
  const percentageIncrease = Number((((proposed - original) / original) * 100).toFixed(1))
  const yearOneTotal = proposed

  return {
    originalAnnualCost: original,
    currentAnnualCost: current,
    proposedAnnualCost: proposed,
    percentageIncrease,
    yearOneTotal,
    currency: 'INR',
    notes:
      timestamp >= '16:24'
        ? 'Proposed figures reflect Q4 amendment uplift pending price approval.'
        : 'Proposed equals current until amendment is validated.',
  }
}

function approvalsFor(timestamp: SimulatedTime) {
  const vp =
    timestamp >= '16:43'
      ? ('approved' as const)
      : timestamp >= '16:36'
        ? ('requested' as const)
        : ('pending' as const)

  const finance =
    timestamp >= '16:48'
      ? ('approved' as const)
      : timestamp >= '16:43'
        ? ('requested' as const)
        : timestamp >= '16:36'
          ? ('pending' as const)
          : ('not_required' as const)

  const price =
    timestamp >= '16:48'
      ? ('approved' as const)
      : timestamp >= '16:24'
        ? ('pending' as const)
        : ('not_required' as const)

  return {
    currentPolicy: 'Spend exceptions above 8% YoY require VP Ops + Finance dual approval.',
    policyReference: 'POL-PROC-2026-07 §4.2',
    items: [
      {
        id: 'pol',
        label: 'Current policy',
        status: 'approved' as const,
        actor: 'Policy Registry',
        updatedAt: '2026-07-01T00:00:00+05:30',
        detail: 'Active procurement exception policy for transport rate changes.',
      },
      {
        id: 'vp',
        label: 'VP approval',
        status: vp,
        actor: 'Ananya Krishnan',
        updatedAt: timestamp >= '16:43' ? '2026-12-14T16:40:00+05:30' : undefined,
        detail: 'Commercial exception for night-shift coach reservation.',
      },
      {
        id: 'fin',
        label: 'Finance approval',
        status: finance,
        actor: 'Suresh Iyer',
        updatedAt: timestamp >= '16:48' ? '2026-12-14T16:46:00+05:30' : undefined,
        detail: 'Year-one cost envelope concurrence.',
      },
      {
        id: 'price',
        label: 'Price approval',
        status: price,
        actor: 'Procurement Pricing Desk',
        updatedAt: timestamp >= '16:48' ? '2026-12-14T16:47:00+05:30' : undefined,
        detail: 'Supplier rate card acceptance against amendment.',
      },
    ],
  }
}

function responsibilityFor(timestamp: SimulatedTime) {
  if (timestamp === '17:01') {
    return {
      taskOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      handoffStatus: 'blocked' as const,
      handoffTo: 'Supplier Recovery Desk',
      dueTime: '17:00 IST',
      taskDescription: 'Recover reservation after missed supplier cutoff.',
      blockers: ['Supplier soft hold released', 'No confirmation PO issued'],
    }
  }
  if (timestamp >= '16:48') {
    return {
      taskOwner: 'Leena Das',
      ownerRole: 'Procurement Lead',
      handoffStatus: 'owned' as const,
      dueTime: '17:00 IST',
      taskDescription: 'Send supplier confirmation using approved draft.',
      blockers: [],
    }
  }
  if (timestamp >= '16:43') {
    return {
      taskOwner: 'Suresh Iyer',
      ownerRole: 'Finance',
      handoffStatus: 'handed_off' as const,
      handoffTo: 'Leena Das',
      dueTime: '16:55 IST',
      taskDescription: 'Complete Finance price gate concurrence.',
      blockers: ['Awaiting Finance sign-off'],
    }
  }
  if (timestamp >= '16:36') {
    return {
      taskOwner: 'Ananya Krishnan',
      ownerRole: 'VP Ops',
      handoffStatus: 'awaiting_handoff' as const,
      handoffTo: 'Leena Das',
      dueTime: '16:45 IST',
      taskDescription: 'VP commercial exception for rate uplift.',
      blockers: ['VP review in progress'],
    }
  }
  if (timestamp >= '16:24') {
    return {
      taskOwner: 'VendorOps Desk',
      ownerRole: 'Shared',
      handoffStatus: 'awaiting_handoff' as const,
      handoffTo: 'Leena Das',
      dueTime: '16:40 IST',
      taskDescription: 'Validate amendment pricing against policy threshold.',
      blockers: ['Rate amendment unverified'],
    }
  }
  return {
    taskOwner: 'Leena Das',
    ownerRole: 'Procurement Lead',
    handoffStatus: 'owned' as const,
    dueTime: '16:30 IST',
    taskDescription: 'Establish whether 12 coaches are reserved.',
    blockers: ['Booking status unknown'],
  }
}

function reminderFor(timestamp: SimulatedTime): ReminderSnapshot {
  if (timestamp === '17:01') {
    return {
      action: 'cancel',
      statusLabel: 'Cancel — deadline passed',
      lastActionAt: '2026-12-14T17:00:00+05:30',
      recipient: 'ops@puneexpress.co.in',
      subject: 'Hold request withdrawn — post cutoff',
      rationale: 'Supplier cutoff elapsed; cancel outstanding reminder cycle.',
      replaySafe: true,
    }
  }
  if (timestamp >= '16:48') {
    return {
      action: 'keep',
      statusLabel: 'Keep — confirmation pending send',
      lastActionAt: '2026-12-14T16:47:00+05:30',
      recipient: 'ops@puneexpress.co.in',
      subject: 'Confirm 12 coaches — Pune night shift',
      rationale: 'Approvals complete; keep reminder until confirmation is issued.',
      replaySafe: true,
    }
  }
  if (timestamp >= '16:43') {
    return {
      action: 'replace',
      statusLabel: 'Replace — Finance chase',
      lastActionAt: '2026-12-14T16:43:00+05:30',
      recipient: 'suresh.iyer@tamarind.works',
      subject: 'Urgent: Finance concurrence needed before 5 PM',
      rationale: 'Replace prior VP chase with Finance-focused reminder.',
      replaySafe: true,
    }
  }
  if (timestamp >= '16:36') {
    return {
      action: 'create',
      statusLabel: 'Create — approval chase',
      lastActionAt: '2026-12-14T16:36:00+05:30',
      recipient: 'ananya.krishnan@tamarind.works',
      subject: 'VP exception needed — Pune buses',
      rationale: 'Create internal reminder for pending dual approval.',
      replaySafe: true,
    }
  }
  return {
    action: 'create',
    statusLabel: 'Create — discovery follow-up',
    lastActionAt: undefined,
    recipient: 'vendorops@tamarind.works',
    subject: 'Need reservation status for 12 Pune coaches',
    rationale: 'No reminder yet; create once ownership of the check is clear.',
    replaySafe: true,
  }
}

function draftsFor(timestamp: SimulatedTime): DraftsSnapshot {
  return {
    supplierEmail: {
      id: 'draft-supplier-1',
      kind: 'supplier_email',
      label: 'Supplier email draft',
      to: 'ops@puneexpress.co.in',
      subject: 'Confirmation — 12 Pune night-shift coaches (14 Dec 2026)',
      body:
        timestamp >= '16:48'
          ? `Dear Pune Express Ops,\n\nPlease confirm reservation of 12 coaches for Tamarind Works night shift tonight under CTR-TW-2025-0841 / amendment CTR-AMD-2026-0112.\n\nVP and Finance approvals are on file. Kindly hold inventory past 17:00 IST upon receipt of this confirmation.\n\nRegards,\nLeena Das\nProcurement Lead, Tamarind Works`
          : `Dear Pune Express Ops,\n\nWe are verifying reservation status for 12 night-shift coaches for Monday 14 December 2026.\n\nPlease treat this as a DRAFT only — final confirmation will follow once internal approvals close.\n\nRegards,\nLeena Das\nProcurement Lead, Tamarind Works`,
      isDraft: true,
      lastUpdatedAt: `2026-12-14T${timestamp}:00+05:30`,
    },
    internalReminder: {
      id: 'draft-internal-1',
      kind: 'internal_reminder',
      label: 'Internal reminder draft',
      to:
        timestamp >= '16:43'
          ? 'suresh.iyer@tamarind.works'
          : timestamp >= '16:36'
            ? 'ananya.krishnan@tamarind.works'
            : 'vendorops@tamarind.works',
      subject: reminderFor(timestamp).subject,
      body: `This is an INTERNAL REMINDER DRAFT (not sent).\n\nContext: The 5 PM Decision — Pune Night Shift.\nOwner: Leena Das\nSimulated time: ${TIME_LABELS[timestamp]}\n\n${reminderFor(timestamp).rationale}\n\nNo emails are dispatched from this interface.`,
      isDraft: true,
      lastUpdatedAt: `2026-12-14T${timestamp}:00+05:30`,
    },
  }
}

function alertsFor(timestamp: SimulatedTime, decision: DashboardPayload['decision']) {
  const resolved = timestamp >= '16:48'
  const severity = resolved
    ? ('low' as const)
    : decision.countdownMinutes != null && decision.countdownMinutes <= 60
      ? ('critical' as const)
      : ('high' as const)
  const status = resolved ? ('resolved' as const) : ('active' as const)
  const alert = {
    id: `mock-task:reservation_security`,
    kind: 'reservation_security',
    severity,
    title: resolved
      ? 'Reservation security verified'
      : 'Critical: reservation not confirmed',
    description: resolved
      ? 'A qualifying booking-desk HOLD receipt is verified at this checkpoint.'
      : `Pune night shift bus reservation is not confirmed. Supplier deadline is approaching (${decision.countdownLabel}). The qualifying booking request has not been verified.`,
    businessImpact: resolved
      ? 'Capacity hold is evidenced. Price approval remains a separate decision.'
      : 'Capacity remains unsecured until a qualifying HOLD receipt is verified.',
    recommendedAction: decision.recommendedAction,
    owner: decision.currentOwner,
    ownerId: null,
    deadlineAt: decision.deadlineAt,
    deadlineLabel: decision.countdownLabel,
    deadlineMinutesRemaining: decision.countdownMinutes,
    evidenceIds: [] as string[],
    status,
    lastUpdatedAt: new Date().toISOString(),
    reason: resolved
      ? 'Mock: receipt verified at later checkpoint.'
      : 'Mock: derived from unconfirmed reservation state for UI scaffolding.',
  }
  return {
    primary: resolved ? null : alert,
    active: resolved ? [] : [alert],
    resolved: resolved ? [alert] : [],
    count: resolved ? 0 : 1,
    generatedAt: new Date().toISOString(),
    checkpoint: timestamp,
    taskId: 'mock-task',
    recalculation: {
      mode: 'checkpoint',
      triggers: ['dataset_change', 'checkpoint_change'],
      liveIntegrationsConnected: false,
    },
  }
}

export function buildMockDashboard(query: DashboardQuery): DashboardPayload {
  const { timestamp, dataset } = query
  const records = evidenceFor(timestamp, dataset)
  const decision = decisionFor(timestamp)

  return {
    meta: {
      title: 'The 5 PM Decision',
      subtitle: 'Pune Night Shift',
      // No assumed calendar date — include decisionDate only when the dataset provides one.
      supplierDeadlineLabel: '5:00 PM',
      actor: 'Leena Das',
      organization: 'Tamarind Works',
      timestamp,
      dataset,
      generatedAt: new Date().toISOString(),
    },
    decision,
    financials: financialsFor(timestamp, dataset),
    approvals: approvalsFor(timestamp),
    evidence: {
      categories: ['contracts', 'emails', 'chats', 'sign_offs', 'delivery_logs'],
      records,
      totalCount: records.length,
    },
    responsibility: responsibilityFor(timestamp),
    reminder: reminderFor(timestamp),
    drafts: draftsFor(timestamp),
    alerts: alertsFor(timestamp, decision),
  }
}

