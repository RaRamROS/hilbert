<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import { useWorkspaceStore } from '../state/workspaceStore'
import type { ProofVerdict, StepVerdict } from '../types'
import { renderLatexMarkdown } from '../utils/latexMarkdown'
import { MATH_SNIPPETS, type MathSnippet } from '../utils/mathSnippets'

const store = useWorkspaceStore()
const { activeProvider } = store

type ViewMode = 'split' | 'editor' | 'preview'
const viewMode = ref<ViewMode>('split')
const editorRef = ref<HTMLTextAreaElement | null>(null)

const renderedDraft = computed(() => renderLatexMarkdown(store.state.proofDraft))

function renderMd(source: string): string {
  return renderLatexMarkdown(source)
}

async function insertSnippet(snippet: MathSnippet) {
  const textarea = editorRef.value
  const current = store.state.proofDraft

  if (!textarea) {
    store.state.proofDraft = current + snippet.insert
    return
  }

  const start = textarea.selectionStart ?? current.length
  const end = textarea.selectionEnd ?? current.length
  const before = current.slice(0, start)
  const after = current.slice(end)

  store.state.proofDraft = `${before}${snippet.insert}${after}`
  await nextTick()

  textarea.focus()
  const back = snippet.cursorBack ?? 0
  const cursorPos = start + snippet.insert.length - back
  textarea.setSelectionRange(cursorPos, cursorPos)
}

function verdictMeta(status: ProofVerdict): { label: string; cssClass: string } {
  if (status === 'validated') {
    return { label: '✅ Demostración Validada', cssClass: 'verdict-validated' }
  }
  if (status === 'incomplete') {
    return { label: '⏳ Demostración Incompleta', cssClass: 'verdict-incomplete' }
  }
  return { label: '⚠️ Requiere Corrección Lógica', cssClass: 'verdict-flawed' }
}

function stepBadgeMeta(verdict: StepVerdict): { label: string; cssClass: string } {
  if (verdict === 'valid') return { label: 'Paso válido', cssClass: 'step-valid' }
  if (verdict === 'gap') return { label: 'Salto lógico', cssClass: 'step-gap' }
  return { label: 'Error', cssClass: 'step-error' }
}
</script>

