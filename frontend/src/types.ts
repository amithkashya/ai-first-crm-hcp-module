export type HCP = {
  id: number;
  name: string;
  specialty: string;
  institution: string;
  city: string;
  segment: string;
  preferred_channel: string;
  consent_status: string;
  last_interaction_at: string | null;
};

export type SampleProvided = {
  product: string;
  quantity: number;
};

export type InteractionPayload = {
  hcp_id: number;
  rep_id: number;
  interaction_type: string;
  occurred_at: string;
  duration_minutes: number | null;
  raw_notes: string;
  products: string[];
  topics: string[];
  samples_provided: SampleProvided[];
  sentiment: string;
  follow_up_date: string | null;
  follow_up_owner: string | null;
  source: string;
};

export type Interaction = InteractionPayload & {
  id: number;
  summary: string;
  objections: string[];
  opportunities: string[];
  compliance_flags: string[];
  next_best_action: string | null;
  created_at: string;
  updated_at: string;
};

export type ChatMessage = {
  id: string;
  role: 'rep' | 'agent';
  content: string;
  toolActivity?: string[];
};
