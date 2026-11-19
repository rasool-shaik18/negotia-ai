import { Bell, Menu, Search } from 'lucide-react';
export default function Topbar({ title, subtitle, onMenu }) {
  return <header className="topbar"><div className="topbar-title"><button className="mobile-menu" onClick={onMenu} aria-label="Open menu"><Menu size={21}/></button><div><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div></div><div className="topbar-actions"><button className="icon-button" title="Search"><Search size={18}/></button><button className="icon-button notification" title="Notifications"><Bell size={18}/><i/></button><div className="topbar-date">Workspace <span>•</span> Demo</div></div></header>;
}
