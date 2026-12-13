import { FileText } from 'lucide-react'
import type { DraftMessage, DraftsSnapshot } from '../../types'
import { formatTimestamp } from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Card, CardHeader } from '../ui/Card'

interface DraftPanelProps {
  drafts: DraftsSnapshot
}

export function DraftPanel({ drafts }: DraftPanelProps) {
  return (
    <Card>
      <CardHeader
        title="Message drafts"
        subtitle="Supplier and internal drafts only — never sent from this interface"
      />
      <div className="grid gap-4 lg:grid-cols-2">
        <DraftCard draft={drafts.supplierEmail} />
        <DraftCard draft={drafts.internalReminder} />
      </div>
    </Card>
  )
}

function DraftCard({ draft }: { draft: DraftMessage }) {
  return (
    <article className="rounded-md border border-dashed border-navy-200 bg-navy-50/40 p-4">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <FileText className="h-4 w-4 text-navy-700" />
          <h3 className="text-sm font-semibold text-navy-900">{draft.label}</h3>
        </div>
        <Badge tone="navy">DRAFT</Badge>
      </div>

      <dl className="space-y-2 text-sm">
        <div>
          <dt className="text-xs tracking-wide text-muted uppercase">To</dt>
          <dd className="mt-0.5 font-mono text-xs text-navy-800">{draft.to}</dd>
        </div>
        <div>
          <dt className="text-xs tracking-wide text-muted uppercase">Subject</dt>
          <dd className="mt-0.5 text-navy-900">{draft.subject}</dd>
        </div>
      </dl>

      <pre className="mt-3 max-h-56 overflow-auto whitespace-pre-wrap rounded border border-border bg-surface p-3 font-sans text-xs leading-relaxed text-navy-800">
        {draft.body}
      </pre>

      <p className="mt-2 text-[11px] text-muted">
        Draft marked · last updated {formatTimestamp(draft.lastUpdatedAt)} · send disabled
      </p>
    </article>
  )
}
