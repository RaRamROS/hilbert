<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { hilbertApi } from '../api'
import { useWorkspaceStore } from '../state/workspaceStore'
import type { ProviderId } from '../types'

const store = useWorkspaceStore()

const selectedTab = ref<ProviderId>(store.state.activeProviderId)
const apiKeyInput = ref('')
const modelInput = ref('')
const baseUrlInput = ref('')
const oauthClientId = ref('')
const oauthClientSecret = ref('')

const statusBanner = reactive({
  type: '' as '' | 'ok' | 'err',
  text: '',
})
const busyAction = ref(false)

const currentConfig = computed(() =>
  store.state.providers.find((p) => p.provider_id === selectedTab.value),
)

const MODEL_SUGGESTIONS: Record<ProviderId, string[]> = {
  google: ['gemini-2.5-flash', 'gemini-2.5-pro'],
  claude: ['claude-sonnet-4-20250514', 'claude-3-7-sonnet-latest'],
  openai: ['gpt-4.1-mini', 'gpt-4.1', 'o4-mini'],
  local: ['qwen2.5:7b', 'llama3.1:8b', 'deepseek-r1:8b', 'mistral:7b'],
}

function syncFormFromConfig() {
  const cfg = currentConfig.value
  apiKeyInput.value = ''
  modelInput.value = cfg?.selected_model ?? ''
  baseUrlInput.value = cfg?.base_url ?? (selectedTab.value === 'local' ? 'http://127.0.0.1:11434/v1' : '')
  statusBanner.type = ''
  statusBanner.text = ''
}

watch(
  () => [selectedTab.value, store.state.showProviderModal],
  () => {
    if (store.state.showProviderModal) {
      syncFormFromConfig()
    }
  },
  { immediate: true },
)

function selectTab(id: ProviderId) {
  selectedTab.value = id
}

async function saveProvider() {
  busyAction.value = true
  statusBanner.type = ''
  try {
    await hilbertApi.updateProvider(selectedTab.value, {
      api_key: apiKeyInput.value.trim() || undefined,
      selected_model: modelInput.value.trim() || undefined,
      base_url:
        selectedTab.value === 'local' || baseUrlInput.value.trim()
          ? baseUrlInput.value.trim()
          : undefined,
    })
    apiKeyInput.value = ''
    await store.refreshProviders()
    store.state.activeProviderId = selectedTab.value
    statusBanner.type = 'ok'
    statusBanner.text =
      'Configuración guardada localmente (credenciales cifradas con AES-256-GCM).'
  } catch (err) {
    statusBanner.type = 'err'
    statusBanner.text = err instanceof Error ? err.message : 'Error al guardar proveedor.'
  } finally {
    busyAction.value = false
  }
}

async function testConnection() {
  busyAction.value = true
  statusBanner.type = ''
  try {
    const res = await hilbertApi.testProvider(selectedTab.value)
    statusBanner.type = 'ok'
    statusBanner.text = `Conexión verificada con '${res.provider_id}' (${res.model}).`
  } catch (err) {
    statusBanner.type = 'err'
    statusBanner.text =
      err instanceof Error ? err.message : 'No se pudo conectar con el proveedor.'
  } finally {
    busyAction.value = false
  }
}

async function removeCredentials() {
  busyAction.value = true
  statusBanner.type = ''
  try {
    await hilbertApi.clearCredentials(selectedTab.value)
    await store.refreshProviders()
    statusBanner.type = 'ok'
    statusBanner.text = 'Credenciales eliminadas de la bóveda local.'
  } catch (err) {
    statusBanner.type = 'err'
    statusBanner.text = err instanceof Error ? err.message : 'Error al borrar credencial.'
  } finally {
    busyAction.value = false
  }
}

async function launchGoogleOAuth() {
  busyAction.value = true
  statusBanner.type = ''
  try {
    const res = await hilbertApi.startOAuth(
      selectedTab.value,
      oauthClientId.value.trim(),
      oauthClientSecret.value.trim(),
    )
    window.open(res.authorization_url, '_blank', 'noopener,noreferrer')
    statusBanner.type = 'ok'
    statusBanner.text =
      'Se abrió la autorización OAuth en una nueva pestaña. Al finalizar, pulsa "Actualizar estado".'
  } catch (err) {
    statusBanner.type = 'err'
    statusBanner.text = err instanceof Error ? err.message : 'No se pudo iniciar OAuth.'
  } finally {
    busyAction.value = false
  }
}
</script>

