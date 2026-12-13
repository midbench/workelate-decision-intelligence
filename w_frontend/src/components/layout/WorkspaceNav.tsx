import clsx from 'clsx'
import {
  LayoutDashboard,
  GitCompareArrows,
  FileSearch,
  Landmark,
  ListTree,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'

export type WorkspaceSection =
  | 'overview'
  | 'timeline'
  | 'evidence'
  | 'financial'
  | 'trace'
  | 'ai'

const NAV_ITEMS: { id: WorkspaceSection; label: string; icon: LucideIcon }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'timeline', label: 'Timeline', icon: GitCompareArrows },
  { id: 'evidence', label: 'Evidence', icon: FileSearch },
  { id: 'financial', label: 'Financial Analysis', icon: Landmark },
  { id: 'trace', label: 'Decision Trace', icon: ListTree },
  { id: 'ai', label: 'AI Assistant', icon: Sparkles },
]

interface WorkspaceNavProps {
  active: WorkspaceSection
  onChange: (section: WorkspaceSection) => void
  /** Desktop sticky rail vs mobile drawer panel */
  variant?: 'sidebar' | 'drawer'
  className?: string
}

export function WorkspaceNav({
  active,
  onChange,
  variant = 'sidebar',
  className,
}: WorkspaceNavProps) {
  const isDrawer = variant === 'drawer'

  return (
    <nav
      className={clsx(
        'flex flex-col bg-surface',
        isDrawer
          ? 'h-full w-full'
          : 'hidden h-full w-60 shrink-0 overflow-y-auto border-r border-border sm:flex',
        className,
      )}
      aria-label="Workspace sections"
    >
      {!isDrawer ? (
        <div className="border-b border-border-subtle px-4 py-3">
          <p className="text-[11px] font-semibold tracking-[0.1em] text-navy-600 uppercase">
            Workspace
          </p>
          <p className="mt-0.5 text-xs text-muted">Decision sections</p>
        </div>
      ) : null}

      <ul className="flex flex-1 flex-col gap-0.5 p-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const selected = active === item.id
          return (
            <li key={item.id}>
              <button
                type="button"
                onClick={() => onChange(item.id)}
                className={clsx(
                  'flex w-full items-center gap-2.5 rounded-md px-3 py-2.5 text-left text-sm font-medium transition-colors',
                  selected
                    ? 'bg-navy-900 text-white'
                    : 'text-navy-700 hover:bg-slate-100 hover:text-navy-950',
                )}
                aria-current={selected ? 'page' : undefined}
              >
                <Icon
                  className={clsx('h-4 w-4 shrink-0', selected ? 'opacity-90' : 'opacity-70')}
                  aria-hidden
                />
                <span className="truncate">{item.label}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

export { NAV_ITEMS }
