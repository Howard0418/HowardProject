import React from 'react'

interface RubyTextProps {
  text: string
  className?: string
}

/**
 * Parses inline {漢字|ふりがな} ruby markup and [[target]] underline markup.
 */
export const RubyText: React.FC<RubyTextProps> = ({ text, className = '' }) => {
  const tokenRegex = /(\{[^|{}]+\|[^|{}]+\}|\[\[[^[\]]+\]\]|★)/g
  const parts = text.split(tokenRegex)

  return (
    <span className={`font-jp ${className}`}>
      {parts.map((part, index) => {
        if (!part) return null

        if (part.startsWith('{') && part.endsWith('}')) {
          const inner = part.slice(1, -1)
          const sepIndex = inner.indexOf('|')
          if (sepIndex !== -1) {
            const kanji = inner.slice(0, sepIndex)
            const reading = inner.slice(sepIndex + 1)
            return (
              <ruby key={index}>
                {kanji}
                <rt>{reading}</rt>
              </ruby>
            )
          }
        }

        if (part.startsWith('[[') && part.endsWith(']]')) {
          const target = part.slice(2, -2)
          return (
            <span
              key={index}
              className="mx-0.5 border-b-2 border-[#2b4c65] px-0.5 font-semibold text-[#2b4c65]"
            >
              {target}
            </span>
          )
        }

        if (part === '★') {
          return (
            <span
              key={index}
              className="mx-1 inline-flex h-6 w-6 items-center justify-center rounded border border-[#2b4c65]/40 bg-[#edf2f6] text-xs font-semibold text-[#2b4c65] align-middle"
              aria-label="星號位置"
            >
              ★
            </span>
          )
        }

        return <React.Fragment key={index}>{part}</React.Fragment>
      })}
    </span>
  )
}
