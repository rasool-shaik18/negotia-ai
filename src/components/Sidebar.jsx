import { Handshake, Home, Plus, History, Bookmark, ChartNoAxesCombined, Settings, X } from 'lucide-react';

const items = [
  { id: 'dashboard', label: 'Dashboard', icon: Home },
  { id: 'scenarios', label: 'New negotiation', icon: Plus },
  { id: 'history', label: 'Past negotiations', icon: History },
  { id: 'saved', label: 'My scenarios', icon: Bookmark },
  { id: 'reports', label: 'Reports', icon: ChartNoAxesCombined },
  { id: 'settings', label: 'Settings', icon: Settings }
];

export default function Sidebar({ page, onNavigate, open, onClose }) {
  return <>
    {open && <button className="mobile-scrim" onClick={onClose} aria-label="Close menu" />}
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <button className="brand" onClick={() => onNavigate('dashboard')}><span className="brand-mark"><Handshake size={22}/></span><span>negotia<span className="brand-ai">.ai</span></span></button>
      <div className="side-label">WORKSPACE</div>
      <nav className="side-nav">
        {items.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? 'active' : ''}`} onClick={() => { onNavigate(id); onClose?.(); }}><Icon size={18}/><span>{label}</span>{id === 'scenarios' && <span className="nav-plus">+</span>}</button>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="help-card"><div className="help-icon">✦</div><strong>Ready to negotiate?</strong><p>Start a new scenario and explore different strategies.</p><button onClick={() => onNavigate('scenarios')}>Start now <span>→</span></button></div>
        <div className="profile-row"><div className="profile-avatar">R</div><div><strong>Rasool</strong><span>Project workspace</span></div><button className="profile-more" title="Profile">•••</button></div>
      </div>
    </aside>
  </>;
}
