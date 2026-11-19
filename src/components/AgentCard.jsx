import { UserRound, ShieldCheck, Flame, Handshake, Pencil } from 'lucide-react';
const icons = { Aggressive: Flame, Collaborative: Handshake, 'Risk-averse': ShieldCheck };
export default function AgentCard({ agent, index, onPersonalityChange, editable = true }) {
  const Icon = icons[agent.personality] || UserRound;
  return <article className={`agent-card agent-${agent.color || 'blue'}`}>
    <div className="agent-card-head"><div className="agent-identity"><div className="agent-avatar"><UserRound size={21}/></div><div><h3>{agent.name}</h3><span>{agent.role}</span></div></div><span className="agent-number">AGENT 0{index + 1}</span></div>
    <div className="agent-detail"><span>GOAL</span><p>{agent.goal}</p></div>
    <div className="agent-detail"><span>CONSTRAINT</span><p>{agent.constraints}</p></div>
    <div className="agent-personality"><label>PERSONALITY</label>{editable ? <select value={agent.personality} onChange={e => onPersonalityChange(agent.id, e.target.value)}><option>Aggressive</option><option>Collaborative</option><option>Risk-averse</option></select> : <span className="personality-pill"><Icon size={14}/>{agent.personality}</span>}</div>
  </article>;
}
