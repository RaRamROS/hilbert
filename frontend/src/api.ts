import type {
  AttemptRecord,
  ContextResponse,
  HintPayload,
  HintRecord,
  LookupResponse,
  ProofEvaluation,
  ProviderConfig,
  ProviderId,
  TheoremRecord,
} from './types'

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
  }

  const response = await fetch(url, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  })

  if (!response.ok) {
    let detail = `Error HTTP ${response.status}`
    try {
      const body = (await response.json()) as { detail?: string }
      if (body.detail) detail = body.detail
    } catch {
      // Ignorar si no es JSON
    }
    throw new Error(detail)
  }

  return (await response.json()) as T
}

export const hilbertApi = {
  listProviders(): Promise<{ providers: ProviderConfig[] }> {
    return requestJson('/api/providers')
  },

  updateProvider(
    providerId: ProviderId,
    payload: { api_key?: string; selected_model?: string; base_url?: string },
  ): Promise<ProviderConfig> {
    return requestJson(`/api/providers/${providerId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    })
  },

  clearCredentials(providerId: ProviderId): Promise<ProviderConfig> {
    return requestJson(`/api/providers/${providerId}/credentials`, {
      method: 'DELETE',
    })
  },

  testProvider(
    providerId: ProviderId,
  ): Promise<{ ok: boolean; provider_id: string; model: string }> {
    return requestJson(`/api/providers/${providerId}/test`, {
      method: 'POST',
    })
  },

  startOAuth(
    providerId: ProviderId,
    clientId: string,
    clientSecret?: string,
  ): Promise<{ authorization_url: string; state: string; redirect_uri: string }> {
    return requestJson(`/api/auth/oauth/${providerId}/start`, {
      method: 'POST',
      body: JSON.stringify({
        client_id: clientId,
        client_secret: clientSecret || undefined,
      }),
    })
  },

  lookupTheorem(objective: string): Promise<LookupResponse> {
    const params = new URLSearchParams({ objective })
    return requestJson(`/api/theorems/lookup?${params.toString()}`)
  },

  listTheorems(onlySolved = false): Promise<{ theorems: TheoremRecord[] }> {
    const params = new URLSearchParams({ only_solved: String(onlySolved) })
    return requestJson(`/api/theorems?${params.toString()}`)
  },

  getTheoremDetail(theoremId: number): Promise<{
    theorem: TheoremRecord
    hints: HintRecord[]
    attempts: AttemptRecord[]
    validated_attempt: AttemptRecord | null
  }> {
    return requestJson(`/api/theorems/${theoremId}`)
  },

  buildContext(payload: {
    objective: string
    provider_id: ProviderId
    refresh?: boolean
  }): Promise<ContextResponse> {
    return requestJson('/api/theorems/context', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  requestHint(
    theoremId: number,
    payload: {
      provider_id: ProviderId
      current_draft: string
      hint_level?: number
    },
  ): Promise<{ hint: HintPayload; record: HintRecord }> {
    return requestJson(`/api/theorems/${theoremId}/hints`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  evaluateProof(
    theoremId: number,
    payload: {
      provider_id: ProviderId
      proof_markdown: string
    },
  ): Promise<{
    evaluation: ProofEvaluation
    attempt: AttemptRecord
    theorem: TheoremRecord
  }> {
    return requestJson(`/api/theorems/${theoremId}/evaluate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  saveDraft(
    theoremId: number,
    proofMarkdown: string,
  ): Promise<{ attempt: AttemptRecord }> {
    return requestJson(`/api/theorems/${theoremId}/draft`, {
      method: 'POST',
      body: JSON.stringify({ proof_markdown: proofMarkdown }),
    })
  },
}
