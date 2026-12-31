import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight, ArrowLeft, Sparkles, Play, Eye, Plus, Clock3, CheckCircle2,
  CircleHelp, SlidersHorizontal, Users, MessageSquare, Send, Pause, Square,
  Trophy, TrendingUp, RotateCcw, ChevronRight, WandSparkles, X, Bot, Target,
  ShieldCheck, Lightbulb, Handshake, BarChart3, Flame, History, RefreshCw,
  Download, Mic, MicOff, AlertTriangle
} from 'lucide-react';
import {
  AreaChart, Area, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine
} from 'recharts';
import Sidebar from './components/Sidebar';
import Topbar from './components/Topbar';
import ScenarioCard from './components/ScenarioCard';
import AgentCard from './components/AgentCard';
import { jsPDF } from 'jspdf';
import { scenarios as scenarioTemplates } from './data/scenarios';
import {
  endNegotiation,
  fetchSessionDetail,
  fetchSessions,
  sendHumanMove,
  startNegotiation,
  stepNegotiation,
  transcribeAudio,
} from './api';

const readStore = (key, fallback) => {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
};

const COLOR_POOL = ['blue', 'rose', 'violet', 'amber', 'green'];
const HEX_BY_COLOR = {
  blue: '#4389e8',
  rose: '#e11d48',
  violet: '#7c3aed',
  amber: '#d97706',
  green: '#059669',
};

const money = (n) => `₹${Number(n).toLocaleString('en-IN')}`;

const formatUnitValue = (amount, unit = '') => {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) return '';
  const num = Number(amount);
  const lower = String(unit).toLowerCase();
  if (lower.includes('lpa')) return `₹${num} LPA`;
  if (lower.includes('lakh')) return `₹${num} lakh`;
  if (lower.includes('inr') || num >= 1000) return money(num);
  return `${num}${unit ? ` ${unit}` : ''}`;
};

const mapStatusLabel = (status) => {
  const s = String(status || '').toLowerCase();
  if (s === 'agreement' || s === 'agreement reached') return 'Agreement reached';
  if (s === 'ongoing') return 'In progress';
  return 'No agreement';
};

const parseMediatorGuidance = (text = '') => {
  const cleaned = String(text || '').trim();
  const overcomeMatch = cleaned.match(/HOW TO OVERCOME:\s*(.*)$/i);
  const detectedMatch = cleaned.match(/DEADLOCK DETECTED:\s*(.*?)(?=HOW TO OVERCOME:|$)/i);
  if (detectedMatch || overcomeMatch) {
    return {
      detected: detectedMatch ? detectedMatch[1].trim() : 'Negotiation progress stalled across consecutive rounds.',
      overcome: overcomeMatch ? overcomeMatch[1].trim() : cleaned,
    };
  }
  return {
    detected: 'Offer gap stalled across recent rounds.',
    overcome: cleaned || 'Consider moving toward the midpoint and trading secondary terms to keep talks moving.',
  };
};

