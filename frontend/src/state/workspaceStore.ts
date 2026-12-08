import { computed, reactive } from 'vue'
import { hilbertApi } from '../api'
import type {
  AttemptRecord,
  HintRecord,
  LookupResponse,
  ProofEvaluation,
  ProviderConfig,
  ProviderId,
  TheoremRecord,
} from '../types'

const PROVIDER_LABELS: Record<ProviderId, string> = {
  google: 'Google Gemini',
  claude: 'Anthropic Claude',
  openai: 'OpenAI ChatGPT',
  local: 'Modelo Local (Ollama / LM Studio)',
}

const state = reactive({
  providers: [] as ProviderConfig[],
  activeProviderId: 'local' as ProviderId,
  showProviderModal: false,

  objectiveInput: '',
  lookupResult: null as LookupResponse | null,
  solvedHistory: [] as TheoremRecord[],
  inProgressHistory: [] as TheoremRecord[],

  activeTheorem: null as TheoremRecord | null,
  contextCached: false,
  hints: [] as HintRecord[],
  proofDraft: '',
  latestEvaluation: null as ProofEvaluation | null,
  validatedAttempt: null as AttemptRecord | null,
  viewingValidatedBanner: false,
  draftSavedFeedback: '' as string,

  loadingProviders: false,
  loadingContext: false,
  loadingHint: false,
  loadingEvaluation: false,
  savingDraft: false,
  errorMessage: '' as string,
})

let lookupTimer: ReturnType<typeof setTimeout> | null = null

