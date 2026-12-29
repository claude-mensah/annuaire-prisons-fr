import { Building2, MapPin, BookOpen, ExternalLink } from 'lucide-react';

export type ActiveView = 'etablissements' | 'disp' | 'regles';

interface TopBarProps {
  activeView: ActiveView;
  onChangeView: (view: ActiveView) => void;
  totalCount: number;
  dispCount: number;
}

const NAV_ITEMS: { id: ActiveView; label: string; shortLabel: string; icon: typeof Building2 }[] = [
  { id: 'etablissements', label: 'Établissements', shortLabel: 'Prisons', icon: Building2 },
  { id: 'disp', label: 'Les 10 DISP', shortLabel: 'DISP', icon: MapPin },
  { id: 'regles', label: 'Règles (30 sec)', shortLabel: 'Règles', icon: BookOpen },
];

export function TopBar({ activeView, onChangeView, totalCount, dispCount }: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between gap-3 px-3 sm:px-5">
        {/* Brand */}
        <button
          type="button"
          onClick={() => onChangeView('etablissements')}
          className="flex items-center gap-2 text-left shrink-0 group"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slateaccent text-white font-bold text-xs tracking-tight">
            AP
          </span>
          <div className="leading-tight">
            <span className="block text-sm font-bold tracking-tight text-ink group-hover:text-slateaccent transition-colors">
              Annuaire Prisons FR
            </span>
            <span className="hidden sm:block text-[11px] text-slate-500">
              {totalCount > 0 ? `${totalCount} établissements` : 'Open Data'}
              {dispCount > 0 ? ` · ${dispCount} DISP` : ''}
            </span>
          </div>
        </button>

        {/* Primary navigation tabs */}
        <nav aria-label="Navigation principale" className="flex items-center gap-1 overflow-x-auto">
          {NAV_ITEMS.map(({ id, label, shortLabel, icon: Icon }) => {
            const active = activeView === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onChangeView(id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 sm:px-3 py-1.5 text-xs sm:text-sm font-medium transition-colors whitespace-nowrap ${
                  active
                    ? 'bg-slateaccent text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-ink'
                }`}
              >
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span className="hidden sm:inline">{label}</span>
                <span className="sm:hidden">{shortLabel}</span>
              </button>
            );
          })}
        </nav>

        {/* Subtle external link */}
        <a
          href="https://claude-mensah.github.io/prisons-fr-data/"
          target="_blank"
          rel="noopener noreferrer"
          className="hidden md:inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:border-slate-300 hover:bg-slate-50 hover:text-slateaccent transition-colors whitespace-nowrap shrink-0"
        >
          <span>Observatoire Carcéral</span>
          <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </header>
  );
}
