import { useEffect, useState, type ReactNode } from "react";
import { ArrowUpRight, Boxes, Database, Moon, Sun, Workflow } from "lucide-react";

type ProductName = "RepoMind";

export type AppShellProps = {
  product: ProductName;
  appUrls?: Partial<Record<ProductName, string>>;
  eyebrow: string;
  title: string;
  subtitle: string;
  children: ReactNode;
  actions?: ReactNode;
};

const apps: { name: ProductName; href: string; icon: typeof Boxes; color: string }[] = [
  { name: "RepoMind", href: "/", icon: Boxes, color: "text-sky-700 bg-sky-100" },
];

export function AppShell({ product, appUrls, eyebrow, title, subtitle, actions, children }: AppShellProps) {
  const [dark, setDark] = useState(() => localStorage.getItem("ailab-theme") === "dark");
  const [navOpen, setNavOpen] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("ailab-theme", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    let alive = true;
    const check = () => fetch("/health").then((response) => { if (alive) setBackendOnline(response.ok); }).catch(() => { if (alive) setBackendOnline(false); });
    void check();
    const timer = window.setInterval(check, 30_000);
    return () => { alive = false; window.clearInterval(timer); };
  }, []);
  const active = apps.find((item) => item.name === product)!;
  const visibleApps = apps.filter((item) => item.name === product || Boolean(appUrls?.[item.name]));
  return <div className="min-h-screen bg-canvas text-ink">
    <aside className={`sidebar ${navOpen ? "sidebar-open" : ""}`}>
      <div className="brand-lockup"><div className="brand-mark"><Workflow size={19} /></div><div><div className="brand-name">AI Engineering Lab</div><div className="brand-caption">Product workspace</div></div></div>
      <div className="sidebar-section-label">APPLICATIONS</div>
      <nav aria-label="Applications" className="app-nav">
        {visibleApps.map((item) => { const Icon = item.icon; return <a key={item.name} href={appUrls?.[item.name] || (item.name === product ? "/" : item.href)} aria-current={item.name === product ? "page" : undefined} className={`nav-link ${item.name === product ? "nav-link-active" : ""}`}><span className={`nav-icon ${item.color}`}><Icon size={16} /></span><span>{item.name}</span>{item.name === product && <span className="nav-dot" />}</a>; })}
      </nav>
      <div className="sidebar-spacer" />
      <div className="sidebar-note"><div className="note-icon"><Database size={15} /></div><div><strong>Local-first by design</strong><span>Data stays in your workspace</span></div></div>
      <a className="github-link" href="https://github.com" target="_blank" rel="noreferrer">Engineering Lab <ArrowUpRight size={14} /></a>
    </aside>
    {navOpen && <button aria-label="Close navigation" className="nav-scrim" onClick={() => setNavOpen(false)} />}
    <main className="main-shell">
      <header className="topbar"><button className="mobile-menu" onClick={() => setNavOpen(!navOpen)} aria-label="Toggle navigation"><Workflow size={19} /></button><div className="breadcrumb"><span>Workspace</span><span className="crumb-separator">/</span><strong>{product}</strong></div><div className="topbar-right"><span className={`status-pill ${backendOnline ? "status-online" : "status-offline"}`}><i /> {backendOnline ? "API connected" : "API unavailable"}</span><button className="theme-toggle" aria-label={`Switch to ${dark ? "light" : "dark"} theme`} onClick={() => setDark(!dark)}>{dark ? <Sun size={16} /> : <Moon size={16} />}</button><div className="avatar" title="Student workspace">AL</div></div></header>
      <section className="page-content"><div className="page-heading"><div><div className="eyebrow"><span className={`eyebrow-icon ${active.color}`}><active.icon size={14} /></span>{eyebrow}</div><h1>{title}</h1><p>{subtitle}</p></div>{actions && <div className="heading-actions">{actions}</div>}</div>{children}</section>
      <footer className="page-footer"><span>AI Engineering Lab</span><span>Built for transparent, useful engineering</span></footer>
    </main>
  </div>;
}

