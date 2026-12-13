/**
 * Browser-local Chief AI conversation persistence.
 * Not server-backed — no cross-device / cross-browser memory is claimed.
 */

export type ChiefAiRole = 'user' | 'assistant'

export interface ChiefAiMessage {
  id: string
  role: ChiefAiRole
  content: string
  createdAt: string
  evidenceIds?: string[]
  suggestedNextAction?: string | null
  aiAvailable?: boolean
  error?: boolean
}

export interface ChiefAiConversation {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  dataset: number
  timestamp: string
  timelineMode: 'demo' | 'dynamic'
  messages: ChiefAiMessage[]
}

const STORAGE_KEY = 'workelate.chiefAi.conversations.v1'

function nowIso(): string {
  return new Date().toISOString()
}

function newId(prefix: string): string {
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}_${Date.now().toString(36)}`
}

export function createConversation(meta: {
  dataset: number
  timestamp: string
  timelineMode: 'demo' | 'dynamic'
}): ChiefAiConversation {
  const ts = nowIso()
  return {
    id: newId('conv'),
    title: 'New conversation',
    createdAt: ts,
    updatedAt: ts,
    dataset: meta.dataset,
    timestamp: meta.timestamp,
    timelineMode: meta.timelineMode,
    messages: [],
  }
}

export function loadConversations(): ChiefAiConversation[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw) as ChiefAiConversation[]
    if (!Array.isArray(parsed)) return []
    return parsed.filter((c) => c && typeof c.id === 'string' && Array.isArray(c.messages))
  } catch {
    return []
  }
}

export function saveConversations(conversations: ChiefAiConversation[]): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations.slice(0, 40)))
  } catch {
    // Quota / private mode — conversations remain in-memory only for this session.
  }
}

export function upsertConversation(
  conversations: ChiefAiConversation[],
  conversation: ChiefAiConversation,
): ChiefAiConversation[] {
  const next = [conversation, ...conversations.filter((c) => c.id !== conversation.id)]
  saveConversations(next)
  return next
}

export function deleteConversation(
  conversations: ChiefAiConversation[],
  id: string,
): ChiefAiConversation[] {
  const next = conversations.filter((c) => c.id !== id)
  saveConversations(next)
  return next
}

export function appendMessage(
  conversation: ChiefAiConversation,
  message: Omit<ChiefAiMessage, 'id' | 'createdAt'> &
    Partial<Pick<ChiefAiMessage, 'id' | 'createdAt'>>,
): ChiefAiConversation {
  const full: ChiefAiMessage = {
    id: message.id ?? newId('msg'),
    createdAt: message.createdAt ?? nowIso(),
    role: message.role,
    content: message.content,
    evidenceIds: message.evidenceIds,
    suggestedNextAction: message.suggestedNextAction,
    aiAvailable: message.aiAvailable,
    error: message.error,
  }
  const messages = [...conversation.messages, full]
  const title =
    conversation.messages.length === 0 && full.role === 'user'
      ? full.content.slice(0, 72)
      : conversation.title
  return {
    ...conversation,
    title: title || conversation.title,
    updatedAt: nowIso(),
    messages,
  }
}

export function historyForApi(
  conversation: ChiefAiConversation,
): { role: ChiefAiRole; content: string }[] {
  return conversation.messages
    .filter((m) => !m.error)
    .slice(-8)
    .map((m) => ({ role: m.role, content: m.content }))
}
