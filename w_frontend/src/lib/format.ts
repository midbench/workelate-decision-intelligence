import type {
  ApprovalState,
  BookingStatus,
  EvidenceCategory,
  HandoffStatus,
  RecordStatus,
  ReminderAction,
} from '../types'

export function formatCurrency(amount: number, currency = 'INR'): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(amount)
}

export function formatTimestamp(iso: string): string {
  try {
    return new Intl.DateTimeFormat('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true,
      timeZone: 'Asia/Kolkata',
    }).format(new Date(iso))
  } catch {
    return iso
  }
}

/** Labels aligned with GUIDE followup.state (kept / late / open / overdue / expired). */
export function bookingLabel(status: BookingStatus): string {
  const map: Record<BookingStatus, string> = {
    unknown: 'Unknown',
    unconfirmed: 'Open',
    partially_confirmed: 'Late',
    confirmed: 'Kept',
    at_risk: 'Overdue',
    missed: 'Expired',
  }
  return map[status]
}

export function approvalLabel(status: ApprovalState): string {
  const map: Record<ApprovalState, string> = {
    not_required: 'Not required',
    pending: 'Pending',
    requested: 'Requested',
    approved: 'Approved',
    rejected: 'Rejected',
    expired: 'Expired',
  }
  return map[status]
}

export function recordStatusLabel(status: RecordStatus): string {
  const map: Record<RecordStatus, string> = {
    active: 'Active',
    superseded: 'Superseded',
    pending: 'Pending',
    verified: 'Verified',
    flagged: 'Flagged',
    archived: 'Archived',
  }
  return map[status]
}

export function handoffLabel(status: HandoffStatus): string {
  const map: Record<HandoffStatus, string> = {
    owned: 'Owned',
    awaiting_handoff: 'Awaiting handoff',
    handed_off: 'Handed off',
    blocked: 'Blocked',
    completed: 'Completed',
  }
  return map[status]
}

export function reminderActionLabel(action: ReminderAction): string {
  const map: Record<ReminderAction, string> = {
    create: 'Create',
    keep: 'Keep',
    replace: 'Replace',
    cancel: 'Cancel',
  }
  return map[action]
}

export function evidenceCategoryLabel(category: EvidenceCategory): string {
  const map: Record<EvidenceCategory, string> = {
    contracts: 'Contracts',
    emails: 'Emails',
    chats: 'Chats',
    sign_offs: 'Sign-offs',
    delivery_logs: 'Delivery logs',
    handoffs: 'Handoffs',
  }
  return map[category]
}

export function percentLabel(value: number): string {
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(1)}%`
}
