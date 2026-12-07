export interface MathSnippet {
  label: string
  title: string
  insert: string
  /** Cuántos caracteres retroceder el cursor desde el final del texto insertado */
  cursorBack?: number
  category: 'symbol' | 'set' | 'structure'
}

export const MATH_SNIPPETS: MathSnippet[] = [
  { label: '√x', title: 'Raíz cuadrada', insert: '$\\sqrt{}$', cursorBack: 2, category: 'symbol' },
  { label: '∀', title: 'Para todo', insert: '$\\forall $', cursorBack: 1, category: 'symbol' },
  { label: '∃', title: 'Existe', insert: '$\\exists $', cursorBack: 1, category: 'symbol' },
  { label: '∈', title: 'Pertenece a', insert: '$\\in $', cursorBack: 1, category: 'symbol' },
  { label: '∉', title: 'No pertenece a', insert: '$\\notin $', cursorBack: 1, category: 'symbol' },
  { label: '⟹', title: 'Implica', insert: '$\\implies $', cursorBack: 1, category: 'symbol' },
  { label: '⟺', title: 'Si y sólo si', insert: '$\\iff $', cursorBack: 1, category: 'symbol' },
  { label: '≠', title: 'Distinto de', insert: '$\\neq $', cursorBack: 1, category: 'symbol' },
  { label: 'p/q', title: 'Fracción LaTeX', insert: '$\\frac{}{}$', cursorBack: 4, category: 'symbol' },
  { label: 'mcd', title: 'Máximo común divisor coprimo', insert: '$\\gcd(p, q) = 1$', category: 'symbol' },

  { label: 'ℝ', title: 'Números Reales', insert: '$\\mathbb{R}$', category: 'set' },
  { label: 'ℤ', title: 'Números Enteros', insert: '$\\mathbb{Z}$', category: 'set' },
  { label: 'ℚ', title: 'Números Racionales', insert: '$\\mathbb{Q}$', category: 'set' },
  { label: 'ℕ', title: 'Números Naturales', insert: '$\\mathbb{N}$', category: 'set' },

  {
    label: 'Bloque $$',
    title: 'Ecuación centrada en bloque',
    insert: '\n$$\n\n$$\n',
    cursorBack: 4,
    category: 'structure',
  },
  {
    label: 'Absurdo',
    title: 'Plantilla de inicio por reducción al absurdo',
    insert: '**Supongamos, por reducción al absurdo, que** ',
    category: 'structure',
  },
  {
    label: 'Unicidad',
    title: 'Plantilla para probar unicidad asumiendo dos elementos',
    insert: '**Sean** $e_1, e_2$ dos elementos que satisfacen la propiedad. Demostraremos que $e_1 = e_2$.\n\n',
    category: 'structure',
  },
  {
    label: 'Inducción',
    title: 'Esqueleto de inducción matemática',
    insert: '### Caso base ($n = 1$)\n\n\n### Hipótesis inductiva\nSupongamos que la propiedad vale para $n = k$.\n\n### Paso inductivo ($n = k + 1$)\n',
    category: 'structure',
  },
  {
    label: '∎ Q.E.D.',
    title: 'Cierre formal de demostración',
    insert: '\n\nPor lo tanto, queda demostrado lo pedido. $\\blacksquare$',
    category: 'structure',
  },
]

export const EXAMPLE_OBJECTIVES: string[] = [
  'Demostrar que $\\sqrt{2}$ es irracional',
  'Demostrar la unicidad del $0$ (neutro aditivo) en $\\mathbb{R}$',
  'Demostrar que la suma de dos números enteros pares es par',
  'Demostrar por inducción que $1 + 2 + \\dots + n = \\frac{n(n+1)}{2}$ para todo $n \\in \\mathbb{N}$',
]
