import type { HCP, Interaction, InteractionPayload } from './types';

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers ?? {}) },
    ...options,
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || response.statusText);
  }
  return response.json() as Promise<T>;
}

export const crmApi = {
  hcps: () => request<HCP[]>('/api/hcps'),
  interactions: (hcpId?: number) => request<Interaction[]>(`/api/interactions${hcpId ? `?hcp_id=${hcpId}` : ''}`),
  createInteraction: (payload: InteractionPayload) =>
    request<Interaction>('/api/interactions', { method: 'POST', body: JSON.stringify(payload) }),
  editInteraction: (interactionId: number, updates: Partial<InteractionPayload>) =>
    request<Interaction>(`/api/interactions/${interactionId}`, { method: 'PATCH', body: JSON.stringify(updates) }),
  chat: (message: string, hcpId: number | null, repId: number) =>
    request<{ reply: string; tool_activity: string[] }>('/api/agent/message', {
      method: 'POST',
      body: JSON.stringify({ message, hcp_id: hcpId, rep_id: repId }),
    }),
};
