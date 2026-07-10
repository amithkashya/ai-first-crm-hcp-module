import { FormEvent, useEffect, useMemo, useState } from 'react';
import { Bot, CalendarClock, Check, Edit3, FileText, MessageSquareText, Save, Send, ShieldCheck, UserRound } from 'lucide-react';
import { useDispatch, useSelector } from 'react-redux';

import {
  createInteraction,
  editInteraction,
  fetchHcps,
  fetchInteractions,
  selectInteraction,
  sendChat,
  setActiveHcp,
  setMode,
} from './features/crmSlice';
import type { AppDispatch, RootState } from './store';
import type { Interaction, InteractionPayload } from './types';

const REP_ID = 101;
const PRODUCTS = ['Cardiomet XR', 'RespiraClear', 'OncoRelief', 'NeuroCalm'];
const TOPICS = ['Efficacy', 'Safety', 'Access', 'Dosing', 'Samples'];

type FormState = {
  interaction_type: string;
  occurred_at: string;
  duration_minutes: string;
  raw_notes: string;
  products: string[];
  topics: string[];
  sentiment: string;
  follow_up_date: string;
  follow_up_owner: string;
  sample_product: string;
  sample_quantity: string;
};

const initialForm = (): FormState => ({
  interaction_type: 'In-person call',
  occurred_at: new Date().toISOString().slice(0, 16),
  duration_minutes: '20',
  raw_notes: '',
  products: ['Cardiomet XR'],
  topics: ['Efficacy'],
  sentiment: 'Neutral',
  follow_up_date: '',
  follow_up_owner: 'Field Rep',
  sample_product: '',
  sample_quantity: '',
});

