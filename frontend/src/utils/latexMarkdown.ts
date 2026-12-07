import katex from 'katex'

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function renderKatexSafe(tex: string, displayMode: boolean): string {
  try {
    return katex.renderToString(tex.trim(), {
      displayMode,
      throwOnError: false,
      trust: false,
      strict: false,
    })
  } catch {
    return `<code class="math-error">${escapeHtml(tex)}</code>`
  }
}

/**
 * Renderizador ligero, determinista y seguro contra XSS para Markdown + LaTeX (KaTeX).
 * Soporta bloques `$$...$$`, `\[...\]`, fórmulas en línea `$...$`, `\(...\)`,
 * código inline/bloques, encabezados, citas, listas, negritas y cursivas.
 */
export function renderLatexMarkdown(source: string): string {
  if (!source || !source.trim()) {
    return ''
  }

  const tokens: string[] = []
  const stash = (html: string): string => {
    const id = `@@HILBERT_TOK_${tokens.length}@@`
    tokens.push(html)
    return id
  }

  let working = source.replace(/\r\n/g, '\n')

  // 1. Proteger bloques de código cercados ```...```
  working = working.replace(/```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g, (_m, _lang, code: string) =>
    stash(`<pre class="md-code-block"><code>${escapeHtml(code.trimEnd())}</code></pre>`),
  )

  // 2. Proteger código inline `...` antes de buscar delimitadores $
  working = working.replace(/`([^`\n]+)`/g, (_m, code: string) =>
    stash(`<code class="md-inline-code">${escapeHtml(code)}</code>`),
  )

  // 3. Renderizar bloques matemáticos $$...$$ y \[...\]
  working = working.replace(/\$\$([\s\S]+?)\$\$/g, (_m, tex: string) =>
    stash(`<div class="math-block">${renderKatexSafe(tex, true)}</div>`),
  )
  working = working.replace(/\\\[([\s\S]+?)\\\]/g, (_m, tex: string) =>
    stash(`<div class="math-block">${renderKatexSafe(tex, true)}</div>`),
  )

  // 4. Renderizar matemáticas inline \(...\) y $...$
  working = working.replace(/\\\(([^\n]+?)\\\)/g, (_m, tex: string) =>
    stash(renderKatexSafe(tex, false)),
  )
  working = working.replace(/(?<!\\)\$(?!\s)([^\n$]+?)(?<!\s)\$(?!\d)/g, (_m, tex: string) =>
    stash(renderKatexSafe(tex, false)),
  )

  // 5. Escapar cualquier HTML restante del usuario o del modelo
  working = escapeHtml(working)

  // 6. Formato inline Markdown básico (**negrita** y *cursiva*)
  const formatInline = (line: string): string =>
    line
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>')

  // 7. Procesar líneas por bloques estructurales
  const lines = working.split('\n')
  const htmlBlocks: string[] = []
  let listType: 'ul' | 'ol' | null = null
  let listItems: string[] = []
  let paragraphLines: string[] = []

  const flushList = () => {
    if (listType && listItems.length > 0) {
      htmlBlocks.push(`<${listType}>${listItems.join('')}</${listType}>`)
    }
    listType = null
    listItems = []
  }

  const flushParagraph = () => {
    if (paragraphLines.length > 0) {
      htmlBlocks.push(`<p>${paragraphLines.map(formatInline).join('<br />')}</p>`)
      paragraphLines = []
    }
  }

  for (const rawLine of lines) {
    const trimmed = rawLine.trim()

    if (!trimmed) {
      flushParagraph()
      flushList()
      continue
    }

    // Si la línea es exclusivamente un bloque matemático o de código stasheado
    if (/^@@HILBERT_TOK_\d+@@$/.test(trimmed)) {
      flushParagraph()
      flushList()
      htmlBlocks.push(trimmed)
      continue
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/)
    if (headingMatch) {
      flushParagraph()
      flushList()
      const level = headingMatch[1].length + 1 // h2..h4 dentro del panel
      htmlBlocks.push(`<h${level}>${formatInline(headingMatch[2])}</h${level}>`)
      continue
    }

    if (trimmed.startsWith('&gt; ')) {
      flushParagraph()
      flushList()
      htmlBlocks.push(`<blockquote>${formatInline(trimmed.slice(5))}</blockquote>`)
      continue
    }

    const ulMatch = trimmed.match(/^[-*]\s+(.+)$/)
    if (ulMatch) {
      flushParagraph()
      if (listType !== 'ul') {
        flushList()
        listType = 'ul'
      }
      listItems.push(`<li>${formatInline(ulMatch[1])}</li>`)
      continue
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.+)$/)
    if (olMatch) {
      flushParagraph()
      if (listType !== 'ol') {
        flushList()
        listType = 'ol'
      }
      listItems.push(`<li>${formatInline(olMatch[1])}</li>`)
      continue
    }

    flushList()
    paragraphLines.push(rawLine)
  }

  flushParagraph()
  flushList()

  // 8. Restaurar tokens KaTeX y de código
  let finalHtml = htmlBlocks.join('\n')
  finalHtml = finalHtml.replace(/@@HILBERT_TOK_(\d+)@@/g, (_m, indexStr: string) => {
    const idx = Number(indexStr)
    return tokens[idx] ?? ''
  })

  return finalHtml
}
