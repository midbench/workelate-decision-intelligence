import type { FinancialSnapshot } from '../../types'
import { formatCurrency, percentLabel } from '../../lib/format'
import { Card, CardHeader } from '../ui/Card'

interface FinancialComparisonProps {
  financials: FinancialSnapshot
}

export function FinancialComparison({ financials }: FinancialComparisonProps) {
  const items = [
    {
      label: 'Original annual',
      value: formatCurrency(financials.originalAnnualCost, financials.currency),
    },
    {
      label: 'Current annual',
      value: formatCurrency(financials.currentAnnualCost, financials.currency),
    },
    {
      label: 'Proposed annual',
      value: formatCurrency(financials.proposedAnnualCost, financials.currency),
    },
    {
      label: 'Increase',
      value: percentLabel(financials.percentageIncrease),
      emphasize: financials.percentageIncrease > 8,
    },
    {
      label: 'Year-one total',
      value: formatCurrency(financials.yearOneTotal, financials.currency),
    },
  ]

  return (
    <Card>
      <CardHeader
        title="Financial comparison"
        subtitle="Engine-derived annualised costs for the Pune night-shift fleet"
      />
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-5">
        {items.map((item) => (
          <div
            key={item.label}
            className="rounded-md border border-border-subtle bg-slate-50 px-3 py-3"
          >
            <p className="text-[11px] font-medium tracking-wide text-muted uppercase">
              {item.label}
            </p>
            <p
              className={`mt-2 font-mono text-base font-semibold tracking-tight sm:text-lg ${
                item.emphasize ? 'text-warning' : 'text-navy-950'
              }`}
            >
              {item.value}
            </p>
          </div>
        ))}
      </div>
      {financials.notes ? (
        <p className="mt-3 text-xs leading-relaxed text-muted">{financials.notes}</p>
      ) : null}
    </Card>
  )
}