function App() {
  const dispatch = useDispatch<AppDispatch>();
  const { hcps, interactions, activeHcpId, selectedInteractionId, mode, chat, status, error } = useSelector(
    (state: RootState) => state.crm,
  );
  const [form, setForm] = useState<FormState>(initialForm);
  const [chatDraft, setChatDraft] = useState('');
  const [editNotes, setEditNotes] = useState('');
  const [editFollowUpDate, setEditFollowUpDate] = useState('');

  const activeHcp = useMemo(() => hcps.find((hcp) => hcp.id === activeHcpId) ?? null, [hcps, activeHcpId]);
  const selectedInteraction = useMemo(
    () => interactions.find((interaction) => interaction.id === selectedInteractionId) ?? null,
    [interactions, selectedInteractionId],
  );

  useEffect(() => {
    dispatch(fetchHcps());
  }, [dispatch]);

  useEffect(() => {
    if (activeHcpId) {
      dispatch(fetchInteractions(activeHcpId));
    }
  }, [activeHcpId, dispatch]);

  useEffect(() => {
    if (selectedInteraction) {
      setEditNotes(selectedInteraction.raw_notes);
      setEditFollowUpDate(selectedInteraction.follow_up_date ?? '');
    }
  }, [selectedInteraction]);

  const updateField = (key: keyof FormState, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
  };

  const toggleListValue = (key: 'products' | 'topics', value: string) => {
    setForm((current) => ({
      ...current,
      [key]: current[key].includes(value) ? current[key].filter((item) => item !== value) : [...current[key], value],
    }));
  };

  const payloadFromForm = (): InteractionPayload => ({
    hcp_id: activeHcpId!,
    rep_id: REP_ID,
    interaction_type: form.interaction_type,
    occurred_at: new Date(form.occurred_at).toISOString(),
    duration_minutes: form.duration_minutes ? Number(form.duration_minutes) : null,
    raw_notes: form.raw_notes,
    products: form.products,
    topics: form.topics,
    samples_provided:
      form.sample_product && form.sample_quantity
        ? [{ product: form.sample_product, quantity: Number(form.sample_quantity) }]
        : [],
    sentiment: form.sentiment,
    follow_up_date: form.follow_up_date || null,
    follow_up_owner: form.follow_up_owner || null,
    source: 'form',
  });

  const submitForm = async (event: FormEvent) => {
    event.preventDefault();
    if (!activeHcpId || !form.raw_notes.trim()) return;
    await dispatch(createInteraction(payloadFromForm())).unwrap();
    setForm(initialForm());
  };

  const submitChat = async (event: FormEvent) => {
    event.preventDefault();
    const message = chatDraft.trim();
    if (!message) return;
    setChatDraft('');
    await dispatch(sendChat({ message, hcpId: activeHcpId, repId: REP_ID }));
    if (activeHcpId) {
      dispatch(fetchInteractions(activeHcpId));
    }
  };

  const submitEdit = async (event: FormEvent) => {
    event.preventDefault();
    if (!selectedInteraction) return;
    await dispatch(
      editInteraction({
        interactionId: selectedInteraction.id,
        updates: {
          raw_notes: editNotes,
          follow_up_date: editFollowUpDate || null,
        },
      }),
    ).unwrap();
  };

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div>
            <strong>HCP CRM</strong>
            <span>Field workspace</span>
          </div>
        </div>

        <label className="field-label" htmlFor="hcp-select">
          Active HCP
        </label>
        <select
          id="hcp-select"
          value={activeHcpId ?? ''}
          onChange={(event) => dispatch(setActiveHcp(Number(event.target.value)))}
        >
          {hcps.map((hcp) => (
            <option key={hcp.id} value={hcp.id}>
              {hcp.name}
            </option>
          ))}
        </select>

        {activeHcp && (
          <section className="profile-panel" aria-label="HCP profile">
            <div className="profile-header">
              <UserRound size={20} />
              <div>
                <h1>{activeHcp.name}</h1>
                <p>{activeHcp.specialty}</p>
              </div>
            </div>
            <dl>
              <div>
                <dt>Institution</dt>
                <dd>{activeHcp.institution}</dd>
              </div>
              <div>
                <dt>Segment</dt>
                <dd>{activeHcp.segment}</dd>
              </div>
              <div>
                <dt>Channel</dt>
                <dd>{activeHcp.preferred_channel}</dd>
              </div>
              <div>
                <dt>Consent</dt>
                <dd>{activeHcp.consent_status}</dd>
              </div>
            </dl>
          </section>
        )}
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">HCP Module</p>
            <h2>Log Interaction</h2>
          </div>
          <div className="status-pill">
            <ShieldCheck size={16} />
            LangGraph + Groq
          </div>
        </header>

        <div className="mode-tabs" role="tablist" aria-label="Logging mode">
          <button className={mode === 'form' ? 'active' : ''} onClick={() => dispatch(setMode('form'))}>
            <FileText size={17} />
            Structured
          </button>
          <button className={mode === 'chat' ? 'active' : ''} onClick={() => dispatch(setMode('chat'))}>
            <MessageSquareText size={17} />
            Chat
          </button>
        </div>

        {mode === 'form' ? (
          <form className="log-form" onSubmit={submitForm}>
            <div className="form-grid">
              <label>
                Interaction type
                <select value={form.interaction_type} onChange={(event) => updateField('interaction_type', event.target.value)}>
                  <option>In-person call</option>
                  <option>Phone call</option>
                  <option>Email</option>
                  <option>Conference meeting</option>
                  <option>Sample drop</option>
                </select>
              </label>
              <label>
                Date and time
                <input
                  type="datetime-local"
                  value={form.occurred_at}
                  onChange={(event) => updateField('occurred_at', event.target.value)}
                />
              </label>
              <label>
                Duration
                <input
                  type="number"
                  min="0"
                  value={form.duration_minutes}
                  onChange={(event) => updateField('duration_minutes', event.target.value)}
                />
              </label>
              <label>
                Sentiment
                <select value={form.sentiment} onChange={(event) => updateField('sentiment', event.target.value)}>
                  <option>Positive</option>
                  <option>Neutral</option>
                  <option>Concerned</option>
                  <option>Not interested</option>
                </select>
              </label>
            </div>

            <fieldset>
              <legend>Products discussed</legend>
              <div className="chip-row">
                {PRODUCTS.map((product) => (
                  <button
                    key={product}
                    type="button"
                    className={form.products.includes(product) ? 'chip selected' : 'chip'}
                    onClick={() => toggleListValue('products', product)}
                  >
                    {product}
                  </button>
                ))}
              </div>
            </fieldset>

            <fieldset>
              <legend>Discussion topics</legend>
              <div className="chip-row">
                {TOPICS.map((topic) => (
                  <button
                    key={topic}
                    type="button"
                    className={form.topics.includes(topic) ? 'chip selected' : 'chip'}
                    onClick={() => toggleListValue('topics', topic)}
                  >
                    {topic}
                  </button>
                ))}
              </div>
            </fieldset>

            <div className="form-grid">
              <label>
                Sample product
                <select value={form.sample_product} onChange={(event) => updateField('sample_product', event.target.value)}>
                  <option value="">None</option>
                  {PRODUCTS.map((product) => (
                    <option key={product}>{product}</option>
                  ))}
                </select>
              </label>
              <label>
                Sample quantity
                <input
                  type="number"
                  min="0"
                  value={form.sample_quantity}
                  onChange={(event) => updateField('sample_quantity', event.target.value)}
                />
              </label>
              <label>
                Follow-up date
                <input type="date" value={form.follow_up_date} onChange={(event) => updateField('follow_up_date', event.target.value)} />
              </label>
              <label>
                Owner
                <input value={form.follow_up_owner} onChange={(event) => updateField('follow_up_owner', event.target.value)} />
              </label>
            </div>

            <label>
              Interaction notes
              <textarea
                rows={8}
                value={form.raw_notes}
                onChange={(event) => updateField('raw_notes', event.target.value)}
                placeholder="Dr. Mehta discussed efficacy data, raised an access concern, and asked for an approved dosing summary..."
              />
            </label>

            <div className="action-row">
              {error && <span className="error-text">{error}</span>}
              <button type="submit" className="primary-button" disabled={status === 'saving' || !activeHcpId}>
                <Save size={17} />
                Save log
              </button>
            </div>
          </form>
        ) : (
          <section className="chat-panel">
            <div className="chat-stream">
              {chat.map((message) => (
                <article key={message.id} className={`chat-message ${message.role}`}>
                  <div className="chat-icon">{message.role === 'agent' ? <Bot size={16} /> : <UserRound size={16} />}</div>
                  <p>{message.content}</p>
                  {message.toolActivity?.length ? <span>Tools: {message.toolActivity.join(', ')}</span> : null}
                </article>
              ))}
            </div>
            <form className="chat-composer" onSubmit={submitChat}>
              <input
                value={chatDraft}
                onChange={(event) => setChatDraft(event.target.value)}
                placeholder="Log that today I met Dr. Mehta for 20 minutes..."
              />
              <button type="submit" className="icon-button" aria-label="Send message">
                <Send size={18} />
              </button>
            </form>
          </section>
        )}
      </section>

      <aside className="activity-panel">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Recent</p>
            <h2>Interactions</h2>
          </div>
          <CalendarClock size={20} />
        </div>

        <div className="interaction-list">
          {interactions.map((interaction) => (
            <InteractionCard
              key={interaction.id}
              interaction={interaction}
              onEdit={() => dispatch(selectInteraction(interaction.id))}
            />
          ))}
          {!interactions.length && <p className="empty-state">No interactions logged for this HCP.</p>}
        </div>

        {selectedInteraction && (
          <form className="edit-panel" onSubmit={submitEdit}>
            <div className="panel-heading compact">
              <h3>Edit interaction #{selectedInteraction.id}</h3>
              <button type="button" className="icon-button ghost" aria-label="Close edit" onClick={() => dispatch(selectInteraction(null))}>
                <Check size={17} />
              </button>
            </div>
            <label>
              Notes
              <textarea rows={5} value={editNotes} onChange={(event) => setEditNotes(event.target.value)} />
            </label>
            <label>
              Follow-up date
              <input type="date" value={editFollowUpDate} onChange={(event) => setEditFollowUpDate(event.target.value)} />
            </label>
            <button type="submit" className="primary-button">
              <Save size={17} />
              Update
            </button>
          </form>
        )}
      </aside>
    </main>
  );
}

function InteractionCard({ interaction, onEdit }: { interaction: Interaction; onEdit: () => void }) {
  return (
    <article className="interaction-card">
      <div className="interaction-topline">
        <span>{interaction.interaction_type}</span>
        <button type="button" className="icon-button ghost" aria-label={`Edit interaction ${interaction.id}`} onClick={onEdit}>
          <Edit3 size={16} />
        </button>
      </div>
      <time>{new Date(interaction.occurred_at).toLocaleString()}</time>
      <p>{interaction.summary}</p>
      <div className="tag-row">
        {interaction.products.slice(0, 2).map((product) => (
          <span key={product}>{product}</span>
        ))}
        <span>{interaction.sentiment}</span>
      </div>
      {interaction.compliance_flags.length ? <strong className="flag">{interaction.compliance_flags[0]}</strong> : null}
      {interaction.next_best_action ? <small>{interaction.next_best_action}</small> : null}
    </article>
  );
}

export default App;
