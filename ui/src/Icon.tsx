import type { ReactNode } from 'react'

// The line icons from the mockup (mockupdesign/chat-ui-mockup.html), drawn on a 16 x 16 grid.
const PATHS = {
  route: (
    <>
      <circle cx="3" cy="8" r="1.6" />
      <path d="M4.6 8h3.4M8 8l3.4-3.6M8 8l3.4 3.6" />
      <circle cx="13" cy="4" r="1.4" />
      <circle cx="13" cy="12" r="1.4" />
    </>
  ),
  book: (
    <>
      <path d="M3 2.5h7a2 2 0 0 1 2 2v9H5a2 2 0 0 1-2-2z" />
      <path d="M5.6 5.6h4" />
    </>
  ),
  table: (
    <>
      <rect x="2" y="3" width="12" height="10" rx="1.5" />
      <path d="M2 6.5h12M6.5 6.5V13" />
    </>
  ),
  check: <path d="M3 8.5 6.5 12 13 4.5" />,
  lock: (
    <>
      <rect x="3.5" y="7" width="9" height="6.5" rx="1.5" />
      <path d="M5.5 7V5.5a2.5 2.5 0 0 1 5 0V7" />
    </>
  ),
  chev: <path d="m4 6 4 4 4-4" />,
  up: <path d="M8 13V3M4 7l4-4 4 4" />,
  compose: (
    <>
      <path d="M9 3H4.5A1.5 1.5 0 0 0 3 4.5v7A1.5 1.5 0 0 0 4.5 13h7a1.5 1.5 0 0 0 1.5-1.5V7" />
      <path d="m8 9 .5-2.2L12.6 2.7a1.4 1.4 0 0 1 2 2L10.2 8.8z" />
    </>
  ),
  chip: (
    <>
      <rect x="4" y="4" width="8" height="8" rx="1.5" />
      <path d="M6.5 1.5V4M9.5 1.5V4M6.5 12v2.5M9.5 12v2.5M1.5 6.5H4M1.5 9.5H4M12 6.5h2.5M12 9.5h2.5" />
    </>
  ),
} satisfies Record<string, ReactNode>

export type IconName = keyof typeof PATHS // "route" | "book" | "table" | ...

// Decorative: the text next to an icon always says what it means, so screen readers skip it.
export default function Icon({ name }: { name: IconName }) {
  return (
    <svg className="ic" viewBox="0 0 16 16" aria-hidden="true">
      {PATHS[name]}
    </svg>
  )
}
