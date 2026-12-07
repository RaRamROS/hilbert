<script setup lang="ts">
import { onMounted } from 'vue'
import ContextHintsPane from './components/ContextHintsPane.vue'
import ObjectiveBar from './components/ObjectiveBar.vue'
import ProofWorkspace from './components/ProofWorkspace.vue'
import ProviderModal from './components/ProviderModal.vue'
import { useWorkspaceStore } from './state/workspaceStore'
import type { ProviderId } from './types'

const store = useWorkspaceStore()
const { activeProvider } = store

onMounted(() => {
  void store.initWorkspace()
})

function onChangeProvider(event: Event) {
  const select = event.target as HTMLSelectElement
  store.state.activeProviderId = select.value as ProviderId
}
</script>

<template>
  <div class="app-shell">
    <!-- Cabecera superior con selector rápido de modelo/proveedor -->
    <header class="topbar">
      <div class="brand">
        <span class="brand-symbol" aria-hidden="true">ℋ</span>
        <div>
          <h1>Hilbert</h1>
          <p class="brand-tagline">Tutor Socrático de Demostraciones Matemáticas</p>
        </div>
      </div>

      <div class="provider-controls">
        <label for="active-provider-select" class="sr-only">Proveedor de IA activo</label>
        <div class="provider-select-wrap">
          <span
            class="status-dot"
            :class="activeProvider?.is_configured ? 'dot-ok' : 'dot-idle'"
          />
          <select
            id="active-provider-select"
            :value="store.state.activeProviderId"
            @change="onChangeProvider"
          >
            <option
              v-for="p in store.state.providers"
              :key="p.provider_id"
              :value="p.provider_id"
            >
              {{ store.providerLabel(p.provider_id) }} ({{ p.selected_model }})
            </option>
          </select>
        </div>

        <button
          type="button"
          class="btn btn-secondary btn-sm"
          @click="store.state.showProviderModal = true"
        >
          ⚙️ Configurar Cuentas / APIs
        </button>
      </div>
    </header>

    <!-- Aviso global de errores si ocurre algún problema de red o credenciales -->
    <div v-if="store.state.errorMessage" class="global-error-banner" role="alert">
      <span>⚠️ {{ store.state.errorMessage }}</span>
      <div class="error-actions">
        <button
          type="button"
          class="btn btn-ghost btn-xs"
          @click="store.state.showProviderModal = true"
        >
          Revisar proveedor
        </button>
        <button
          type="button"
          class="btn btn-ghost btn-xs"
          aria-label="Descartar aviso"
          @click="store.state.errorMessage = ''"
        >
          ✕
        </button>
      </div>
    </div>

    <!-- Sección 1 (Arriba): Input de Objetivo -->
    <ObjectiveBar />

    <!-- Debajo del Objetivo: Sección 2 (Izquierda: Hints y Contexto) + Sección 3 (Derecha: Demostración y LaTeX) -->
    <div class="lower-two-column-grid">
      <ContextHintsPane />
      <ProofWorkspace />
    </div>

    <ProviderModal />
  </div>
</template>
