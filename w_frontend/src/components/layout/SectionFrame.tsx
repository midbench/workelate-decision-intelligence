import type { ReactNode } from 'react'

interface SectionFrameProps {
  id: string
  title: string
  description?: string
  children: ReactNode
  className?: string
}

export function SectionFrame({
  id,
  title,
  description,
  children,
  className,
}: SectionFrameProps) {
  return (
    <section id={id} className={className} aria-labelledby={`${id}-heading`}>
      <div className="mb-3">
        <h2
          id={`${id}-heading`}
          className="text-sm font-semibold tracking-tight text-navy-950"
        >
          {title}
        </h2>
        {description ? (
          <p className="mt-0.5 text-xs text-muted sm:text-sm">{description}</p>
        ) : null}
      </div>
      <div className="space-y-4">{children}</div>
    </section>
  )
}
