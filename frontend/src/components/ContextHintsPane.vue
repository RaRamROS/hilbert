<script setup lang="ts">
import { computed } from 'vue'
import { useWorkspaceStore } from '../state/workspaceStore'
import { renderLatexMarkdown } from '../utils/latexMarkdown'

const store = useWorkspaceStore()
const { nextHintLevel } = store

const contextPack = computed(() => store.state.activeTheorem?.context ?? null)

const hasContextContent = computed(() => {
  const ctx = contextPack.value
  if (!ctx) return false
  return Boolean(
    (ctx.axioms && ctx.axioms.length > 0) ||
      (ctx.definitions && ctx.definitions.length > 0) ||
      (ctx.suggested_methods && ctx.suggested_methods.length > 0),
  )
})

function renderMd(text: string): string {
  return renderLatexMarkdown(text)
}
</script>

<template>
  <aside class="panel context-hints-pane" aria-labelledby="context-heading">
    <div class="pane-header">
      <div class="section-label">
        <span class="step-badge">2</span>
        <h2 id="context-heading">Contexto y Hints</h2>
      </div>

      <button
        v-if="store.state.activeTheorem"
        type="button"
        class="btn btn-ghost btn-xs"
        :disabled="store.state.loadingContext"
        title="Volver a solicitar contexto al proveedor actual"
        @click="store.startOrLoadObjective(true)"
      >
        ↻ Regenerar
      </button>
    </div>

    <div v-if="!store.state.activeTheorem" class="empty-state">
      <p>
        Define un objetivo arriba y pulsa <strong>Preparar Contexto</strong> para recibir
        los axiomas permitidos, definiciones previas y pistas graduales.
      </p>
    </div>

    <template v-else>
      <div class="context-meta">
        <span v-if="store.state.activeTheorem.domain" class="domain-pill">
          {{ store.state.activeTheorem.domain }}
        </span>
        <span v-if="store.state.contextCached" class="cache-pill" title="Recuperado de SQLite local">
          SQLite caché
        </span>
      </div>

      <div v-if="hasContextContent && contextPack" class="context-blocks">
        <div v-if="contextPack.axioms && contextPack.axioms.length" class="context-group">
          <h3>Axiomas y Propiedades Permitidas</h3>
          <ul class="math-list">
            <li
              v-for="(ax, idx) in contextPack.axioms"
              :key="`ax-${idx}`"
              class="markdown-body"
              v-html="renderMd(ax)"
            />
          </ul>
        </div>

        <div
          v-if="contextPack.definitions && contextPack.definitions.length"
          class="context-group"
        >
          <h3>Definiciones Previas</h3>
          <ul class="math-list">
            <li
              v-for="(def, idx) in contextPack.definitions"
              :key="`def-${idx}`"
              class="markdown-body"
              v-html="renderMd(def)"
            />
          </ul>
        </div>

        <div
          v-if="contextPack.suggested_methods && contextPack.suggested_methods.length"
          class="context-group"
        >
          <h3>Estrategias Sugeridas</h3>
          <div class="method-tags">
            <span
              v-for="(method, idx) in contextPack.suggested_methods"
              :key="`m-${idx}`"
              class="method-tag markdown-body"
              v-html="renderMd(method)"
            />
          </div>
        </div>

        <div v-if="contextPack.notation_notes" class="context-note">
          <strong>Notación:</strong>
          <div class="markdown-body" v-html="renderMd(contextPack.notation_notes)" />
        </div>
      </div>

      <hr class="divider" />

      <!-- Subsección de Pistas Progresivas -->
      <div class="hints-section">
        <div class="hints-header">
          <h3>Pistas Graduales (Hints)</h3>
          <span class="hint-counter">{{ store.state.hints.length }} solicitadas</span>
        </div>

        <p v-if="store.state.hints.length === 0" class="hint-explainer">
          ¿Atascado? Pide una pista adaptada a lo que llevas redactado sin revelar la
          solución completa.
        </p>

        <div v-else class="hints-list">
          <article
            v-for="hint in store.state.hints"
            :key="hint.id"
            class="hint-card"
          >
            <span class="hint-level-tag">Nivel {{ hint.level }} / 3</span>
            <div class="markdown-body" v-html="renderMd(hint.hint_markdown)" />
          </article>
        </div>

        <button
          type="button"
          class="btn btn-secondary btn-full"
          :disabled="store.state.loadingHint"
          @click="store.requestNextHint()"
        >
          {{
            store.state.loadingHint
              ? 'Generando pista socrática...'
              : `💡 Pedir Hint (Nivel ${nextHintLevel} de 3)`
          }}
        </button>
      </div>
    </template>
  </aside>
</template>