export function useWorkspaceStore() {
  const activeProvider = computed<ProviderConfig | undefined>(() =>
    state.providers.find((p) => p.provider_id === state.activeProviderId),
  )

  const nextHintLevel = computed<number>(() => {
    if (state.hints.length === 0) return 1
    const maxLevel = Math.max(...state.hints.map((h) => h.level))
    return Math.min(maxLevel + 1, 3)
  })

  function providerLabel(id: ProviderId): string {
    return PROVIDER_LABELS[id] ?? id
  }

  async function initWorkspace(): Promise<void> {
    await Promise.all([refreshProviders(), refreshSolvedHistory()])
  }

  async function refreshProviders(): Promise<void> {
    state.loadingProviders = true
    try {
      const { providers } = await hilbertApi.listProviders()
      state.providers = providers
      // Si el proveedor activo no está configurado pero hay otro que sí (ej. Google o Claude), mantener preferencia sensata
      const current = providers.find((p) => p.provider_id === state.activeProviderId)
      if (!current?.is_configured) {
        const firstConfiguredCloud = providers.find(
          (p) => p.provider_id !== 'local' && p.is_configured,
        )
        if (firstConfiguredCloud) {
          state.activeProviderId = firstConfiguredCloud.provider_id
        }
      }
    } catch (err) {
      state.errorMessage = err instanceof Error ? err.message : 'No se pudo conectar al backend.'
    } finally {
      state.loadingProviders = false
    }
  }

  async function refreshSolvedHistory(): Promise<void> {
    try {
      const { theorems } = await hilbertApi.listTheorems(false)
      state.solvedHistory = theorems.filter((t) => t.is_solved)
      state.inProgressHistory = theorems.filter((t) => !t.is_solved)
    } catch {
      // Silencioso al inicio si aún no hay conexión
    }
  }

  function scheduleLookup(rawObjective: string): void {
    state.objectiveInput = rawObjective
    if (lookupTimer) clearTimeout(lookupTimer)

    const trimmed = rawObjective.trim()
    if (trimmed.length < 4) {
      state.lookupResult = null
      return
    }

    lookupTimer = setTimeout(async () => {
      try {
        state.lookupResult = await hilbertApi.lookupTheorem(trimmed)
      } catch {
        // Ignorar errores transitorios mientras teclea
      }
    }, 320)
  }

  async function startOrLoadObjective(refresh = false): Promise<void> {
    const trimmed = state.objectiveInput.trim()
    if (!trimmed) {
      state.errorMessage = 'Escribe primero un objetivo matemático para demostrar.'
      return
    }

    state.errorMessage = ''
    state.loadingContext = true
    try {
      const res = await hilbertApi.buildContext({
        objective: trimmed,
        provider_id: state.activeProviderId,
        refresh,
      })
      state.activeTheorem = res.theorem
      state.contextCached = res.cached
      state.hints = res.hints
      state.validatedAttempt = res.validated_attempt
      state.latestEvaluation = null
      state.draftSavedFeedback = ''
      state.viewingValidatedBanner = Boolean(res.theorem.is_solved && res.validated_attempt)
      if (!refresh) {
        if (res.validated_attempt) {
          state.proofDraft = res.validated_attempt.proof_markdown
          if (res.validated_attempt.evaluation?.status) {
            state.latestEvaluation = res.validated_attempt.evaluation as ProofEvaluation
          }
        } else if (res.latest_attempt?.proof_markdown) {
          state.proofDraft = res.latest_attempt.proof_markdown
        } else {
          state.proofDraft = ''
        }
        state.lookupResult = await hilbertApi.lookupTheorem(trimmed)
        await refreshSolvedHistory()
      }
    } catch (err) {
      state.errorMessage =
        err instanceof Error ? err.message : 'Error al generar el contexto axiomático.'
    } finally {
      state.loadingContext = false
    }
  }

  async function loadTheoremFromHistory(theoremId: number): Promise<void> {
    state.errorMessage = ''
    state.loadingContext = true
    try {
      const detail = await hilbertApi.getTheoremDetail(theoremId)
      state.activeTheorem = detail.theorem
      state.objectiveInput = detail.theorem.raw_objective
      state.contextCached = true
      state.hints = detail.hints
      state.validatedAttempt = detail.validated_attempt
      state.viewingValidatedBanner = Boolean(
        detail.theorem.is_solved && detail.validated_attempt,
      )
      if (detail.validated_attempt) {
        state.proofDraft = detail.validated_attempt.proof_markdown
        state.latestEvaluation =
          (detail.validated_attempt.evaluation as ProofEvaluation) ?? null
      } else {
        state.proofDraft = detail.attempts[0]?.proof_markdown ?? ''
        state.latestEvaluation = null
      }
      state.lookupResult = await hilbertApi.lookupTheorem(detail.theorem.raw_objective)
    } catch (err) {
      state.errorMessage =
        err instanceof Error ? err.message : 'No fue posible cargar la demostración guardada.'
    } finally {
      state.loadingContext = false
    }
  }

  function loadValidatedAttemptIntoEditor(): void {
    if (!state.validatedAttempt) return
    state.proofDraft = state.validatedAttempt.proof_markdown
    if (state.validatedAttempt.evaluation?.status) {
      state.latestEvaluation = state.validatedAttempt.evaluation as ProofEvaluation
    }
  }

  function startFreshPracticeAttempt(): void {
    state.proofDraft = ''
    state.latestEvaluation = null
    state.viewingValidatedBanner = false
  }

  async function requestNextHint(): Promise<void> {
    if (!state.activeTheorem) {
      state.errorMessage = 'Primero define y carga el objetivo de la demostración.'
      return
    }
    state.errorMessage = ''
    state.loadingHint = true
    try {
      const res = await hilbertApi.requestHint(state.activeTheorem.id, {
        provider_id: state.activeProviderId,
        current_draft: state.proofDraft,
        hint_level: nextHintLevel.value,
      })
      state.hints = [...state.hints, res.record]
    } catch (err) {
      state.errorMessage = err instanceof Error ? err.message : 'No se pudo obtener la pista.'
    } finally {
      state.loadingHint = false
    }
  }

  async function evaluateCurrentProof(): Promise<void> {
    if (!state.activeTheorem) {
      state.errorMessage = 'Primero prepara el objetivo antes de evaluar tu demostración.'
      return
    }
    if (!state.proofDraft.trim()) {
      state.errorMessage = 'Redacta tu demostración en el editor antes de solicitar evaluación.'
      return
    }

    state.errorMessage = ''
    state.loadingEvaluation = true
    try {
      const res = await hilbertApi.evaluateProof(state.activeTheorem.id, {
        provider_id: state.activeProviderId,
        proof_markdown: state.proofDraft,
      })
      state.latestEvaluation = res.evaluation
      state.activeTheorem = res.theorem
      if (res.evaluation.status === 'validated') {
        state.validatedAttempt = res.attempt
        await refreshSolvedHistory()
        state.lookupResult = await hilbertApi.lookupTheorem(res.theorem.raw_objective)
      }
    } catch (err) {
      state.errorMessage =
        err instanceof Error ? err.message : 'Error al evaluar la demostración.'
    } finally {
      state.loadingEvaluation = false
    }
  }

  async function saveCurrentDraft(): Promise<void> {
    if (!state.activeTheorem) return
    state.savingDraft = true
    state.draftSavedFeedback = ''
    try {
      await hilbertApi.saveDraft(state.activeTheorem.id, state.proofDraft)
      state.draftSavedFeedback = 'Borrador guardado en SQLite'
      await refreshSolvedHistory()
      setTimeout(() => {
        state.draftSavedFeedback = ''
      }, 2800)
    } catch (err) {
      state.errorMessage =
        err instanceof Error ? err.message : 'No se pudo guardar el borrador.'
    } finally {
      state.savingDraft = false
    }
  }

  return {
    state,
    activeProvider,
    nextHintLevel,
    providerLabel,
    initWorkspace,
    refreshProviders,
    refreshSolvedHistory,
    scheduleLookup,
    startOrLoadObjective,
    loadTheoremFromHistory,
    loadValidatedAttemptIntoEditor,
    startFreshPracticeAttempt,
    requestNextHint,
    evaluateCurrentProof,
    saveCurrentDraft,
  }
}
