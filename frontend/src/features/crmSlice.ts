import { createAsyncThunk, createSlice, nanoid, PayloadAction } from '@reduxjs/toolkit';

import { crmApi } from '../api';
import type { ChatMessage, HCP, Interaction, InteractionPayload } from '../types';

type CRMState = {
  hcps: HCP[];
  interactions: Interaction[];
  activeHcpId: number | null;
  selectedInteractionId: number | null;
  mode: 'form' | 'chat';
  chat: ChatMessage[];
  status: 'idle' | 'loading' | 'saving' | 'error';
  error: string | null;
};

const initialState: CRMState = {
  hcps: [],
  interactions: [],
  activeHcpId: null,
  selectedInteractionId: null,
  mode: 'form',
  chat: [
    {
      id: nanoid(),
      role: 'agent',
      content: 'Ready to capture the next HCP interaction.',
    },
  ],
  status: 'idle',
  error: null,
};

export const fetchHcps = createAsyncThunk('crm/fetchHcps', crmApi.hcps);

export const fetchInteractions = createAsyncThunk('crm/fetchInteractions', async (hcpId?: number) => {
  return crmApi.interactions(hcpId);
});

export const createInteraction = createAsyncThunk('crm/createInteraction', async (payload: InteractionPayload) => {
  return crmApi.createInteraction(payload);
});

export const editInteraction = createAsyncThunk(
  'crm/editInteraction',
  async ({ interactionId, updates }: { interactionId: number; updates: Partial<InteractionPayload> }) => {
    return crmApi.editInteraction(interactionId, updates);
  },
);

export const sendChat = createAsyncThunk(
  'crm/sendChat',
  async ({ message, hcpId, repId }: { message: string; hcpId: number | null; repId: number }) => {
    const result = await crmApi.chat(message, hcpId, repId);
    return { message, result };
  },
);

const crmSlice = createSlice({
  name: 'crm',
  initialState,
  reducers: {
    setActiveHcp(state, action: PayloadAction<number>) {
      state.activeHcpId = action.payload;
      state.selectedInteractionId = null;
    },
    setMode(state, action: PayloadAction<'form' | 'chat'>) {
      state.mode = action.payload;
    },
    selectInteraction(state, action: PayloadAction<number | null>) {
      state.selectedInteractionId = action.payload;
    },
    addRepChatMessage(state, action: PayloadAction<string>) {
      state.chat.push({ id: nanoid(), role: 'rep', content: action.payload });
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchHcps.pending, (state) => {
        state.status = 'loading';
      })
      .addCase(fetchHcps.fulfilled, (state, action) => {
        state.status = 'idle';
        state.hcps = action.payload;
        if (!state.activeHcpId && action.payload.length) {
          state.activeHcpId = action.payload[0].id;
        }
      })
      .addCase(fetchHcps.rejected, (state, action) => {
        state.status = 'error';
        state.error = action.error.message ?? 'Unable to load HCPs';
      })
      .addCase(fetchInteractions.fulfilled, (state, action) => {
        state.interactions = action.payload;
      })
      .addCase(createInteraction.pending, (state) => {
        state.status = 'saving';
      })
      .addCase(createInteraction.fulfilled, (state, action) => {
        state.status = 'idle';
        state.interactions = [action.payload, ...state.interactions.filter((item) => item.id !== action.payload.id)];
      })
      .addCase(createInteraction.rejected, (state, action) => {
        state.status = 'error';
        state.error = action.error.message ?? 'Unable to save interaction';
      })
      .addCase(editInteraction.fulfilled, (state, action) => {
        state.interactions = state.interactions.map((item) => (item.id === action.payload.id ? action.payload : item));
        state.selectedInteractionId = null;
      })
      .addCase(sendChat.pending, (state, action) => {
        state.chat.push({ id: nanoid(), role: 'rep', content: action.meta.arg.message });
        state.status = 'saving';
      })
      .addCase(sendChat.fulfilled, (state, action) => {
        state.status = 'idle';
        state.chat.push({
          id: nanoid(),
          role: 'agent',
          content: action.payload.result.reply,
          toolActivity: action.payload.result.tool_activity,
        });
      })
      .addCase(sendChat.rejected, (state, action) => {
        state.status = 'error';
        state.chat.push({
          id: nanoid(),
          role: 'agent',
          content: action.error.message ?? 'Unable to reach the CRM agent.',
        });
      });
  },
});

export const { setActiveHcp, setMode, selectInteraction, addRepChatMessage } = crmSlice.actions;
export default crmSlice.reducer;
