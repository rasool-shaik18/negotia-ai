import { useState } from 'react';
import { UserRound, ShieldCheck, Flame, Handshake, Pencil, Check } from 'lucide-react';

const icons = { Aggressive: Flame, Collaborative: Handshake, 'Risk-averse': ShieldCheck };

export default function AgentCard({ agent, index, onPersonalityChange, onNameChange, editable = true }) {
  const Icon = icons[agent.personality] || UserRound;
  const [editingName, setEditingName] = useState(false);
  const [draftName, setDraftName] = useState(agent.name);

  const commitName = () => {
    const cleaned = draftName.trim();
    if (cleaned && onNameChange) {
      onNameChange(agent.id, cleaned);
    } else {
      setDraftName(agent.name);
    }
    setEditingName(false);
  };

  return (
    <article className={`agent-card agent-${agent.color || 'blue'}`}>
      <div className="agent-card-head">
        <div className="agent-identity">
          <div className="agent-avatar"><UserRound size={21} /></div>
          <div>
            {editingName && onNameChange ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <input
                  type="text"
                  value={draftName}
                  autoFocus
                  onChange={(e) => setDraftName(e.target.value)}
                  onBlur={commitName}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') commitName();
                    if (e.key === 'Escape') {
                      setDraftName(agent.name);
                      setEditingName(false);
                    }
                  }}
                  style={{
                    padding: '4px 8px',
                    borderRadius: 8,
                    border: '1px solid #cbd5e1',
                    fontSize: 14,
                    fontWeight: 600,
                    width: 150,
                  }}
                />
                <button
                  type="button"
                  className="icon-button"
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={commitName}
                  title="Save name"
                  style={{ width: 28, height: 28 }}
                >
                  <Check size={14} />
                </button>
              </div>
            ) : (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <h3>{agent.name}</h3>
                {editable && onNameChange && (
                  <button
                    type="button"
                    onClick={() => {
                      setDraftName(agent.name);
                      setEditingName(true);
                    }}
                    title="Rename participant"
                    style={{
                      background: 'none',
                      border: 'none',
                      padding: 2,
                      cursor: 'pointer',
                      color: '#64748b',
                      display: 'inline-flex',
                      alignItems: 'center',
                    }}
                  >
                    <Pencil size={13} />
                  </button>
                )}
              </div>
            )}
            <span>{agent.role}</span>
          </div>
        </div>
        <span className="agent-number">AGENT 0{index + 1}</span>
      </div>
      <div className="agent-detail"><span>GOAL</span><p>{agent.goal}</p></div>
      <div className="agent-detail"><span>CONSTRAINT</span><p>{agent.constraints}</p></div>
      <div className="agent-personality">
        <label>PERSONALITY</label>
        {editable ? (
          <select value={agent.personality} onChange={(e) => onPersonalityChange(agent.id, e.target.value)}>
            <option>Aggressive</option>
            <option>Collaborative</option>
            <option>Risk-averse</option>
          </select>
        ) : (
          <span className="personality-pill"><Icon size={14} />{agent.personality}</span>
        )}
      </div>
    </article>
  );
}