<template>
  <div
    v-if="store.state.showProviderModal"
    class="modal-backdrop"
    role="dialog"
    aria-modal="true"
    aria-labelledby="provider-modal-title"
    @click.self="store.state.showProviderModal = false"
  >
    <div class="modal-card">
      <div class="modal-header">
        <div>
          <h2 id="provider-modal-title">Proveedores de IA y Bóveda Local</h2>
          <p class="modal-subtitle">
            Las API keys y tokens OAuth se cifran en reposo con
            <code>AES-256-GCM</code> en tu máquina y nunca regresan al navegador.
          </p>
        </div>
        <button
          type="button"
          class="btn btn-ghost btn-sm"
          aria-label="Cerrar configuración"
          @click="store.state.showProviderModal = false"
        >
          ✕
        </button>
      </div>

      <div class="provider-tabs" role="tablist">
        <button
          v-for="prov in store.state.providers"
          :key="prov.provider_id"
          type="button"
          class="provider-tab"
          :class="{ active: selectedTab === prov.provider_id }"
          @click="selectTab(prov.provider_id)"
        >
          <span
            class="status-dot"
            :class="prov.is_configured ? 'dot-ok' : 'dot-idle'"
          />
          {{ store.providerLabel(prov.provider_id) }}
        </button>
      </div>

      <div v-if="currentConfig" class="modal-body">
        <div class="current-status-bar">
          <span>
            Estado:
            <strong v-if="currentConfig.is_configured">
              Configurado ({{ currentConfig.auth_mode }}
              {{ currentConfig.masked_hint ? `· ${currentConfig.masked_hint}` : '' }})
            </strong>
            <strong v-else>Pendiente de credenciales</strong>
          </span>
          <button
            type="button"
            class="btn btn-ghost btn-xs"
            @click="
              store.state.activeProviderId = selectedTab;
              store.refreshProviders();
            "
          >
            Usar como activo / Actualizar estado
          </button>
        </div>

        <div class="form-field">
          <label for="model-input">Modelo a utilizar</label>
          <input
            id="model-input"
            v-model="modelInput"
            type="text"
            placeholder="Nombre del modelo"
          />
          <div class="model-chips">
            <button
              v-for="m in MODEL_SUGGESTIONS[selectedTab]"
              :key="m"
              type="button"
              class="chip"
              @click="modelInput = m"
            >
              {{ m }}
            </button>
          </div>
        </div>

        <div v-if="selectedTab === 'local'" class="form-field">
          <label for="baseurl-input">
            URL del servidor local (compatible con <code>/v1/chat/completions</code>)
          </label>
          <input
            id="baseurl-input"
            v-model="baseUrlInput"
            type="url"
            placeholder="http://127.0.0.1:11434/v1"
          />
          <small class="field-hint">
            Ollama usa <code>http://127.0.0.1:11434/v1</code> · LM Studio usa
            <code>http://127.0.0.1:1234/v1</code>
          </small>
        </div>

        <div class="form-field">
          <label for="apikey-input">
            {{
              selectedTab === 'local'
                ? 'API Key (opcional para servidores locales protegidos)'
                : 'API Key (se cifrará con AES-256-GCM)'
            }}
          </label>
          <input
            id="apikey-input"
            v-model="apiKeyInput"
            type="password"
            autocomplete="off"
            :placeholder="
              currentConfig.masked_hint
                ? `Guardada actualmente (${currentConfig.masked_hint}) — escribe para reemplazar`
                : 'Pega aquí tu API key...'
            "
          />
        </div>

        <!-- Opción OAuth 2.0 PKCE para proveedores compatibles (ej. Google) -->
        <details v-if="currentConfig.oauth_supported" class="oauth-box">
          <summary>Conectar con cuenta Google vía OAuth 2.0 PKCE (Desktop App)</summary>
          <div class="oauth-fields">
            <p class="field-hint">
              Si cuentas con un OAuth Client ID de escritorio en Google Cloud Console (con
              redirect loopback habilitado), puedes iniciar sesión con PKCE sin usar API Key:
            </p>
            <input
              v-model="oauthClientId"
              type="text"
              placeholder="Google OAuth Client ID (xxx.apps.googleusercontent.com)"
            />
            <input
              v-model="oauthClientSecret"
              type="password"
              autocomplete="off"
              placeholder="Client Secret (opcional según perfil Desktop)"
            />
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              :disabled="busyAction"
              @click="launchGoogleOAuth"
            >
              Iniciar sesión con Google OAuth PKCE
            </button>
          </div>
        </details>

        <div
          v-if="statusBanner.text"
          class="modal-banner"
          :class="statusBanner.type === 'ok' ? 'banner-ok' : 'banner-err'"
        >
          {{ statusBanner.text }}
        </div>

        <div class="modal-footer">
          <button
            v-if="currentConfig.auth_mode !== 'none'"
            type="button"
            class="btn btn-danger-ghost"
            :disabled="busyAction"
            @click="removeCredentials"
          >
            Borrar credencial
          </button>
          <div class="footer-right">
            <button
              type="button"
              class="btn btn-secondary"
              :disabled="busyAction"
              @click="testConnection"
            >
              Probar conexión
            </button>
            <button
              type="button"
              class="btn btn-primary"
              :disabled="busyAction"
              @click="saveProvider"
            >
              Guardar y activar
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
