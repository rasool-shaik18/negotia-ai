import { ShoppingCart, BriefcaseBusiness, ChartNoAxesCombined, ArrowUpRight, Users, Clock3, Sparkles } from 'lucide-react';
const icons = { 'shopping-cart': ShoppingCart, 'briefcase-business': BriefcaseBusiness, 'chart-no-axes-combined': ChartNoAxesCombined };
export default function ScenarioCard({ scenario, selected, onClick }) {
  const Icon = icons[scenario.icon] || Sparkles;
  return <button className={`scenario-card ${selected ? 'selected' : ''}`} onClick={onClick}>
    <div className={`scenario-icon ${scenario.id}`}><Icon size={23}/></div>
    <div className="scenario-card-top"><span className="eyebrow">{scenario.category}</span>{selected && <span className="selected-check">✓</span>}</div>
    <h3>{scenario.title}</h3><p>{scenario.short}</p>
    <div className="scenario-meta"><span><Users size={14}/> {scenario.defaultParticipants} participants</span><span><Clock3 size={14}/> {scenario.duration}</span></div>
    <span className="card-arrow"><ArrowUpRight size={17}/></span>
  </button>;
}