const mapBackendHistoryToUi = (history = [], agents = []) => {
  const byId = Object.fromEntries(agents.map((a) => [a.id || a.agent_id, a]));
  return history.map((m, idx) => {
    const isMediator = m.sender_id === 'MEDIATOR';
    const agent = isMediator
      ? { id: 'MEDIATOR', name: 'Deadlock Mediator', role: 'Deadlock Resolution', personality: 'Neutral', color: 'amber' }
      : byId[m.sender_id] || { id: m.sender_id, name: m.sender_id, color: 'blue' };
    return {
      id: `${m.sender_id}-${m.round_number}-${idx}`,
      agent,
      sender_id: m.sender_id,
      text: m.content,
      round: m.round_number,
      decision: m.decision,
      rationale: m.rationale || '',
      offerAmount: m.offer_amount,
      offerTerms: m.offer_terms,
      time: m.timestamp
        ? new Date(m.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        : '',
    };
  });
};

const mapBackendSessionToUi = (data, fallbackAgents = [], fallbackMode = 'Simulation') => {
  const uiAgents = (data.agents || []).map((a, idx) => {
    const match = fallbackAgents.find((fa) => (fa.id || fa.agent_id) === a.agent_id);
    return {
      id: a.agent_id,
      name: a.name,
      role: a.role,
      personality: a.personality,
      constraints: a.constraints,
      color: match?.color || COLOR_POOL[idx % COLOR_POOL.length],
    };
  });
  const agents = uiAgents.length ? uiAgents : fallbackAgents;
  const unit = agents[0]?.constraints?.unit || '';
  return {
    id: data.session_id,
    title: data.scenario_name,
    mode: data.mode || fallbackMode,
    status: mapStatusLabel(data.status),
    rawStatus: data.status,
    rounds: data.rounds_completed ?? data.current_round ?? 1,
    maxRounds: data.max_rounds,
    date: data.created_at || new Date().toISOString(),
    outcomeReason: data.outcome_reason,
    mediatorInterventions: data.mediator_interventions || 0,
<<<<<<< HEAD
    deadlockDetected: !!data.deadlock_detected,
    deadlockRound: data.deadlock_round ?? null,
    deadlockReason: data.deadlock_reason ?? null,
    deadlockResolution: data.deadlock_resolution ?? null,
    tokenUsage: data.token_usage || null,
=======
    concessionMetrics: data.concession_metrics || {},
>>>>>>> feature/deadlock-voice-ui
    unit,
    agents,
    messages: mapBackendHistoryToUi(data.history || [], agents),
    fromBackend: true,
  };
};

const titles = {
  dashboard: ['Dashboard', 'Your negotiation workspace at a glance.'],
  scenarios: ['New negotiation', 'Choose a scenario and set up your participants.'],
  history: ['Past negotiations', 'Review previous practice sessions and simulations.'],
  saved: ['My scenarios', 'Your saved custom negotiation scenarios.'],
  reports: ['Reports', 'Review outcomes and negotiation performance.'],
  settings: ['Settings', 'Manage your workspace and SQLite backend status.'],
  setup: ['Scenario setup', 'Set the ground rules before configuring agents.'],
  config: ['Agent configuration', 'Define how each participant approaches the negotiation.'],
  arena: ['Negotiation arena', 'Watch the live multi-agent conversation unfold.'],
  outcome: ['Negotiation outcome', 'A structured summary of the negotiation session.'],
};

function Welcome({ onStart, onLearn }) {
  return (
    <main className="welcome-page">
      <nav className="welcome-nav">
        <button className="brand" onClick={onStart}>
          <span className="brand-mark"><Handshake size={22} /></span>
          <span>negotia<span className="brand-ai">.ai</span></span>
        </button>
        <div className="welcome-links">
          <a href="#features" onClick={onLearn}>Features</a>
          <a href="#scenarios" onClick={onStart}>Scenarios</a>
          <a href="#how" onClick={onLearn}>How it works</a>
        </div>
        <button className="btn btn-primary btn-small" onClick={onStart}>
          Get started <ArrowRight size={16} />
        </button>
      </nav>
      <section className="welcome-hero">
        <div className="hero-copy">
          <div className="hero-kicker"><span className="pulse-dot" /> GENERATIVE AI · NEGOTIATION PRACTICE</div>
          <h1>Every great deal<br />starts with a <span>conversation.</span></h1>
          <p className="hero-description">
            Explore negotiation strategies, observe intelligent AI agents and practise making better decisions in a safe, repeatable environment.
          </p>
          <div className="hero-actions">
            <button className="btn btn-primary" onClick={onStart}>Enter the arena <ArrowRight size={17} /></button>
            <button className="btn btn-outline" onClick={onLearn}><Eye size={17} /> Explore features</button>
          </div>
          <div className="hero-proof">
            <div className="proof-avatars"><span>B</span><span>V</span><span>M</span></div>
            <div><strong>Multiple perspectives. One table.</strong><small>Simulate · Practise · Learn</small></div>
          </div>
        </div>
        <div className="hero-visual">
          <div className="hero-orbit orbit-one" />
          <div className="hero-orbit orbit-two" />
          <div className="hero-glow" />
          <div className="hero-table">
            <div className="table-center"><Handshake size={38} /><strong>NEGOTIA AI</strong><span>THE NEGOTIATION ARENA</span></div>
            <div className="hero-seat seat-top"><span className="mini-avatar blue">B</span><b>Buyer</b><small>Collaborative</small></div>
            <div className="hero-seat seat-left"><span className="mini-avatar violet">M</span><b>Manager</b><small>Risk-averse</small></div>
            <div className="hero-seat seat-right"><span className="mini-avatar rose">V</span><b>Vendor</b><small>Aggressive</small></div>
          </div>
          <div className="floating-note note-left"><span className="note-dot blue-dot" /> Different goals</div>
          <div className="floating-note note-right"><Sparkles size={14} /> Smarter practice</div>
        </div>
      </section>
      <section className="welcome-features" id="features">
        <div><Bot /><strong>AI participants</strong><span>Distinct roles and strategies</span></div>
        <div><SlidersHorizontal /><strong>Flexible scenarios</strong><span>Pre-built or user-defined</span></div>
        <div><BarChart3 /><strong>Outcome insights</strong><span>Understand every decision</span></div>
      </section>
      <footer className="welcome-footer">
        <span>© 2026 Negotia AI</span>
        <span>Built to make negotiation a skill you can practise.</span>
      </footer>
    </main>
  );
}

function Dashboard({ sessions, backendOnline, onNew, onOpen }) {
  const agreements = sessions.filter((s) => s.status === 'Agreement reached').length;
  const rate = sessions.length ? Math.round((agreements / sessions.length) * 100) : 0;
  return (
    <div className="page-content">
      <section className="welcome-banner">
        <div>
          <span className="eyebrow">YOUR WORKSPACE · {backendOnline ? 'SQLITE + AI LIVE' : 'BACKEND OFFLINE'}</span>
          <h2>Welcome back, Rasool <span className="wave">✦</span></h2>
          <p>Ready to explore a new perspective? Your next negotiation starts here.</p>
        </div>
        <button className="btn btn-primary" onClick={() => onNew()}><Plus size={17} /> New negotiation</button>
        <div className="banner-decoration">✳</div>
      </section>
      <section className="stat-grid">
        <Stat icon={<MessageSquare />} label="Total sessions" value={sessions.length} tone="purple" />
        <Stat icon={<Trophy />} label="Agreements reached" value={agreements} tone="green" />
        <Stat icon={<TrendingUp />} label="Agreement rate" value={`${rate}%`} tone="blue" />
        <Stat
          icon={<Clock3 />}
          label="Avg. rounds"
          value={sessions.length ? (sessions.reduce((a, s) => a + (s.rounds || 0), 0) / sessions.length).toFixed(1) : '—'}
          tone="amber"
        />
      </section>
      <section className="mode-grid">
        <div className="mode-card simulation-mode">
          <div className="mode-icon"><Bot /></div>
          <div>
            <span className="eyebrow">OBSERVE</span>
            <h3>Simulation mode</h3>
            <p>Watch live AI participants negotiate with one another and explore different strategies.</p>
          </div>
          <button className="btn btn-primary" onClick={() => onNew('Simulation (AI vs AI)')}>
            Start simulation <ArrowRight size={16} />
          </button>
        </div>
        <div className="mode-card practice-mode">
          <div className="mode-icon"><Users /></div>
          <div>
            <span className="eyebrow">TAKE PART</span>
            <h3>Practice mode</h3>
            <p>Step into the conversation, make offers by typing or speaking, and practise responding to AI participants.</p>
          </div>
          <button className="btn btn-outline" onClick={() => onNew('Practice (Human vs AI)')}>
            Start practising <ArrowRight size={16} />
          </button>
        </div>
      </section>
      <section className="dashboard-lower">
        <div className="panel recent-panel">
          <div className="panel-heading">
            <div><h3>Recent negotiations</h3><p>{backendOnline ? 'Synced from SQLite (negotia.db)' : 'Local sessions'}</p></div>
            <button className="text-button" onClick={() => onOpen('history')}>View all <ArrowRight size={15} /></button>
          </div>
          {sessions.length ? (
            <div className="table-wrap">
              <table>
                <thead><tr><th>SCENARIO</th><th>MODE</th><th>RESULT</th><th>ROUNDS</th><th></th></tr></thead>
                <tbody>
                  {sessions.slice(0, 5).map((s) => (
                    <tr key={s.id}>
                      <td><strong>{s.title}</strong><small>{new Date(s.date).toLocaleDateString()}</small></td>
                      <td><span className="mode-tag">{s.mode}</span></td>
                      <td><Status status={s.status} /></td>
                      <td>{s.rounds || 0}</td>
                      <td><button className="row-action" onClick={() => onOpen('outcome', s)}><ChevronRight size={17} /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState
              icon={<MessageSquare />}
              title="No negotiations yet"
              text="Your completed sessions will appear here."
              action="Start your first negotiation"
              onClick={() => onNew()}
            />
          )}
        </div>
        <div className="quick-column">
          <div className="panel quick-panel">
            <h3>Quick actions</h3>
            <button onClick={() => onNew()}>
              <span className="quick-icon purple"><Plus /></span>
              <span><b>Create negotiation</b><small>Start from a template or custom idea</small></span>
              <ChevronRight />
            </button>
            <button onClick={() => onOpen('reports')}>
              <span className="quick-icon blue"><BarChart3 /></span>
              <span><b>View reports</b><small>Explore your session outcomes</small></span>
              <ChevronRight />
            </button>
            <button onClick={() => onOpen('saved')}>
              <span className="quick-icon green"><BookmarkIcon /></span>
              <span><b>My scenarios</b><small>Return to saved scenarios</small></span>
              <ChevronRight />
            </button>
          </div>
          <div className="tip-card">
            <Lightbulb size={19} />
            <div><b>Negotiation tip</b><p>Focus on the interests behind an offer, not just the number on the table.</p></div>
          </div>
        </div>
      </section>
    </div>
  );
}

function BookmarkIcon() { return <span className="bookmark-glyph">▤</span>; }
function Stat({ icon, label, value, tone }) {
  return <div className="stat-card"><div className={`stat-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div></div>;
}

function getLiveStance(decision, message = '') {
  const action = String(decision || '').toLowerCase();
  const text = String(message || '').toLowerCase();

  if (action === 'accept') return 'Cooperative';
  if (action === 'walk_away') return 'Aggressive';
  if (action === 'reject') return 'Firm';

  if (
    text.includes('flexible') ||
    text.includes('compromise') ||
    text.includes('willing to meet')
  ) return 'Cooperative';

  if (
    text.includes('final offer') ||
    text.includes('non-negotiable') ||
    text.includes('firm position')
  ) return 'Aggressive';

  if (action === 'counteroffer' || action === 'counter') return 'Negotiating';

  return 'Neutral';
}

function Status({ status }) {
  return <span className={`status-pill ${status === 'Agreement reached' ? 'success' : 'neutral'}`}><i />{status}</span>;
}

function EmptyState({ icon, title, text, action, onClick }) {
  return (
    <div className="empty-state">
      <div className="empty-icon">{icon}</div>
      <strong>{title}</strong>
      <p>{text}</p>
      {action && <button className="btn btn-outline btn-small" onClick={onClick}>{action} <ArrowRight size={14} /></button>}
    </div>
  );
}

function ScenarioSelection({ selected, onSelect, onCustom, onNext }) {
  return (
    <div className="page-content">
      <div className="page-intro">
        <div>
          <span className="eyebrow">STEP 01 · CHOOSE YOUR SETTING</span>
          <h2>What would you like to negotiate?</h2>
          <p>Start with a ready-made scenario or describe a situation of your own.</p>
        </div>
        <div className="step-count">01 <span>/ 03</span></div>
      </div>
      <div className="section-heading">
        <div><h3>Pre-built scenarios</h3><p>Structured situations with ready-to-configure participants.</p></div>
        <span className="subtle-count">{scenarioTemplates.length} TEMPLATES</span>
      </div>
      <div className="scenario-grid">
        {scenarioTemplates.map((s) => (
          <ScenarioCard key={s.id} scenario={s} selected={selected?.id === s.id} onClick={() => onSelect(s)} />
        ))}
      </div>
      <button className="custom-scenario-card" onClick={onCustom}>
        <div className="custom-icon"><WandSparkles /></div>
        <div>
          <span className="eyebrow">MAKE IT YOUR OWN</span>
          <h3>Custom scenario</h3>
          <p>Describe any real-world situation that needs negotiation. We'll prepare a draft participant setup for you to review.</p>
        </div>
        <span className="custom-arrow"><ArrowRight /></span>
      </button>
      <div className="bottom-action">
        <span>{selected ? <><CheckCircle2 size={16} /> Selected: <b>{selected.title}</b></> : 'Select a scenario to continue.'}</span>
        <button className="btn btn-primary" disabled={!selected} onClick={onNext}>Continue to setup <ArrowRight size={16} /></button>
      </div>
    </div>
  );
}

function CustomScenarioModal({ onClose, onCreate }) {
  const [description, setDescription] = useState('');
  const [count, setCount] = useState(3);
  const [error, setError] = useState('');
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-heading">
          <div><span className="eyebrow">CUSTOM SCENARIO BUILDER</span><h2>Describe your negotiation</h2></div>
          <button className="icon-button" onClick={onClose}><X /></button>
        </div>
        <p className="modal-copy">Tell us what the situation is about. We'll build an editable participant setup powered by the AI backend.</p>
        <label className="field-label">SCENARIO DESCRIPTION</label>
        <textarea
          className="textarea"
          rows="5"
          value={description}
          onChange={(e) => { setDescription(e.target.value); setError(''); }}
          placeholder="Example: Two teams are negotiating how to split cloud infrastructure ownership and budget..."
        />
        <div className="field-row">
          <div>
            <label className="field-label">NUMBER OF PARTICIPANTS</label>
            <select className="select-input" value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {[2, 3, 4, 5, 6].map((n) => <option key={n}>{n}</option>)}
            </select>
          </div>
          <div className="field-hint"><Sparkles size={16} /> You can edit the generated roles and personalities in the next step.</div>
        </div>
        {error && <p className="field-error">{error}</p>}
        <div className="modal-actions">
          <button className="btn btn-outline" onClick={onClose}>Cancel</button>
          <button
            className="btn btn-primary"
            onClick={() => description.trim().length < 20
              ? setError('Please provide at least 20 characters so the scenario has enough context.')
              : onCreate(description, count)}
          >
            Create draft scenario <ArrowRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}

function RenameExtraParticipantsModal({ extraAgents, onKeepDefaults, onSaveNames }) {
  const [drafts, setDrafts] = useState(() =>
    Object.fromEntries(extraAgents.map((a) => [a.id, a.name]))
  );

  const labelList = extraAgents.map((a) => a.name).join(', ');

  return (
    <div className="modal-backdrop" onClick={onKeepDefaults}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div className="modal-heading">
          <div>
            <span className="eyebrow">EXTRA PARTICIPANTS</span>
            <h2>Rename {labelList}?</h2>
          </div>
          <button className="icon-button" onClick={onKeepDefaults}><X /></button>
        </div>
        <p className="modal-copy">
          Would you like to give custom names to the additional participant(s), or keep them as {labelList}?
        </p>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginBottom: 20 }}>
          {extraAgents.map((a) => (
            <div key={a.id}>
              <label className="field-label" style={{ display: 'block', marginBottom: 6 }}>
                {a.name.toUpperCase()}
              </label>
              <input
                type="text"
                value={drafts[a.id] ?? a.name}
                onChange={(e) => setDrafts((prev) => ({ ...prev, [a.id]: e.target.value }))}
                placeholder={`Keep as "${a.name}" or type a role/name (e.g., Finance Lead)`}
                style={{
                  width: '100%',
                  padding: '10px 12px',
                  borderRadius: 10,
                  border: '1px solid #dfe3f0',
                  fontSize: 14,
                  boxSizing: 'border-box',
                }}
              />
            </div>
          ))}
        </div>
        <div className="modal-actions">
          <button className="btn btn-outline" onClick={onKeepDefaults}>
            Keep as {extraAgents.length === 1 ? extraAgents[0].name : 'defaults'}
          </button>
          <button className="btn btn-primary" onClick={() => onSaveNames(drafts)}>
            Save names <ArrowRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );
}

function ScenarioSetup({ scenario, setup, setSetup, onBack, onNext }) {
  return (
    <div className="page-content">
      <WizardHeader step={1} title="Set up your negotiation" subtitle="Choose how the session will run before configuring each participant." />
      <div className="setup-layout">
        <div className="panel setup-form">
          <div className="selected-scenario-strip">
            <div className="scenario-mini-icon"><Handshake /></div>
            <div><span className="eyebrow">SELECTED SCENARIO</span><strong>{scenario.title}</strong><small>{scenario.description}</small></div>
            <span className="ready-tag">Ready</span>
          </div>
          <div className="form-grid">
            <div className="form-field">
              <label>NUMBER OF PARTICIPANTS</label>
              <select className="select-input" value={setup.participants} onChange={(e) => setSetup({ ...setup, participants: Number(e.target.value) })}>
                {[2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n} participants</option>)}
              </select>
              <small>Includes AI and human participants.</small>
            </div>
            <div className="form-field">
              <label>NEGOTIATION MODE</label>
              <select className="select-input" value={setup.mode} onChange={(e) => setSetup({ ...setup, mode: e.target.value })}>
                <option>Simulation (AI vs AI)</option>
                <option>Practice (Human vs AI)</option>
              </select>
              <small>Choose whether you observe or participate.</small>
            </div>
            <div className="form-field">
              <label>MAXIMUM ROUNDS</label>
              <select className="select-input" value={setup.rounds} onChange={(e) => setSetup({ ...setup, rounds: Number(e.target.value) })}>
                {[3, 5, 6, 8, 10, 12].map((n) => <option key={n} value={n}>{n} rounds</option>)}
              </select>
              <small>The session ends when agreement, walk-away, or max rounds is reached.</small>
            </div>
            <div className="form-field">
              <label>DIFFICULTY</label>
              <select className="select-input" value={setup.difficulty} onChange={(e) => setSetup({ ...setup, difficulty: e.target.value })}>
                <option>Beginner</option><option>Medium</option><option>Advanced</option>
              </select>
              <small>Passed as strategic context to agents.</small>
            </div>
          </div>
          <div className="form-field full-field">
            <label>ADDITIONAL CONTEXT <span>OPTIONAL</span></label>
            <textarea
              className="textarea"
              rows="3"
              value={setup.context}
              onChange={(e) => setSetup({ ...setup, context: e.target.value })}
              placeholder="Add details that may help participants understand the situation..."
            />
          </div>
          <div className="form-footer">
            <button className="btn btn-outline" onClick={onBack}><ArrowLeft size={16} /> Back</button>
            <button className="btn btn-primary" onClick={onNext}>Configure agents <ArrowRight size={16} /></button>
          </div>
        </div>
        <aside className="setup-aside">
          <div className="panel">
            <span className="eyebrow">SESSION PREVIEW</span>
            <h3>{scenario.title}</h3>
            <div className="preview-line"><Users /><span>{setup.participants} participants</span></div>
            <div className="preview-line"><Bot /><span>{setup.mode}</span></div>
            <div className="preview-line"><Clock3 /><span>Up to {setup.rounds} rounds</span></div>
            <div className="preview-line"><Target /><span>{setup.difficulty} difficulty</span></div>
            <div className="aside-divider" />
            <span className="field-label">NEGOTIATION VARIABLES</span>
            <div className="variable-list">{scenario.variables.map((v) => <span key={v}>{v}</span>)}</div>
          </div>
          <div className="info-note">
            <CircleHelp size={18} />
            <p><b>What happens next?</b><br />You'll review each participant's role, goal, constraints and negotiation personality.</p>
          </div>
        </aside>
      </div>
    </div>
  );
}

function WizardHeader({ step, title, subtitle }) {
  return (
    <div className="wizard-header">
      <div>
        <div className="wizard-steps">
          <span className={step >= 1 ? 'current' : ''}>1 <small>Scenario setup</small></span><i />
          <span className={step >= 2 ? 'current' : ''}>2 <small>Agent configuration</small></span><i />
          <span className={step >= 3 ? 'current' : ''}>3 <small>Review & start</small></span>
        </div>
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      <div className="step-count">0{step} <span>/ 03</span></div>
    </div>
  );
}

function AgentConfiguration({ agents, setAgents, setup, scenario, onBack, onStart }) {
  const changePersonality = (id, personality) =>
    setAgents((prev) => prev.map((a) => (a.id === id ? { ...a, personality } : a)));
  const changeName = (id, name) =>
    setAgents((prev) => prev.map((a) => (a.id === id ? { ...a, name } : a)));

  const [humanAgent, setHumanAgent] = useState(agents[0]?.id || 'buyer');

  useEffect(() => {
    if (agents.length && !agents.some((a) => a.id === humanAgent)) {
      setHumanAgent(agents[0].id);
    }
  }, [agents, humanAgent]);

  return (
    <div className="page-content">
      <WizardHeader step={2} title="Meet your participants" subtitle="Review each role, rename participants if needed, and choose their negotiation personality." />
      <div className="config-summary">
        <div><span className="eyebrow">SCENARIO</span><strong>{scenario.title}</strong></div>
        <div><span className="eyebrow">SESSION</span><strong>{setup.mode} · {setup.participants} participants</strong></div>
        <div><span className="eyebrow">MAXIMUM ROUNDS</span><strong>{setup.rounds}</strong></div>
      </div>
      {setup.mode.startsWith('Practice') && (
        <div className="practice-banner">
          <Users size={18} />
          <div>
            <b>Choose your role</b>
            <p>In Practice Mode, you control one participant while AI plays the remaining participants.</p>
          </div>
          <select value={humanAgent} onChange={(e) => setHumanAgent(e.target.value)}>
            {agents.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
        </div>
      )}
      <div className="section-heading">
        <div><h3>Participant configuration</h3><p>Roles and constraints are pre-filled from the scenario. Names and personalities can be changed.</p></div>
        <span className="subtle-count">{agents.length} PARTICIPANTS</span>
      </div>
      <div className="agent-grid">
        {agents.map((a, i) => (
          <AgentCard
            key={a.id}
            agent={a}
            index={i}
            onPersonalityChange={changePersonality}
            onNameChange={changeName}
          />
        ))}
      </div>
      <div className="personality-guide">
        <div><Flame /><b>Aggressive</b><span>Firm positions, smaller concessions</span></div>
        <div><Handshake /><b>Collaborative</b><span>Flexible, seeks mutual value</span></div>
        <div><ShieldCheck /><b>Risk-averse</b><span>Cautious, evaluates uncertainty</span></div>
      </div>
      <div className="bottom-action">
        <button className="btn btn-outline" onClick={onBack}><ArrowLeft size={16} /> Back to setup</button>
        <button className="btn btn-primary" onClick={() => onStart(humanAgent)}>Start live negotiation <ArrowRight size={16} /></button>
      </div>
    </div>
  );
}

function NegotiationArena({ scenario, agents, setup, humanAgentId, onFinish, onSaveSession }) {
  const isPractice = setup.mode.startsWith('Practice');
  const [backendData, setBackendData] = useState(null);
  const [input, setInput] = useState('');
  const [paused, setPaused] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState('');
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [micNotice, setMicNotice] = useState('');

  const startedRef = useRef(false);
  const mountedRef = useRef(true);
  const savedCompletionRef = useRef(false);
  const messagesEndRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const mediaStreamRef = useRef(null);
  const audioChunksRef = useRef([]);
  const cancelRecordingRef = useRef(false);
  const baseInputRef = useRef('');

  const sessionId = backendData?.session_id;
  const status = backendData?.status || 'ongoing';
  const finished = status !== 'ongoing';
  const round = backendData?.current_round || 1;
  const activeIndex = backendData?.current_agent_index ?? 0;
  const activeAgent = agents[activeIndex] || agents[0];
  const isHumanTurn = isPractice && !finished && activeAgent?.id === humanAgentId;
  const canUseComposer = isPractice && isHumanTurn && !finished && !thinking && !transcribing;

  const uiSession = useMemo(() => {
    if (!backendData) return null;
    return mapBackendSessionToUi(backendData, agents, isPractice ? 'Practice' : 'Simulation');
  }, [backendData, agents, isPractice]);

  const messages = uiSession?.messages || [];

  const latestDeadlock = useMemo(() => {
    const mediatorMsg = [...messages].reverse().find((m) => m.sender_id === 'MEDIATOR');
    if (!mediatorMsg) return null;
    return {
      ...mediatorMsg,
      ...parseMediatorGuidance(mediatorMsg.text),
    };
  }, [messages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [messages.length]);

  const releaseMicStream = () => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
  };

  const stopVoiceInput = (cancel = false) => {
    cancelRecordingRef.current = cancel;
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      try {
        mediaRecorderRef.current.stop();
      } catch {
        releaseMicStream();
      }
    } else {
      releaseMicStream();
    }
    setListening(false);
  };

  useEffect(() => {
    if (!isHumanTurn && listening) {
      stopVoiceInput(true);
    }
  }, [isHumanTurn, listening]);

  useEffect(() => {
    return () => stopVoiceInput(true);
  }, []);

  const blobToBase64 = (blob) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => {
        const result = String(reader.result || '');
        const idx = result.indexOf(',');
        resolve(idx >= 0 ? result.slice(idx + 1) : result);
      };
      reader.onerror = () => reject(new Error('Could not read recorded audio.'));
      reader.readAsDataURL(blob);
    });

  const toggleVoiceInput = async () => {
    setMicNotice('');

    if (listening) {
      stopVoiceInput(false);
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setMicNotice('Microphone recording is not supported in this browser.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      mediaStreamRef.current = stream;
      audioChunksRef.current = [];
      cancelRecordingRef.current = false;
      baseInputRef.current = input.trim();

      const preferredTypes = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
        'audio/mp4',
      ];
      const chosenMime = preferredTypes.find((t) => MediaRecorder.isTypeSupported(t)) || '';
      const recorder = chosenMime
        ? new MediaRecorder(stream, { mimeType: chosenMime })
        : new MediaRecorder(stream);

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        releaseMicStream();
        mediaRecorderRef.current = null;

        if (cancelRecordingRef.current || !mountedRef.current) return;

        const mime = recorder.mimeType || chosenMime || 'audio/webm';
        const blob = new Blob(audioChunksRef.current, { type: mime });
        audioChunksRef.current = [];

        if (blob.size < 400) {
          setMicNotice('Recording was too short. Click the mic, speak clearly, then click again.');
          return;
        }

        setTranscribing(true);
        try {
          const base64Audio = await blobToBase64(blob);
          const transcript = await transcribeAudio(base64Audio, mime);
          if (mountedRef.current) {
            if (transcript.trim()) {
              const combined = [baseInputRef.current, transcript.trim()].filter(Boolean).join(' ');
              setInput(combined);
              setMicNotice('');
            } else {
              setMicNotice('Could not hear speech clearly. Try again.');
            }
          }
        } catch (err) {
          if (mountedRef.current) {
            setMicNotice(err.message || 'Voice transcription failed.');
          }
        } finally {
          if (mountedRef.current) setTranscribing(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setListening(true);
    } catch (err) {
      releaseMicStream();
      setListening(false);
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        setMicNotice('Microphone permission blocked. Allow mic access in your browser address bar.');
      } else {
        setMicNotice('Could not access microphone. Check your laptop mic settings.');
      }
    }
  };

  // 1. Initialize live session on the FastAPI backend
  useEffect(() => {
    mountedRef.current = true;
    if (!startedRef.current) {
      startedRef.current = true;
      setThinking(true);
      setError('');
      const payload = {
        scenario_id: scenario.id,
        scenario_name: scenario.title,
        max_rounds: setup.rounds,
        mode: isPractice ? 'Practice' : 'Simulation',
        context: [setup.context, `Difficulty level: ${setup.difficulty}`].filter(Boolean).join(' | '),
        agents: agents.map((a) => ({
          agent_id: a.id,
          name: a.name,
          role: a.role,
          goals: a.goal ? [a.goal] : [],
          personality: a.personality,
          color: a.color,
        })),
      };
      startNegotiation(payload)
        .then((data) => {
          if (mountedRef.current) setBackendData(data);
        })
        .catch((err) => {
          if (mountedRef.current) {
            setError(`Cannot connect to FastAPI backend at http://127.0.0.1:8000 (${err.message}). Make sure Uvicorn is running.`);
          }
        })
        .finally(() => {
          if (mountedRef.current) setThinking(false);
        });
    }
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // 2. Run one AI turn
  const runNextAiStep = async () => {
    if (!sessionId || finished || thinking) return;
    setThinking(true);
    setError('');
    try {
      const updated = await stepNegotiation(sessionId);
      if (mountedRef.current) setBackendData(updated);
    } catch (err) {
      if (mountedRef.current) {
        setError(err.message);
        setPaused(true);
      }
    } finally {
      if (mountedRef.current) setThinking(false);
    }
  };

  // 3. Auto-advance AI turns smoothly
  useEffect(() => {
    if (!sessionId || finished || paused || thinking || isHumanTurn || error) return;
    const timer = setTimeout(() => {
      runNextAiStep();
    }, 750);
    return () => clearTimeout(timer);
  }, [sessionId, finished, paused, thinking, isHumanTurn, messages.length, error]);

  // 4. Sync completed session into Dashboard/History once finished
  useEffect(() => {
    if (finished && uiSession && !savedCompletionRef.current) {
      savedCompletionRef.current = true;
      onSaveSession(uiSession);
    }
  }, [finished, uiSession]);

  const handleHumanSubmit = async (customAction = null, customMessage = null) => {
    stopVoiceInput(true);
    const text = (customMessage ?? input).trim();
    if (!sessionId || !text || thinking || finished) return;
    setThinking(true);
    setError('');
    setMicNotice('');
    setInput('');
    try {
      const updated = await sendHumanMove(sessionId, {
        sender_id: humanAgentId,
        message: text,
        action: customAction,
      });
      if (mountedRef.current) setBackendData(updated);
    } catch (err) {
      if (mountedRef.current) setError(err.message);
    } finally {
      if (mountedRef.current) setThinking(false);
    }
  };

  const handleFinish = async (desiredStatus = 'agreement') => {
    stopVoiceInput(true);
    if (finished && uiSession) {
      onFinish(uiSession);
      return;
    }
    if (!sessionId) return;
    setPaused(true);
    try {
      const ended = await endNegotiation(sessionId, desiredStatus);
      const mapped = mapBackendSessionToUi(ended, agents, isPractice ? 'Practice' : 'Simulation');
      onSaveSession(mapped);
      onFinish(mapped);
    } catch (err) {
      setError(err.message);
    }
  };

  const deadlockOvercome = Boolean(latestDeadlock && status === 'agreement');

  return (
    <div className="page-content arena-page">
      <div className="arena-heading">
        <div>
          <span className="eyebrow">LIVE SESSION</span>
          <h2>
            Negotiation arena{' '}
            <span className="live-tag"><i /> {isPractice ? 'PRACTICE' : 'SIMULATION'} MODE</span>
          </h2>
          <p>{scenario.title} · {agents.length} participants</p>
        </div>
        <div className="round-counter">
          <span>ROUND</span>
          <strong>{round} <small>/ {setup.rounds}</small></strong>
        </div>
      </div>

      {error && (
        <div className="info-note" style={{ borderColor: '#fca5a5', background: '#fef2f2', color: '#991b1b', marginBottom: 16 }}>
          <p style={{ margin: 0, flex: 1 }}><b>Backend error:</b> {error}</p>
          {sessionId && !finished && (
            <button
              className="btn btn-outline btn-small"
              onClick={() => { setError(''); setPaused(false); }}
            >
              <RefreshCw size={14} /> Retry turn
            </button>
          )}
        </div>
      )}

      {latestDeadlock && (
        <div
          style={{
            marginBottom: 16,
            padding: '14px 18px',
            borderRadius: 14,
            border: deadlockOvercome ? '1px solid #86efac' : '1px solid #fcd34d',
            background: deadlockOvercome
              ? 'linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%)'
              : 'linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)',
            color: deadlockOvercome ? '#166534' : '#92400e',
            display: 'flex',
            alignItems: 'flex-start',
            gap: 14,
            boxShadow: '0 4px 14px rgba(15, 23, 42, 0.05)',
          }}
        >
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              background: deadlockOvercome ? '#dcfce7' : '#fde68a',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
              marginTop: 2,
            }}
          >
            {deadlockOvercome ? <CheckCircle2 size={20} /> : <AlertTriangle size={20} />}
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 4 }}>
              <strong style={{ fontSize: 14, letterSpacing: '0.02em' }}>
                {deadlockOvercome
                  ? 'DEADLOCK OVERCOME — AGREEMENT REACHED'
                  : 'DEADLOCK DETECTED — NEGOTIATION CONTINUING'}
              </strong>
              {latestDeadlock.offerAmount != null && (
                <span
                  style={{
                    fontSize: 12,
                    fontWeight: 600,
                    padding: '2px 9px',
                    borderRadius: 999,
                    background: deadlockOvercome ? '#bbf7d0' : '#fde68a',
                  }}
                >
                  Suggested Midpoint: {formatUnitValue(latestDeadlock.offerAmount, uiSession?.unit)}
                </span>
              )}
            </div>
            <p style={{ margin: '0 0 4px', fontSize: 13, lineHeight: 1.5 }}>
              <b>Stalemate:</b> {latestDeadlock.detected}
            </p>
            <p style={{ margin: 0, fontSize: 13, lineHeight: 1.5 }}>
              <b>How to overcome:</b> {latestDeadlock.overcome}
            </p>
          </div>
        </div>
      )}

      <div className="arena-layout">
        <section className="arena-main">
          <div className="table-stage">
            <div className="stage-topline">
              <span><span className="live-pulse" /> {finished ? mapStatusLabel(status).toUpperCase() : 'LIVE NEGOTIATION'}</span>
              <span>
                {finished
                  ? (backendData?.outcome_reason || 'Session finished')
                  : paused
                    ? 'PAUSED'
                    : thinking
                      ? `${activeAgent?.name || 'Agent'} is reasoning...`
                      : isHumanTurn
                        ? 'YOUR TURN'
                        : 'AI IN PROGRESS'}
              </span>
            </div>
            <div className="table-scene">
              <div className="table-outer-ring" />
              <div className="negotiation-table">
                <div className="table-logo">
                  <Handshake size={30} />
                  <b>NEGOTIA AI</b>
                </div>
              </div>
              {agents.map((a, i) => {
                const positions = ['seat-top', 'seat-left', 'seat-right', 'seat-bottom', 'seat-upper-left', 'seat-upper-right'];
                const latest = [...messages].reverse().find((m) => m.sender_id === a.id);
                const isSpeaking = !finished && activeIndex === i;
                return (
                  <div
                    key={a.id}
                    className={`table-participant ${positions[i] || positions[i % 6]} ${isSpeaking ? 'speaking' : ''}`}
                  >
                    <div className={`minimal-avatar ${a.color || 'blue'}`}>
                      {a.name.split(' ').map((w) => w[0]).join('').slice(0, 2)}
                    </div>
                    <div className="participant-label">
                      <b>{a.name}{isPractice && a.id === humanAgentId ? ' (You)' : ''}</b>
                      <small>Live stance: {getLiveStance(latest?.decision, latest?.text)}</small>
                    </div>
                    {latest && (
                      <div className="speech-bubble">
                        <span>{latest.text.length > 105 ? `${latest.text.slice(0, 102)}…` : latest.text}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
            <div className="stage-footer">
              <span>
                <span className="turn-indicator" />{' '}
                {finished
                  ? backendData?.outcome_reason || 'Negotiation complete'
                  : paused
                    ? 'Session paused'
                    : thinking
                      ? `Waiting for ${activeAgent?.name}…`
                      : isHumanTurn
                        ? `Your turn as ${activeAgent?.name} — type or speak your response`
                        : `${activeAgent?.name || 'Next participant'} is next`}
              </span>
              <span>{messages.length} messages exchanged</span>
            </div>
          </div>

          <div className="arena-controls">
            {!finished ? (
              <>
                <button className="btn btn-outline btn-small" onClick={() => setPaused(!paused)}>
                  {paused ? <Play size={15} /> : <Pause size={15} />} {paused ? 'Resume' : 'Pause'}
                </button>
                <button className="btn btn-danger-outline btn-small" onClick={() => handleFinish('breakdown')}>
                  <Square size={14} /> End negotiation
                </button>
                <button className="btn btn-primary btn-small" onClick={() => handleFinish('agreement')}>
                  <CheckCircle2 size={15} /> Mark agreement
                </button>
              </>
            ) : (
              <button className="btn btn-primary btn-small" onClick={() => onFinish(uiSession)}>
                <BarChart3 size={15} /> View outcome report <ArrowRight size={15} />
              </button>
            )}
          </div>
        </section>

        <aside className="conversation-panel">
          <div className="conversation-header">
            <div><h3>Conversation</h3><p>Live transcript</p></div>
            <span className="chat-count">{messages.length}</span>
          </div>
          <div className="conversation-messages">
            {messages.length === 0 && (
              <div className="chat-message">
                <div className="chat-body">
                  <p style={{ opacity: 0.7 }}>{thinking ? 'Starting negotiation session…' : 'Waiting for opening offer…'}</p>
                </div>
              </div>
            )}
            {messages.map((m) => {
              const isMediator = m.sender_id === 'MEDIATOR';
              const guidance = isMediator ? parseMediatorGuidance(m.text) : null;
              return (
                <div
                  className="chat-message"
                  key={m.id}
                  style={
                    isMediator
                      ? {
                          background: '#fffbeb',
                          border: '1px solid #fcd34d',
                          borderRadius: 12,
                          padding: '10px 12px',
                        }
                      : undefined
                  }
                >
                  <div className={`chat-avatar ${m.agent?.color || 'blue'}`}>
                    {isMediator ? '!' : (m.agent?.name?.slice(0, 1) || '?')}
                  </div>
                  <div className="chat-body">
                    <div className="chat-meta">
                      <b style={isMediator ? { color: '#b45309' } : undefined}>
                        {m.agent?.name || 'Participant'}
                      </b>
                      <time>
                        R{m.round} · {isMediator ? 'DEADLOCK DETECTED' : String(m.decision || 'move').toUpperCase()}
                        {m.offerAmount != null ? ` (${formatUnitValue(m.offerAmount, uiSession?.unit)})` : ''}
                      </time>
                    </div>
                    {isMediator && guidance ? (
                      <div style={{ fontSize: 13, lineHeight: 1.5, color: '#78350f' }}>
                        <p style={{ margin: '0 0 6px' }}><b>Deadlock Detected:</b> {guidance.detected}</p>
                        <p style={{ margin: 0 }}><b>How to Overcome:</b> {guidance.overcome}</p>
                      </div>
                    ) : (
                      <p>{m.text}</p>
                    )}
                    {m.rationale && (
                      <details className="decision-explanation">
                        <summary>View decision explanation</summary>
                        <p>{m.rationale}</p>
                      </details>
                    )}
                  </div>
                </div>
              );
            })}
            <div ref={messagesEndRef} />
          </div>

          {isPractice && isHumanTurn && !finished && (
            <div style={{ display: 'flex', gap: 8, padding: '8px 14px 0', flexWrap: 'wrap' }}>
              <button
                className="btn btn-outline btn-small"
                disabled={thinking}
                onClick={() => handleHumanSubmit('accept', 'I accept the latest proposal.')}
              >
                <CheckCircle2 size={14} /> Accept latest
              </button>
              <button
                className="btn btn-danger-outline btn-small"
                disabled={thinking}
                onClick={() => handleHumanSubmit('walk_away', 'This exceeds my limits. I have to walk away.')}
              >
                <Square size={13} /> Walk away
              </button>
            </div>
          )}

          {(listening || transcribing || micNotice) && (
            <div
              style={{
                padding: '6px 14px 0',
                fontSize: 12,
                color: listening ? '#dc2626' : transcribing ? '#4f46e5' : '#b45309',
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                fontWeight: 500,
              }}
            >
              {listening ? (
                <>
                  <span
                    style={{
                      width: 8,
                      height: 8,
                      borderRadius: '50%',
                      background: '#dc2626',
                      display: 'inline-block',
                    }}
                  />
                  Recording… click the mic again when finished speaking
                </>
              ) : transcribing ? (
                'Transcribing your voice…'
              ) : (
                micNotice
              )}
            </div>
          )}

          <div className="chat-composer">
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={!canUseComposer}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleHumanSubmit();
                }
              }}
              placeholder={
                isPractice
                  ? listening
                    ? 'Recording… click mic to stop'
                    : transcribing
                      ? 'Transcribing…'
                      : 'Your response'
                  : 'Simulation in progress…'
              }
              rows="2"
            />
            {isPractice && (
              <button
                type="button"
                onClick={toggleVoiceInput}
                disabled={!canUseComposer && !listening}
                title={listening ? 'Stop recording & transcribe' : 'Speak your response'}
                aria-label={listening ? 'Stop recording & transcribe' : 'Speak your response'}
                style={{
                  width: 42,
                  height: 42,
                  borderRadius: 12,
                  border: listening ? '1px solid #ef4444' : '1px solid #dfe3f0',
                  background: listening ? '#fee2e2' : '#ffffff',
                  color: listening ? '#dc2626' : '#475569',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  cursor: (canUseComposer || listening) ? 'pointer' : 'not-allowed',
                  opacity: (canUseComposer || listening) ? 1 : 0.45,
                  flexShrink: 0,
                  transition: 'all 0.15s ease',
                }}
              >
                {listening ? <MicOff size={17} /> : <Mic size={17} />}
              </button>
            )}
            <button
              className="send-button"
              onClick={() => handleHumanSubmit()}
              disabled={!canUseComposer || !input.trim()}
            >
              <Send size={17} />
            </button>
          </div>
        </aside>
      </div>

      <div className="arena-metrics">
        <div><span>PARTICIPANTS</span><b>{agents.length}</b></div>
        <div><span>ROUNDS</span><b>{round} / {setup.rounds}</b></div>
        <div><span>STATUS</span><b className="text-green">{mapStatusLabel(status)}</b></div>
        <div><span>MEDIATOR HINTS</span><b>{backendData?.mediator_interventions || 0}</b></div>
      </div>
    </div>
  );
}

function OfferChartTooltip({ active, payload, label, unit }) {
  if (!active || !payload?.length) return null;
  const values = payload
    .map((entry) => Number(entry.value))
    .filter((v) => !Number.isNaN(v));
  const spread = values.length >= 2 ? Math.max(...values) - Math.min(...values) : null;

  return (
    <div
      style={{
        background: '#0f172a',
        color: '#f8fafc',
        borderRadius: 12,
        padding: '10px 14px',
        boxShadow: '0 12px 28px rgba(15, 23, 42, 0.25)',
        border: '1px solid rgba(148, 163, 184, 0.2)',
        minWidth: 180,
      }}
    >
      <div style={{ fontSize: 11, fontWeight: 700, color: '#94a3b8', letterSpacing: '0.06em', marginBottom: 8 }}>
        {String(label).replace(/^R/, 'ROUND ')}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {payload.map((entry) => (
          <div
            key={entry.dataKey}
            style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, fontSize: 13 }}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7, color: '#e2e8f0' }}>
              <span
                style={{
                  width: 9,
                  height: 9,
                  borderRadius: '50%',
                  background: entry.color,
                  display: 'inline-block',
                }}
              />
              {entry.name}
            </span>
            <strong style={{ color: '#ffffff' }}>{formatUnitValue(entry.value, unit)}</strong>
          </div>
        ))}
      </div>
      {spread !== null && (
        <div
          style={{
            marginTop: 8,
            paddingTop: 7,
            borderTop: '1px solid rgba(148, 163, 184, 0.2)',
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: 12,
            color: '#cbd5e1',
          }}
        >
          <span>Offer gap</span>
          <b style={{ color: spread === 0 ? '#34d399' : '#fbbf24' }}>
            {formatUnitValue(spread, unit)}
          </b>
        </div>
      )}
    </div>
  );
}