<template>
  <main class="panel proof-workspace" aria-labelledby="workspace-heading">
    <div class="workspace-header">
      <div class="section-label">
        <span class="step-badge">3</span>
        <h2 id="workspace-heading">Redacción de Demostración y Evaluación</h2>
      </div>

      <div class="view-switcher" role="group" aria-label="Modo de visualización">
        <button
          type="button"
          class="view-btn"
          :class="{ active: viewMode === 'split' }"
          @click="viewMode = 'split'"
        >
          Dividido
        </button>
        <button
          type="button"
          class="view-btn"
          :class="{ active: viewMode === 'editor' }"
          @click="viewMode = 'editor'"
        >
          Editor
        </button>
        <button
          type="button"
          class="view-btn"
          :class="{ active: viewMode === 'preview' }"
          @click="viewMode = 'preview'"
        >
          Vista LaTeX
        </button>
      </div>
    </div>

    <!-- Banner de Modo Estudio cuando el teorema ya fue demostrado con éxito -->
    <div
      v-if="store.state.viewingValidatedBanner && store.state.validatedAttempt"
      class="study-mode-banner"
      role="status"
    >
      <div>
        <strong>🎓 Modo Estudio — Demostración ya validada</strong>
        <span class="study-meta">
          {{
            store.state.validatedAttempt.model
              ? `Validada con ${store.state.validatedAttempt.model}. `
              : ''
          }}Puedes revisar tu prueba lograda o limpiar el lienzo para ensayar otra técnica.
        </span>
      </div>
      <div class="study-actions">
        <button
          type="button"
          class="btn btn-secondary btn-xs"
          @click="store.loadValidatedAttemptIntoEditor()"
        >
          Restaurar prueba validada
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-xs"
          @click="store.startFreshPracticeAttempt()"
        >
          Practicar nuevo enfoque
        </button>
      </div>
    </div>

    <!-- Barra de sugerencias Markdown + LaTeX -->
    <div class="snippets-toolbar" aria-label="Sugerencias de símbolos y estructuras LaTeX">
      <span class="toolbar-label">Sugerencias LaTeX:</span>
      <button
        v-for="snippet in MATH_SNIPPETS"
        :key="snippet.label"
        type="button"
        class="snippet-btn"
        :class="`cat-${snippet.category}`"
        :title="`${snippet.title}: ${snippet.insert.trim()}`"
        @click="insertSnippet(snippet)"
      >
        {{ snippet.label }}
      </button>
    </div>

    <!-- Área Editor + Renderizado LaTeX en vivo -->
    <div class="editor-preview-grid" :class="`mode-${viewMode}`">
      <div v-show="viewMode !== 'preview'" class="editor-column">
        <div class="column-subheader">
          <span>Markdown + LaTeX (<code>$...$</code> inline, <code>$$...$$</code> bloque)</span>
          <span class="shortcut-hint">Ctrl + Enter para evaluar</span>
        </div>
        <textarea
          ref="editorRef"
          v-model="store.state.proofDraft"
          class="proof-textarea"
          placeholder="Redacta aquí tu demostración paso a paso...&#10;&#10;Ejemplo:&#10;**Supongamos, por reducción al absurdo, que** $\sqrt{2} \in \mathbb{Q}$.&#10;Entonces existen $p, q \in \mathbb{Z}$ con $q \neq 0$ y $\gcd(p, q) = 1$ tales que:&#10;$$\sqrt{2} = \frac{p}{q}$$"
          spellcheck="true"
          @keydown.ctrl.enter.prevent="store.evaluateCurrentProof()"
          @keydown.meta.enter.prevent="store.evaluateCurrentProof()"
        />
      </div>

      <div v-show="viewMode !== 'editor'" class="preview-column">
        <div class="column-subheader">
          <span>Previsualización Matemática (KaTeX)</span>
        </div>
        <div class="proof-preview-surface">
          <div
            v-if="renderedDraft"
            class="markdown-body"
            v-html="renderedDraft"
          />
          <p v-else class="preview-placeholder">
            Aquí verás tu demostración renderizada con tipografía matemática conforme
            escribas.
          </p>
        </div>
      </div>
    </div>

    <!-- Barra de acción Evaluar -->
    <div class="workspace-actions">
      <div class="active-provider-note">
        Evaluador:
        <strong>{{ store.providerLabel(store.state.activeProviderId) }}</strong>
        <span v-if="activeProvider">
          ({{ activeProvider.selected_model }})
        </span>
      </div>

      <div class="action-buttons">
        <span v-if="store.state.draftSavedFeedback" class="draft-saved-tag">
          ✓ {{ store.state.draftSavedFeedback }}
        </span>
        <button
          v-if="store.state.activeTheorem"
          type="button"
          class="btn btn-ghost"
          :disabled="store.state.savingDraft"
          @click="store.saveCurrentDraft()"
        >
          {{ store.state.savingDraft ? 'Guardando...' : 'Guardar borrador' }}
        </button>
        <button
          v-if="store.state.validatedAttempt && !store.state.proofDraft"
          type="button"
          class="btn btn-ghost"
          @click="store.loadValidatedAttemptIntoEditor()"
        >
          Cargar demostración lograda
        </button>
        <button
          type="button"
          class="btn btn-primary btn-evaluate"
          :disabled="
            store.state.loadingEvaluation ||
            !store.state.activeTheorem ||
            !store.state.proofDraft.trim()
          "
          @click="store.evaluateCurrentProof()"
        >
          {{
            store.state.loadingEvaluation
              ? 'Analizando rigor lógico...'
              : '✓ Evaluar Demostración'
          }}
        </button>
      </div>
    </div>

    <!-- Panel de Evaluación Estructurada -->
    <section
      v-if="store.state.latestEvaluation"
      class="evaluation-card"
      :class="verdictMeta(store.state.latestEvaluation.status).cssClass"
      aria-live="polite"
    >
      <div class="evaluation-header">
        <h3>{{ verdictMeta(store.state.latestEvaluation.status).label }}</h3>
      </div>

      <div
        class="evaluation-summary markdown-body"
        v-html="renderMd(store.state.latestEvaluation.summary_markdown)"
      />

      <div
        v-if="store.state.latestEvaluation.step_feedback?.length"
        class="step-feedback-list"
      >
        <h4>Revisión Paso a Paso</h4>
        <div
          v-for="(step, idx) in store.state.latestEvaluation.step_feedback"
          :key="`step-${idx}`"
          class="step-item"
        >
          <div class="step-item-header">
            <span class="step-verdict-pill" :class="stepBadgeMeta(step.verdict).cssClass">
              {{ stepBadgeMeta(step.verdict).label }}
            </span>
            <blockquote
              class="step-excerpt markdown-body"
              v-html="renderMd(step.step_excerpt)"
            />
          </div>
          <div
            class="step-comment markdown-body"
            v-html="renderMd(step.comment_markdown)"
          />
        </div>
      </div>

      <div class="evaluation-columns">
        <div
          v-if="store.state.latestEvaluation.axioms_used?.length"
          class="eval-subbox"
        >
          <h4>Axiomas / Lemas Aplicados</h4>
          <ul>
            <li
              v-for="(ax, i) in store.state.latestEvaluation.axioms_used"
              :key="`used-${i}`"
              class="markdown-body"
              v-html="renderMd(ax)"
            />
          </ul>
        </div>

        <div
          v-if="store.state.latestEvaluation.missing_justifications?.length"
          class="eval-subbox eval-missing"
        >
          <h4>Justificaciones Pendientes</h4>
          <ul>
            <li
              v-for="(miss, i) in store.state.latestEvaluation.missing_justifications"
              :key="`miss-${i}`"
              class="markdown-body"
              v-html="renderMd(miss)"
            />
          </ul>
        </div>
      </div>

      <div
        v-if="store.state.latestEvaluation.next_action_suggestion"
        class="socratic-followup"
      >
        <strong>Siguiente paso sugerido:</strong>
        <div
          class="markdown-body"
          v-html="renderMd(store.state.latestEvaluation.next_action_suggestion)"
        />
      </div>
    </section>
  </main>
</template>
