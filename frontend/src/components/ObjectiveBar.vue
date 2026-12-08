<script setup lang="ts">
import { computed } from 'vue'
import { useWorkspaceStore } from '../state/workspaceStore'
import { renderLatexMarkdown } from '../utils/latexMarkdown'
import { EXAMPLE_OBJECTIVES } from '../utils/mathSnippets'

const store = useWorkspaceStore()

const hasLatexInObjective = computed(() => store.state.objectiveInput.includes('$'))

const renderedObjectivePreview = computed(() =>
  renderLatexMarkdown(store.state.objectiveInput),
)

function onInput(event: Event) {
  const target = event.target as HTMLInputElement
  store.scheduleLookup(target.value)
}

function pickExample(example: string) {
  store.scheduleLookup(example)
}

function onSelectSolvedHistory(event: Event) {
  const select = event.target as HTMLSelectElement
  const id = Number(select.value)
  if (id > 0) {
    void store.loadTheoremFromHistory(id)
    select.value = ''
  }
}
</script>

<template>
  <section class="panel objective-section" aria-labelledby="objective-heading">
    <div class="objective-top-row">
      <div class="section-label">
        <span class="step-badge">1</span>
        <h2 id="objective-heading">Objetivo de la Demostración</h2>
      </div>

      <div
        v-if="
          store.state.solvedHistory.length > 0 || store.state.inProgressHistory.length > 0
        "
        class="history-picker"
      >
        <label for="solved-history-select" class="sr-only">Historial local de objetivos</label>
        <select id="solved-history-select" @change="onSelectSolvedHistory">
          <option value="">
            📚 Historial local ({{ store.state.solvedHistory.length }} logradas{{
              store.state.inProgressHistory.length > 0
                ? ` · ${store.state.inProgressHistory.length} en curso`
                : ''
            }})
          </option>
          <optgroup
            v-if="store.state.solvedHistory.length > 0"
            label="Demostraciones logradas"
          >
            <option
              v-for="item in store.state.solvedHistory"
              :key="`s-${item.id}`"
              :value="item.id"
            >
              ✓ {{ item.raw_objective }}
            </option>
          </optgroup>
          <optgroup
            v-if="store.state.inProgressHistory.length > 0"
            label="En progreso / borradores"
          >
            <option
              v-for="item in store.state.inProgressHistory"
              :key="`p-${item.id}`"
              :value="item.id"
            >
              ⏳ {{ item.raw_objective }}
            </option>
          </optgroup>
        </select>
      </div>
    </div>

    <form class="objective-form" @submit.prevent="store.startOrLoadObjective(false)">
      <input
        type="text"
        class="objective-input"
        :value="store.state.objectiveInput"
        placeholder="Ej: Demostrar que $\sqrt{2}$ es irracional, o demostrar la unicidad del $0$ en $\mathbb{R}$..."
        aria-label="Objetivo matemático a demostrar"
        @input="onInput"
      />
      <button
        type="submit"
        class="btn btn-primary"
        :disabled="store.state.loadingContext || !store.state.objectiveInput.trim()"
      >
        {{
          store.state.loadingContext
            ? 'Preparando...'
            : store.state.activeTheorem &&
                store.state.activeTheorem.raw_objective === store.state.objectiveInput.trim()
              ? 'Contexto Activo'
              : 'Preparar Contexto'
        }}
      </button>
    </form>

    <div v-if="hasLatexInObjective" class="objective-latex-preview">
      <span class="preview-tag">Vista LaTeX:</span>
      <div class="rendered-inline" v-html="renderedObjectivePreview" />
    </div>

    <div class="example-chips">
      <span class="chips-caption">Ejemplos rápidos:</span>
      <button
        v-for="example in EXAMPLE_OBJECTIVES"
        :key="example"
        type="button"
        class="chip"
        @click="pickExample(example)"
      >
        {{ example }}
      </button>
    </div>

    <!-- Aviso de deduplicación en SQLite cuando la demostración ya fue lograda -->
    <div
      v-if="store.state.lookupResult?.already_solved && store.state.lookupResult.exact_match"
      class="solved-alert"
      role="status"
    >
      <div class="solved-alert-text">
        <strong>✅ Ya lograste esta demostración anteriormente</strong>
        <span>
          Guardada en tu base local{{
            store.state.lookupResult.exact_match.domain
              ? ` (${store.state.lookupResult.exact_match.domain})`
              : ''
          }}. No necesitas repetirla salvo que quieras practicar otro enfoque.
        </span>
      </div>
      <div class="solved-alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-sm"
          @click="
            store.loadTheoremFromHistory(store.state.lookupResult.exact_match.id)
          "
        >
          Ver demostración validada
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          @click="
            store.startOrLoadObjective(false).then(() => store.startFreshPracticeAttempt())
          "
        >
          Practicar de nuevo
        </button>
      </div>
    </div>

    <!-- Aviso de demostraciones similares ya resueltas -->
    <div
      v-else-if="
        store.state.lookupResult && store.state.lookupResult.similar_solved.length > 0
      "
      class="similar-alert"
    >
      <span>🔎 Demostración similar ya lograda en tu historial:</span>
      <button
        v-for="sim in store.state.lookupResult.similar_solved"
        :key="sim.id"
        type="button"
        class="chip chip-accent"
        @click="store.loadTheoremFromHistory(sim.id)"
      >
        ✓ {{ sim.raw_objective }}
      </button>
    </div>
  </section>
</template>
