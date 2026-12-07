import assert from 'node:assert/strict'
import test from 'node:test'
import { renderLatexMarkdown } from '../src/utils/latexMarkdown.ts'

test('renderiza fórmulas LaTeX inline y en bloque con KaTeX', () => {
  const html = renderLatexMarkdown(
    'Demostrar que $\\sqrt{2} \\notin \\mathbb{Q}$.\n\n$$2q^2 = p^2$$',
  )
  assert.ok(html.includes('class="katex"'))
  assert.ok(html.includes('class="math-block"'))
})

test('escapa etiquetas HTML peligrosas previniendo ataques XSS', () => {
  const malicious = '<script>alert("xss")</script>\n<img src=x onerror=alert(1)> y $\\forall x$'
  const html = renderLatexMarkdown(malicious)
  assert.ok(!html.includes('<script>'))
  assert.ok(!html.includes('<img'))
  assert.ok(html.includes('&lt;script&gt;'))
  assert.ok(html.includes('class="katex"'))
})

test('no interpreta signos de dólar dentro de bloques de código inline', () => {
  const html = renderLatexMarkdown('Usa la variable `$HOME` y luego calcula $x^2 + 1$.')
  assert.ok(html.includes('<code class="md-inline-code">$HOME</code>'))
  assert.ok(html.includes('class="katex"'))
})