function OutcomeReport({ session, onNew, onDashboard }) {
  const [tab, setTab] = useState('Overview');
  const agents = session?.agents || [];
  const messages = session?.messages || [];
  const unit = session?.unit || '';

  const {
    chartData,
    activeChartAgents,
    finalOffer,
    mediatorMidpoint,
    yDomain,
    totalConcessions,
    perAgentSummary,
  } = useMemo(() => {
    const byRound = new Map();
    const agentOfferHistory = {};
    let lastNumeric = null;
    let lastMediatorOffer = null;

    messages.forEach((m) => {
      if (m.sender_id === 'MEDIATOR' && m.offerAmount !== null && m.offerAmount !== undefined) {
        lastMediatorOffer = Number(m.offerAmount);
        return;
      }
      if (m.offerAmount !== null && m.offerAmount !== undefined) {
        const val = Number(m.offerAmount);
        lastNumeric = val;
        const rKey = `R${m.round || 1}`;
        if (!byRound.has(rKey)) byRound.set(rKey, { round: rKey });
        byRound.get(rKey)[m.sender_id] = val;
        if (!agentOfferHistory[m.sender_id]) agentOfferHistory[m.sender_id] = [];
        agentOfferHistory[m.sender_id].push(val);
      }
    });

    const chartRows = Array.from(byRound.values());
    const chartAgents = agents.filter((a) => agentOfferHistory[a.id]?.length);
    const concessionMetrics = session?.concessionMetrics || {};
    const totalCons = Object.values(concessionMetrics).reduce((acc, arr) => acc + (arr?.length || 0), 0);

    const allNumbers = [];
    chartRows.forEach((row) => {
      chartAgents.forEach((a) => {
        if (typeof row[a.id] === 'number') allNumbers.push(row[a.id]);
      });
    });
    if (lastMediatorOffer !== null) allNumbers.push(lastMediatorOffer);

    let computedDomain = ['auto', 'auto'];
    if (allNumbers.length) {
      const minVal = Math.min(...allNumbers);
      const maxVal = Math.max(...allNumbers);
      const span = maxVal - minVal || Math.max(Math.abs(maxVal) * 0.2, 1);
      const pad = span * 0.2;
      const lower = Math.max(0, minVal - pad);
      const upper = maxVal + pad;
      computedDomain = [
        maxVal >= 1000 ? Math.floor(lower / 1000) * 1000 : Number(lower.toFixed(1)),
        maxVal >= 1000 ? Math.ceil(upper / 1000) * 1000 : Number(upper.toFixed(1)),
      ];
    }

    const summaries = agents.map((a) => {
      const offers = agentOfferHistory[a.id] || [];
      const first = offers[0];
      const last = offers[offers.length - 1];
      const delta = first !== undefined && last !== undefined ? last - first : 0;
      const concessions = concessionMetrics[a.id] || [];
      return {
        agent: a,
        first,
        last,
        delta,
        concessionCount: concessions.length,
        turns: messages.filter((m) => m.sender_id === a.id).length,
      };
    });

    return {
      chartData: chartRows,
      activeChartAgents: chartAgents,
      finalOffer: lastNumeric,
      mediatorMidpoint: lastMediatorOffer,
      yDomain: computedDomain,
      totalConcessions: totalCons,
      perAgentSummary: summaries,
    };
  }, [messages, agents, session?.concessionMetrics]);

  const formatYAxisTick = (v) => {
    const num = Number(v);
    if (Number.isNaN(num)) return String(v);
    const lower = String(unit).toLowerCase();
    if (lower.includes('lpa')) return `₹${num}L`;
    if (lower.includes('lakh')) return `₹${num}L`;
    if (Math.abs(num) >= 1000) return `₹${(num / 1000).toFixed(num % 1000 === 0 ? 0 : 1)}k`;
    return `${num}`;
  };

  const downloadPdf = () => {
    const doc = new jsPDF({ unit: 'mm', format: 'a4' });
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 15;
    let y = 20;

    const addText = (value, bold = false, size = 10) => {
      doc.setFont('helvetica', bold ? 'bold' : 'normal');
      doc.setFontSize(size);

      const lines = doc.splitTextToSize(
        String(value ?? '-'),
        pageWidth - margin * 2
      );

      lines.forEach((line) => {
        if (y > pageHeight - 18) {
          doc.addPage();
          y = 20;
        }
        doc.text(line, margin, y);
        y += 6;
      });
    };

    const addSection = (heading) => {
      y += 5;
      addText(heading, true, 13);
      y += 2;
    };

    const pdfValue = (value) =>
      value !== undefined && value !== null
        ? `${Number(value).toLocaleString('en-IN')} ${unit}`
        : 'Not available';

    doc.setFillColor(35, 55, 95);
    doc.rect(0, 0, pageWidth, 35, 'F');
    doc.setTextColor(255, 255, 255);
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(20);
    doc.text('NEGOTIA AI', margin, 15);
    doc.setFontSize(12);
    doc.text('NEGOTIATION OUTCOME REPORT', margin, 25);

    doc.setTextColor(35, 35, 35);
    y = 45;

    addText(`Scenario: ${session?.title || 'Negotiation'}`, true, 12);
    addText(`Session ID: ${session?.id || 'N/A'}`);
    addText(`Mode: ${session?.mode || 'Simulation'}`);
    addText(`Status: ${session?.status || 'Completed'}`);
    addText(`Report date: ${new Date().toLocaleDateString('en-IN')}`);

    addSection('1. NEGOTIATION SUMMARY');
    addText(`Rounds completed: ${session?.rounds || 1}`);
    addText(`Participants: ${agents.length}`);
    addText(`Total messages: ${messages.length}`);
    addText(`Concessions tracked: ${totalConcessions}`);
    addText(`Mediator interventions: ${session?.mediatorInterventions || 0}`);

    addSection('2. NEGOTIATION OUTCOME');
    addText(`Final / latest offer: ${finalOffer !== null ? pdfValue(finalOffer) : 'No numeric offer recorded'}`);
    addText(`Outcome: ${session?.status || 'Not available'}`);
    addText(`Outcome details: ${session?.outcomeReason || 'No additional details recorded.'}`);

<<<<<<< HEAD
    addSection('DEADLOCK DETECTION SUMMARY');
    if (session?.deadlockDetected) {
      addText(`Deadlock Detected: Yes`);
      addText(`Detected Round: ${session?.deadlockRound ?? 'N/A'}`);
      addText(`Detection Reason: ${session?.deadlockReason || 'N/A'}`);
      addText(`Mediator Intervention: ${session?.mediatorInterventions > 0 ? 'Yes' : 'No'}`);
      addText(`Resolution Suggestion: ${session?.deadlockResolution != null ? session.deadlockResolution : 'N/A'}`);
    } else {
      addText('No Deadlock Detected During This Negotiation.');
    }

    // Offer movement
=======
>>>>>>> feature/deadlock-voice-ui
    addSection('3. OFFER MOVEMENT');
    if (chartData.length) {
      chartData.forEach((round) => {
        const offers = activeChartAgents
          .filter((agent) => round[agent.id] !== undefined)
          .map((agent) => `${agent.name}: ${pdfValue(round[agent.id])}`)
          .join(' | ');

        addText(`${round.round}: ${offers || 'No offers recorded'}`);
      });
    } else {
      addText('No numeric offers were recorded.');
    }

    addSection('4. PARTICIPANT PERFORMANCE');
    perAgentSummary.forEach(({ agent, first, last, delta, turns, concessionCount }) => {
      addText(agent.name, true);
      addText(`Role: ${agent.role || 'N/A'}`);
      addText(`Personality: ${agent.personality || 'N/A'}`);
      addText(`Turns: ${turns}`);
      addText(`Concessions: ${concessionCount}`);
      addText(`Initial offer: ${pdfValue(first)}`);
      addText(`Latest offer: ${pdfValue(last)}`);
      addText(`Offer change: ${first !== undefined ? pdfValue(delta) : 'N/A'}`);
      y += 3;
    });

    addSection('5. CONVERSATION TRANSCRIPT');
    messages.forEach((message) => {
      const sender = message.agent?.name || message.sender_id || 'Unknown';
      const decision = String(message.decision || 'move').toUpperCase();
      const offer = message.offerAmount != null
        ? ` | Offer: ${pdfValue(message.offerAmount)}`
        : '';

      addText(`${sender} | ${decision}${offer}`, true);
      addText(message.text || 'No message text');
      addText(`Round: ${message.round || 1} | Time: ${message.time || 'N/A'}`);
      y += 3;
    });

    const filename = `NegotiaAI_Report_${String(session?.id || 'session').replace(/[^a-z0-9_-]/gi, '_')}.pdf`;
    doc.save(filename);
  };

  return (
    <div className="page-content report-page">
      <div className="report-heading">
        <div>
          <span className="eyebrow">SESSION SUMMARY · {session?.id || 'SESSION'}</span>
          <h2>Negotiation outcome</h2>
          <p>{session?.title || 'Negotiation'} · {session?.mode || 'Simulation'} mode</p>
        </div>
        <Status status={session?.status || 'Agreement reached'} />
      </div>

      <div className="report-tabs">
        {['Overview', 'Concession analysis', 'Agent performance', 'Transcript'].map((t) => (
          <button className={tab === t ? 'active' : ''} onClick={() => setTab(t)} key={t}>{t}</button>
        ))}
      </div>

      {tab === 'Overview' && (
        <>
          <div className="agreement-banner">
            <div className="agreement-icon"><Trophy /></div>
            <div>
              <span>{session?.status === 'Agreement reached' ? 'AGREEMENT REACHED' : 'NEGOTIATION CLOSED'}</span>
              <h3>{session?.status || 'Negotiation completed'}</h3>
              <p>{session?.outcomeReason || 'Session recorded in SQLite (negotia.db).'}</p>
            </div>
            <div className="agreement-value">
              <small>{finalOffer !== null ? 'FINAL / LATEST OFFER' : 'MESSAGES'}</small>
              <strong>{finalOffer !== null ? formatUnitValue(finalOffer, unit) : messages.length}</strong>
            </div>
          </div>

          <div className="report-stat-grid">
            <Stat icon={<Clock3 />} label="Rounds completed" value={session?.rounds || 1} tone="purple" />
            <Stat icon={<Users />} label="Participants" value={agents.length || 3} tone="blue" />
            <Stat icon={<Handshake />} label="Concessions tracked" value={totalConcessions} tone="green" />
            <Stat icon={<Target />} label="Mediator interventions" value={session?.mediatorInterventions || 0} tone="amber" />
          </div>

<<<<<<< HEAD
          <TokenUsage tokenUsage={session?.tokenUsage} />

          <div className="panel" style={{padding:'14px 18px',maxWidth:'460px'}}>
            <h3 style={{font:'800 14px Manrope',margin:'0 0 8px'}}>Deadlock detection summary</h3>
            {session?.deadlockDetected ? (
              <div style={{display:'grid',gap:'6px',fontSize:'11px',color:'#666b84'}}>
                <div style={{display:'flex',alignItems:'center',gap:'8px'}}>
                  <span style={{width:'7px',height:'7px',borderRadius:'50%',background:'#df6e8d'}}></span>
                  <strong style={{color:'#30324d'}}>Deadlock Status: Detected</strong>
                </div>
                {session?.deadlockRound != null && <div><strong style={{color:'#30324d'}}>Detection Round:</strong> {session.deadlockRound}</div>}
                <div><strong style={{color:'#30324d'}}>Mediator Interventions:</strong> {session?.mediatorInterventions || 0}</div>
                {session?.deadlockResolution != null && <div><strong style={{color:'#30324d'}}>Resolution Suggestion:</strong> {session.deadlockResolution}</div>}
              </div>
            ) : (
              <div style={{display:'flex',alignItems:'center',gap:'8px',fontSize:'11px',color:'#239b75'}}>
                <span style={{width:'7px',height:'7px',borderRadius:'50%',background:'#239b75'}}></span>
                <strong>Deadlock Status: Not Detected</strong>
              </div>
            )}
          </div>

=======
>>>>>>> feature/deadlock-voice-ui
          <div className="report-grid">
            <div className="panel chart-panel">
              <div className="panel-heading" style={{ alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
                <div>
                  <h3>Offer convergence & movement</h3>
                  <p>Round-by-round trajectory{mediatorMidpoint !== null ? ' with mediator compromise midpoint' : ''}</p>
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {activeChartAgents.map((a) => (
                    <span
                      key={a.id}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 6,
                        padding: '4px 10px',
                        borderRadius: 999,
                        background: '#f8fafc',
                        border: '1px solid #e2e8f0',
                        fontSize: 12,
                        fontWeight: 600,
                        color: '#334155',
                      }}
                    >
                      <i
                        style={{
                          background: HEX_BY_COLOR[a.color] || '#4389e8',
                          display: 'inline-block',
                          width: 8,
                          height: 8,
                          borderRadius: '50%',
                        }}
                      />
                      {a.name}
                    </span>
                  ))}
                  {mediatorMidpoint !== null && (
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 6,
                        padding: '4px 10px',
                        borderRadius: 999,
                        background: '#fffbeb',
                        border: '1px dashed #f59e0b',
                        fontSize: 12,
                        fontWeight: 600,
                        color: '#b45309',
                      }}
                    >
                      Mediator: {formatUnitValue(mediatorMidpoint, unit)}
                    </span>
                  )}
                </div>
              </div>
              <div className="chart-wrap" style={{ height: 300, paddingTop: 8 }}>
                {chartData.length ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={chartData} margin={{ top: 16, right: 20, left: 6, bottom: 8 }}>
                      <defs>
                        {activeChartAgents.map((a) => {
                          const color = HEX_BY_COLOR[a.color] || '#4389e8';
                          return (
                            <linearGradient key={a.id} id={`grad-${a.id}`} x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor={color} stopOpacity={0.22} />
                              <stop offset="100%" stopColor={color} stopOpacity={0.01} />
                            </linearGradient>
                          );
                        })}
                      </defs>
                      <CartesianGrid strokeDasharray="4 4" vertical={false} stroke="#e2e8f0" />
                      <XAxis
                        dataKey="round"
                        axisLine={{ stroke: '#e2e8f0' }}
                        tickLine={false}
                        tick={{ fill: '#64748b', fontSize: 12, fontWeight: 600 }}
                        dy={8}
                      />
                      <YAxis
                        domain={yDomain}
                        axisLine={false}
                        tickLine={false}
                        width={60}
                        tick={{ fill: '#64748b', fontSize: 12, fontWeight: 500 }}
                        tickFormatter={formatYAxisTick}
                      />
                      <Tooltip content={<OfferChartTooltip unit={unit} />} />
                      {mediatorMidpoint !== null && (
                        <ReferenceLine
                          y={mediatorMidpoint}
                          stroke="#f59e0b"
                          strokeWidth={2}
                          strokeDasharray="6 4"
                          label={{
                            value: `Mediator ${formatUnitValue(mediatorMidpoint, unit)}`,
                            position: 'insideTopRight',
                            fill: '#b45309',
                            fontSize: 11,
                            fontWeight: 700,
                          }}
                        />
                      )}
                      {activeChartAgents.map((a) => {
                        const color = HEX_BY_COLOR[a.color] || '#4389e8';
                        return (
                          <Area
                            key={a.id}
                            type="monotone"
                            dataKey={a.id}
                            name={a.name}
                            stroke={color}
                            strokeWidth={3}
                            fill={`url(#grad-${a.id})`}
                            dot={{ r: 5, fill: color, stroke: '#ffffff', strokeWidth: 2 }}
                            activeDot={{ r: 7, fill: color, stroke: '#ffffff', strokeWidth: 2.5 }}
                            connectNulls
                          />
                        );
                      })}
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState icon={<BarChart3 />} title="No numeric offers plotted" text="Offers with numeric amounts appear here across rounds." />
                )}
              </div>
            </div>
            <div className="panel takeaway-panel">
              <h3>Session highlights</h3>
              <ul>
                <li><CheckCircle2 /> Outcome: {session?.outcomeReason || session?.status}</li>
                <li><CheckCircle2 /> {messages.length} total messages exchanged across {session?.rounds || 1} round(s).</li>
                <li><CheckCircle2 /> {totalConcessions} numeric concession step(s) recorded by the Orchestrator.</li>
                {session?.mediatorInterventions > 0 && (
                  <li>
                    <Lightbulb /> Deadlock detected and mediated {session.mediatorInterventions} time(s)
                    {session?.status === 'Agreement reached' ? ' — successfully overcome.' : '.'}
                  </li>
                )}
                <li><Lightbulb /> Full transcript and metrics are persisted in SQLite (`negotia.db`).</li>
              </ul>
            </div>
          </div>
        </>
      )}

      {tab === 'Concession analysis' && (
        <div className="panel detail-panel">
          <h3>Concession analysis</h3>
          <p className="panel-subtitle">Observed movement from each participant's first to latest numeric offer.</p>
          {perAgentSummary.map(({ agent, first, last, delta }) => (
            <div className="concession-row" key={agent.id}>
              <div>
                <b>{agent.name}</b>
                <small>
                  {first !== undefined
                    ? `Initial ${formatUnitValue(first, unit)} → Final ${formatUnitValue(last, unit)}`
                    : 'Accepted / responded without submitting a new numeric offer'}
                </small>
              </div>
              <strong className={delta >= 0 ? 'text-blue' : 'text-purple'}>
                {first !== undefined ? `${delta >= 0 ? '+' : '−'}${formatUnitValue(Math.abs(delta), unit)}` : '—'}
              </strong>
            </div>
          ))}
        </div>
      )}

      {tab === 'Agent performance' && (
        <div className="panel detail-panel">
          <h3>Participant breakdown</h3>
          {perAgentSummary.map(({ agent, turns, concessionCount }) => (
            <div className="performance-row" key={agent.id}>
              <div className={`chat-avatar ${agent.color || 'blue'}`}>{agent.name[0]}</div>
              <div className="performance-info">
                <b>{agent.name}</b>
                <small>{agent.role} · {agent.personality} · {turns} turn(s) · {concessionCount} concession(s)</small>
                <div className="progress-track"><i style={{ width: `${Math.min(100, Math.max(25, turns * 28))}%` }} /></div>
              </div>
              <strong>{turns} turns</strong>
            </div>
          ))}
        </div>
      )}

      {tab === 'Transcript' && (
        <div className="panel detail-panel">
          <h3>Conversation transcript</h3>
          {messages.map((m) => (
            <div className="transcript-row" key={m.id}>
              <b>{m.agent?.name || m.sender_id}</b>
              <span>
                [{String(m.decision || 'move').toUpperCase()}
                {m.offerAmount != null ? ` · ${formatUnitValue(m.offerAmount, unit)}` : ''}] {m.text}
              </span>
              <small>R{m.round} · {m.time}</small>
            </div>
          ))}
        </div>
      )}

      <div className="report-actions">
        <button className="btn btn-outline" onClick={onDashboard}>
          <ArrowLeft size={16} /> Back to dashboard
        </button>
        <button className="btn btn-primary" onClick={downloadPdf}>
          <Download size={16} /> Download PDF
        </button>
        <button className="btn btn-primary" onClick={onNew}>
          <RotateCcw size={16} /> New negotiation
        </button>
      </div>
    </div>
  );
}

