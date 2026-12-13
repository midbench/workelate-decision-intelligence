/**
 * Simulated decision clock: demo HH:MM preset (e.g. "16:12") or full ISO
 * timestamp from the dataset / API timeline checkpoints.
 */
export type SimulatedTime = string

export type TimelineMode = 'demo' | 'dynamic'

export interface TimelineCheckpoint {
  value: string
  key?: string | null
  label: string
  kind: string
}

export interface TimelineSnapshot {
  mode: TimelineMode
  checkpoints: TimelineCheckpoint[]
  selected: string
}

export type DatasetSize = 1000 | 10000

export type BookingStatus =
  | 'unknown'
  | 'unconfirmed'
  | 'partially_confirmed'
  | 'confirmed'
  | 'at_risk'
  | 'missed'

export type ApprovalState =
  | 'not_required'
  | 'pending'
  | 'requested'
  | 'approved'
  | 'rejected'
  | 'expired'

export type ReminderAction = 'create' | 'keep' | 'replace' | 'cancel'

export type EvidenceCategory =
  | 'contracts'
  | 'emails'
  | 'chats'
  | 'sign_offs'
  | 'delivery_logs'
  | 'handoffs'

export type RecordStatus =
  | 'active'
  | 'superseded'
  | 'pending'
  | 'verified'
  | 'flagged'
  | 'archived'

export type HandoffStatus =
  | 'owned'
  | 'awaiting_handoff'
  | 'handed_off'
  | 'blocked'
  | 'completed'

export type LoadState = 'idle' | 'loading' | 'success' | 'error' | 'empty'

export interface DashboardQuery {
  timestamp: SimulatedTime
  dataset: DatasetSize
  timelineMode?: TimelineMode
}

export interface DecisionSnapshot {
  bookingStatus: BookingStatus
  currentOwner: string
  ownerRole: string
  deadlineAt: string | null
  countdownLabel: string
  countdownMinutes: number | null
  recommendedAction: string
  recommendedActionDetail: string
  urgency: 'low' | 'medium' | 'high' | 'critical'
  busesRequired: number
  location: string
  shift: string
}

export interface FinancialSnapshot {
  originalAnnualCost: number
  currentAnnualCost: number
  proposedAnnualCost: number
  percentageIncrease: number
  yearOneTotal: number
  currency: string
  notes: string
}

export interface ApprovalItem {
  id: string
  label: string
  status: ApprovalState
  actor?: string
  updatedAt?: string
  detail?: string
}

export interface ApprovalSnapshot {
  currentPolicy: string
  policyReference: string
  items: ApprovalItem[]
}

export interface EvidenceRecord {
  id: string
  sourceId: string
  category: EvidenceCategory
  title: string
  timestamp: string
  sender: string
  status: RecordStatus
  summary: string
  handoffStatus?: string
  recipientId?: string
  recipientName?: string
  taskId?: string
}

export interface EvidenceSnapshot {
  categories: EvidenceCategory[]
  records: EvidenceRecord[]
  totalCount: number
}

export interface ResponsibilitySnapshot {
  taskOwner: string
  ownerRole: string
  handoffStatus: HandoffStatus
  handoffTo?: string
  dueTime: string
  taskDescription: string
  blockers: string[]
  ownerId?: string | null
  handoffId?: string | null
  receiptId?: string | null
  state?: string | null
  taskId?: string | null
  staticOwnerId?: string | null
  staticOwnerName?: string | null
  ownershipAsOf?: string | null
  pendingProposalIds?: string[]
  handoffNullMeans?: string | null
}

export interface OwnershipHandoffRecord {
  id: string
  status?: string
  at?: string
  atIst?: string
  to?: string
  toName?: string | null
  fromOwnerId?: string | null
  fromOwnerName?: string | null
  taskId?: string
}

export interface OwnershipSnapshot {
  taskId: string
  staticOwnerId?: string | null
  staticOwnerName?: string | null
  staticOwnerLabel?: string | null
  effectiveOwnerId?: string | null
  effectiveOwnerName?: string | null
  effectiveOwnerLabel?: string | null
  handoffId?: string | null
  ownershipAsOf?: string | null
  handoffNullMeans?: string
  proposedHandoffs: OwnershipHandoffRecord[]
  acceptedHandoffs: OwnershipHandoffRecord[]
  pendingProposals: OwnershipHandoffRecord[]
  ownerAtEmails: Array<{
    mailId: string
    at: string
    atIst?: string
    sender?: string
    to?: string
    delivery?: string
    bodyPrefix?: string
    thenOwnerId?: string
    thenOwnerName?: string | null
    thenHandoffId?: string | null
  }>
  sourceIds: string[]
}

export interface ReminderSnapshot {
  action: ReminderAction
  statusLabel: string
  lastActionAt?: string
  recipient: string
  subject: string
  rationale: string
  replaySafe: boolean
  ring?: string | null
  ledger?: string | null
  engineAction?: string | null
}

export type ReminderLifecycleStatus =
  | 'pending'
  | 'created'
  | 'resolved'
  | 'stopped'

export interface ReminderActivityEvent {
  id: string
  at: string
  outcome: string
  fingerprint?: string | null
  reminder?: string | null
  ring?: string | null
  ledger?: string | null
  message?: string | null
  dataset?: string | null
  timestampKey?: string | null
  reusedExisting?: boolean
}

export interface ReminderActivitySnapshot {
  title: string
  taskId: string
  taskTitle: string
  recipient: string
  triggerReason: string
  reminderId: string | null
  proposalId: string | null
  engineReminder?: string | null
  engineAction?: string | null
  ring?: string | null
  status: ReminderLifecycleStatus
  statusDetail: string
  createdAt: string | null
  updatedAt?: string | null
  lastReplayAt?: string | null
  emailDelivery: {
    status: 'not_sent' | 'sent'
    detail: string
  }
  idempotency: {
    replayAttempts: number
    recordsCreated: number
    duplicateAttemptsPrevented: number
    lastOutcome?: string | null
    singleRowPerOrgTask: boolean
    note: string
  }
  history: ReminderActivityEvent[]
  persisted: boolean
}

