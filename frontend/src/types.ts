export type ProviderId = 'google' | 'claude' | 'openai' | 'local'
export type AuthMode = 'api_key' | 'oauth' | 'none'
export type ProofVerdict = 'validated' | 'incomplete' | 'flawed'
export type StepVerdict = 'valid' | 'gap' | 'error'

export interface ProviderConfig {
  provider_id: ProviderId
  auth_mode: AuthMode
  is_configured: boolean
  masked_hint: string | null
  base_url: string | null
  selected_model: string
  updated_at: string
  oauth_supported: boolean
}

export interface ContextPack {
  canonical_title?: string
  domain?: string
  axioms?: string[]
  definitions?: string[]
  suggested_methods?: string[]
  notation_notes?: string
}

export interface TheoremRecord {
  id: number
  raw_objective: string
  normalized_key: string
  domain: string
  context: ContextPack
  is_solved: boolean
  solved_at: string | null
  created_at: string
}

export interface HintPayload {
  level: number
  title: string
  hint_markdown: string
  guiding_question: string
}

export interface HintRecord {
  id: number
  theorem_id: number
  level: number
  hint_markdown: string
  created_at: string
}

export interface StepFeedback {
  step_excerpt: string
  verdict: StepVerdict
  comment_markdown: string
}

export interface ProofEvaluation {
  status: ProofVerdict
  summary_markdown: string
  step_feedback: StepFeedback[]
  axioms_used: string[]
  missing_justifications: string[]
  next_action_suggestion: string
}

export interface AttemptRecord {
  id: number
  theorem_id: number
  proof_markdown: string
  status: 'draft' | ProofVerdict
  evaluation: Partial<ProofEvaluation>
  provider: string
  model: string
  created_at: string
  updated_at: string
}

export interface LookupResponse {
  normalized_key: string
  already_solved: boolean
  exact_match: TheoremRecord | null
  validated_attempt: AttemptRecord | null
  similar_solved: TheoremRecord[]
}

export interface ContextResponse {
  theorem: TheoremRecord
  cached: boolean
  hints: HintRecord[]
  validated_attempt: AttemptRecord | null
  latest_attempt?: AttemptRecord | null
}