function SimpleListPage({ page, sessions, backendOnline, onNew, onOpen, onRefresh }) {
  const filtered = page === 'history' || page === 'reports' ? sessions : [];
  const title =
    page === 'history' ? 'Your past negotiations'
      : page === 'reports' ? 'Your outcome reports'
        : page === 'saved' ? 'Saved scenarios'
          : 'Workspace settings';

  if (page === 'settings') {
    return (
      <div className="page-content">
        <div className="page-intro">
          <div><span className="eyebrow">PREFERENCES</span><h2>Settings</h2><p>Backend connection and persistence details.</p></div>
        </div>
        <div className="panel settings-panel">
          <div><b>Backend API</b><p>http://127.0.0.1:8000 · {backendOnline ? 'Connected' : 'Offline'}</p></div>
          <div><b>Database</b><p>SQLite (`negotia.db`) with LocalStorage fallback</p></div>
          <div style={{ display: 'flex', gap: 10 }}>
            <button className="btn btn-outline" onClick={onRefresh}><RefreshCw size={15} /> Re-sync SQLite</button>
            <button
              className="btn btn-danger-outline"
              onClick={() => {
                if (confirm('Clear cached local browser sessions? (SQLite records remain safe)')) {
                  localStorage.removeItem('negotia_sessions');
                  location.reload();
                }
              }}
            >
              Clear local cache
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page-content">
      <div className="page-intro">
        <div>
          <span className="eyebrow">WORKSPACE LIBRARY</span>
          <h2>{title}</h2>
          <p>{page === 'saved' ? 'Custom scenarios you create will be available here.' : 'Open any session to inspect its full transcript and charts.'}</p>
        </div>
        {page === 'saved' && <button className="btn btn-primary" onClick={() => onNew()}><Plus size={16} /> Create scenario</button>}
      </div>
      {page === 'saved' ? (
        <EmptyState
          icon={<BookmarkIcon />}
          title="No saved scenarios yet"
          text="Create a custom scenario to start building your personal library."
          action="Create custom scenario"
          onClick={() => onNew()}
        />
      ) : filtered.length ? (
        <div className="panel recent-panel">
          <div className="table-wrap">
            <table>
              <thead><tr><th>SCENARIO</th><th>MODE</th><th>DATE</th><th>RESULT</th><th></th></tr></thead>
              <tbody>
                {filtered.map((s) => (
                  <tr key={s.id}>
                    <td><strong>{s.title}</strong><small>{s.messageCount ?? s.messages?.length ?? 0} messages</small></td>
                    <td>{s.mode}</td>
                    <td>{new Date(s.date).toLocaleDateString()}</td>
                    <td><Status status={s.status} /></td>
                    <td><button className="row-action" onClick={() => onOpen('outcome', s)}><ChevronRight size={17} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <EmptyState
          icon={page === 'reports' ? <BarChart3 /> : <History />}
          title={page === 'reports' ? 'No reports yet' : 'No past negotiations'}
          text="Complete a live negotiation and your session will appear here."
          action="Start a negotiation"
          onClick={() => onNew()}
        />
      )}
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState('welcome');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sessions, setSessions] = useState(() => readStore('negotia_sessions', []));
  const [backendOnline, setBackendOnline] = useState(false);
  const [selected, setSelected] = useState(null);
  const [agents, setAgents] = useState([]);
  const [humanAgentId, setHumanAgentId] = useState('buyer');
  const [setup, setSetup] = useState({ participants: 3, mode: 'Simulation (AI vs AI)', rounds: 6, difficulty: 'Medium', context: '' });
  const [lastSession, setLastSession] = useState(null);
  const [customOpen, setCustomOpen] = useState(false);
  const [extraPromptAgents, setExtraPromptAgents] = useState([]);
  const [preferredMode, setPreferredMode] = useState('Simulation (AI vs AI)');
  const [arenaRunId, setArenaRunId] = useState(0);

  const syncFromBackend = async () => {
    try {
      const res = await fetchSessions();
      const rows = (res.sessions || []).map((r) => ({
        id: r.session_id,
        title: r.scenario_name,
        mode: r.mode || 'Simulation',
        status: mapStatusLabel(r.status),
        rounds: r.rounds_completed,
        maxRounds: r.max_rounds,
        date: r.created_at,
        outcomeReason: r.outcome_reason,
        mediatorInterventions: r.mediator_interventions,
        deadlockDetected: !!r.deadlock_detected,
        deadlockRound: r.deadlock_round ?? null,
        deadlockReason: r.deadlock_reason ?? null,
        deadlockResolution: r.deadlock_resolution ?? null,
        messageCount: r.message_count,
        fromBackend: true,
      }));
      setBackendOnline(true);
      setSessions(rows);
    } catch {
      setBackendOnline(false);
    }
  };

  useEffect(() => {
    syncFromBackend();
  }, []);

  useEffect(() => {
    localStorage.setItem('negotia_sessions', JSON.stringify(sessions));
  }, [sessions]);

  const activeTitle = titles[page] || titles.dashboard;

  const navigate = async (p, session) => {
    if (p === 'outcome' && session) {
      if (session.fromBackend && !session.messages?.length) {
        try {
          const detail = await fetchSessionDetail(session.id);
          setLastSession(mapBackendSessionToUi(detail, [], session.mode));
        } catch {
          setLastSession(session);
        }
      } else {
        setLastSession(session);
      }
    }
    if (['dashboard', 'history', 'reports'].includes(p)) {
      syncFromBackend();
    }
    setPage(p);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const beginScenario = (scenario) => {
    setSelected(scenario);
    setAgents(scenario.agents.map((a) => ({ ...a })));
    setSetup({ participants: scenario.defaultParticipants, mode: preferredMode, rounds: 6, difficulty: 'Medium', context: '' });
    setPage('setup');
  };

  const createCustom = (description, count) => {
    const names = ['Initiator', 'Counterparty', 'Mediator', 'Advisor', 'Stakeholder', 'Observer'];
    const colors = ['blue', 'rose', 'violet', 'amber', 'green', 'blue'];
    const custom = {
      id: `custom-${Date.now()}`,
      title: 'Custom negotiation',
      short: description.slice(0, 100),
      description,
      category: 'Custom',
      icon: 'handshake',
      duration: 'Flexible',
      defaultParticipants: count,
      variables: ['Primary objective', 'Resources or budget', 'Timeline', 'Additional terms'],
      agents: Array.from({ length: count }, (_, i) => ({
        id: `custom-agent-${i}`,
        name: names[i] || `Participant ${i + 1}`,
        role: i === 0 ? 'Initiating party' : i === 1 ? 'Counterparty' : i === 2 ? 'Mediator / facilitator' : 'Stakeholder',
        goal: i === 0 ? description : 'Review the proposal and negotiate terms that meet your interests.',
        constraints: 'Value scale: 75–110 points',
        personality: i === 0 ? 'Collaborative' : 'Risk-averse',
        color: colors[i],
        initialOffer: 0,
      })),
    };
    setCustomOpen(false);
    beginScenario(custom);
  };

  const handleSaveExtraNames = (drafts) => {
    setAgents((prev) =>
      prev.map((a) => {
        if (drafts[a.id] === undefined) return a;
        const cleaned = drafts[a.id].trim();
        return { ...a, name: cleaned || a.name };
      })
    );
    setExtraPromptAgents([]);
  };

  const startArena = (chosenHumanId) => {
    setHumanAgentId(chosenHumanId || agents[0]?.id || 'buyer');
    setArenaRunId((n) => n + 1);
    setPage('arena');
  };

  const saveSession = (s) => {
    setSessions((prev) => [s, ...prev.filter((x) => x.id !== s.id)]);
    setLastSession(s);
    syncFromBackend();
  };

  const pageComponent = () => {
    if (page === 'dashboard') {
      return (
        <Dashboard
          sessions={sessions}
          backendOnline={backendOnline}
          onNew={(mode) => {
            if (typeof mode === 'string') setPreferredMode(mode);
            setPage('scenarios');
          }}
          onOpen={navigate}
        />
      );
    }
    if (page === 'scenarios') {
      return (
        <ScenarioSelection
          selected={selected}
          onSelect={setSelected}
          onCustom={() => setCustomOpen(true)}
          onNext={() => {
            if (selected) {
              setAgents(selected.agents.map((a) => ({ ...a })));
              setSetup({ participants: selected.defaultParticipants, mode: preferredMode, rounds: 6, difficulty: 'Medium', context: '' });
              setPage('setup');
            }
          }}
        />
      );
    }
    if (page === 'setup') {
      return (
        <ScenarioSetup
          scenario={selected || scenarioTemplates[0]}
          setup={setup}
          setSetup={setSetup}
          onBack={() => setPage('scenarios')}
          onNext={() => {
            const base = (selected || scenarioTemplates[0]).agents.map((a) => ({ ...a }));
            const count = setup.participants;
            const expanded = Array.from({ length: count }, (_, i) =>
              base[i] || {
                id: `extra-${i}`,
                name: `Participant ${i + 1}`,
                role: 'Additional stakeholder',
                goal: 'Represent your interests and negotiate acceptable terms.',
                constraints: 'Scenario bounds',
                personality: 'Collaborative',
                color: COLOR_POOL[i % COLOR_POOL.length],
                initialOffer: 0,
              }
            );
            setAgents(expanded);
            const extras = expanded.filter((a) => a.id.startsWith('extra-'));
            setExtraPromptAgents(extras);
            setPage('config');
          }}
        />
      );
    }
    if (page === 'config') {
      return (
        <AgentConfiguration
          agents={agents}
          setAgents={setAgents}
          setup={setup}
          scenario={selected || scenarioTemplates[0]}
          onBack={() => setPage('setup')}
          onStart={startArena}
        />
      );
    }
    if (page === 'arena') {
      return (
        <NegotiationArena
          key={`arena-${arenaRunId}`}
          scenario={selected || scenarioTemplates[0]}
          agents={agents.length ? agents : (selected || scenarioTemplates[0]).agents}
          setup={setup}
          humanAgentId={humanAgentId}
          onFinish={(s) => navigate('outcome', s)}
          onSaveSession={saveSession}
        />
      );
    }
    if (page === 'outcome') {
      return <OutcomeReport session={lastSession} onNew={() => setPage('scenarios')} onDashboard={() => navigate('dashboard')} />;
    }
    if (['history', 'reports', 'saved', 'settings'].includes(page)) {
      return (
        <SimpleListPage
          page={page}
          sessions={sessions}
          backendOnline={backendOnline}
          onNew={() => setPage('scenarios')}
          onOpen={navigate}
          onRefresh={syncFromBackend}
        />
      );
    }
    return <Dashboard sessions={sessions} backendOnline={backendOnline} onNew={() => setPage('scenarios')} onOpen={navigate} />;
  };

  if (page === 'welcome') {
    return (
      <>
        <Welcome onStart={() => navigate('dashboard')} onLearn={() => document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' })} />
        {customOpen && <CustomScenarioModal onClose={() => setCustomOpen(false)} onCreate={createCustom} />}
      </>
    );
  }

  return (
    <div className="app-shell">
      <Sidebar page={page} onNavigate={navigate} open={mobileOpen} onClose={() => setMobileOpen(false)} />
      <main className="main-area">
        <Topbar title={activeTitle[0]} subtitle={activeTitle[1]} onMenu={() => setMobileOpen(true)} />
        {pageComponent()}
        <footer className="app-footer">
          <span>© 2026 Negotia AI</span>
          <span>{backendOnline ? 'SQLite connected' : 'Start FastAPI backend on port 8000'}</span>
        </footer>
      </main>
      {customOpen && <CustomScenarioModal onClose={() => setCustomOpen(false)} onCreate={createCustom} />}
      {extraPromptAgents.length > 0 && (
        <RenameExtraParticipantsModal
          extraAgents={extraPromptAgents}
          onKeepDefaults={() => setExtraPromptAgents([])}
          onSaveNames={handleSaveExtraNames}
        />
      )}
    </div>
  );
}