export interface DraftMessage {
  id: string
  kind: 'supplier_email' | 'internal_reminder'
  label: string
  to: string
  subject: string
  body: string
  isDraft: true
  lastUpdatedAt: string
}

export interface DraftsSnapshot {
  supplierEmail: DraftMessage
  internalReminder: DraftMessage
}

export interface DashboardMeta {
  title: string
  subtitle: string
  /** Only present when the dataset explicitly provides a calendar date. */
  decisionDate?: string
  /** Derived from agreement.cutoff — null when cut-off is unavailable. */
  supplierDeadlineLabel: string | null
  supplierDeadlineAt?: string | null
  actor?: string
  organization?: string
  timestamp: SimulatedTime
  timestampKey?: string | null
  timelineMode?: TimelineMode
  dataset: DatasetSize
  generatedAt: string
  questionId?: string
  taskId?: string
}

export type EvidenceVerdict =
  | 'accepted'
  | 'rejected'
  | 'supporting'
  | 'informational'

export interface WhatChangedItem {
  field: string
  from: unknown
  to: unknown
}

export interface WhatChangedSnapshot {
  previousTimestamp: SimulatedTime | null
  previousLabel: string | null
  currentTimestamp: SimulatedTime
  currentLabel: string
  isFirstCheckpoint: boolean
  summary: string
  changes: WhatChangedItem[]
  newEvidenceIds: string[]
  newEvidenceCount: number
  current: {
    reservationState?: string | null
    receipt?: string | null
    owner?: string | null
    action?: string | null
    cleared?: boolean | null
    quote?: string | null
  }
}

export interface EvidenceInsight {
  decision: string
  sourceId: string | null
  recordId: string | null
  recordType: string | null
  timestamp: string | null
  title?: string | null
  verdict: EvidenceVerdict
  reason: string
  impact: string
  isBookingDeskReceipt: boolean
  isOrdinarySupplierMail: boolean
}

export interface DecisionTraceFinding {
  label: string
  value: string
  verified: boolean
  note?: string | null
}

export interface DecisionTraceEvidenceRef {
  id: string
  title: string
  category?: string | null
  inEvidenceExplorer?: boolean
}

export interface DecisionTracePresentation {
  checked: string
  outcome: string
  findings: DecisionTraceFinding[]
  whyItMatters: string
  evidence: DecisionTraceEvidenceRef[]
  warnings: string[]
}

export interface DecisionTraceStep {
  step: number
  title: string
  status: 'ok' | 'blocked' | 'open' | string
  result: Record<string, unknown> | null
  explanation: string
  presentation?: DecisionTracePresentation
}

/** Step 1 identity result fields (plus optional access-check fields). */
export interface IdentityTraceResult {
  org?: string | null
  viewer?: string | null
  viewerName?: string | null
  task?: string | null
  room?: string | null
  accessGranted?: boolean
  accessState?: string | null
  accessId?: string | null
  accessAt?: string | null
}

export interface IntelligenceSnapshot {
  timelineLabel: string
  whatChanged: WhatChangedSnapshot
  evidenceInsights: EvidenceInsight[]
  decisionTrace: DecisionTraceStep[]
  ownership?: OwnershipSnapshot
  checkpointState: {
    reservationState?: string | null
    owner?: string | null
    receipt?: string | null
    cleared?: boolean | null
    action?: string | null
    quote?: string | null
    handoff?: string | null
    taskId?: string | null
    staticOwner?: string | null
  }
}

export type AlertSeverity = 'critical' | 'high' | 'medium' | 'low'
export type AlertStatus = 'active' | 'resolved' | 'dismissed'

export interface ProactiveAlert {
  id: string
  kind: string
  severity: AlertSeverity
  title: string
  description: string
  businessImpact: string
  recommendedAction: string
  owner: string | null
  ownerId?: string | null
  deadlineAt: string | null
  deadlineLabel: string | null
  deadlineMinutesRemaining: number | null
  evidenceIds: string[]
  status: AlertStatus
  lastUpdatedAt: string
  reason: string
}

export interface AlertsSnapshot {
  primary: ProactiveAlert | null
  active: ProactiveAlert[]
  resolved: ProactiveAlert[]
  count: number
  generatedAt: string
  checkpoint?: string | null
  taskId?: string | null
  recalculation?: {
    mode: string
    triggers: string[]
    liveIntegrationsConnected: boolean
  }
}

export interface DashboardPayload {
  meta: DashboardMeta
  timeline?: TimelineSnapshot
  decision: DecisionSnapshot
  financials: FinancialSnapshot
  approvals: ApprovalSnapshot
  evidence: EvidenceSnapshot
  responsibility: ResponsibilitySnapshot
  ownership?: OwnershipSnapshot
  reminder: ReminderSnapshot
  drafts: DraftsSnapshot
  intelligence?: IntelligenceSnapshot
  alerts?: AlertsSnapshot
  reminderActivity?: ReminderActivitySnapshot
}

export interface ApiError {
  message: string
  code?: string
  details?: string
}

export interface ReplayResult {
  success: boolean
  message: string
  reminder: ReminderSnapshot
  duplicatesCreated: boolean
  reminderActivity?: ReminderActivitySnapshot
  idempotency?: {
    outcome: string
    replayAttempts: number
    recordsCreated: number
    duplicateAttemptsPrevented: number
    reusedExisting: boolean
  }
}
