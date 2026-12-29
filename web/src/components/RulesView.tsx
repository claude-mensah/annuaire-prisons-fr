import { Banknote, IdCard, Mail, Package, Phone, ExternalLink } from 'lucide-react';
import { RulesNational } from '../types';
import { formatShortDate } from '../lib/format';

interface RulesViewProps {
  rules: RulesNational | null;
}

const SECTION_ICON: Record<string, typeof Banknote> = {
  argent: Banknote,
  permis_visite: IdCard,
  courrier: Mail,
  colis_linge: Package,
  telephone: Phone,
};

export function RulesView({ rules }: RulesViewProps) {
  if (!rules) {
    return (
      <div className="mx-auto max-w-[1440px] px-3 py-8 sm:px-5">
        <p className="text-sm text-slate-500">Chargement des règles nationales…</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1440px] px-3 py-4 sm:px-5 sm:py-6">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-bold tracking-tight text-ink">
            Règles essentielles en 30 secondes
          </h1>
          <p className="text-xs sm:text-sm text-slate-600">
            Repères nationaux factuels applicables en France (hors règles locales propres à chaque établissement).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {rules.sources.map((src) => (
            <a
              key={src.url}
              href={src.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slateaccent hover:border-slateaccent/40 hover:bg-slate-50"
            >
              <span>{src.url.includes('service-public') ? 'service-public.gouv.fr' : 'oip.org'}</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          ))}
        </div>
      </div>

      {/* Bento grid */}
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {rules.sections.map((section, idx) => {
          const Icon = SECTION_ICON[section.id] ?? Banknote;
          const isWide = idx === 0;

          return (
            <article
              key={section.id}
              className={`flex flex-col rounded-xl border border-slate-200 bg-white p-4 shadow-sm ${
                isWide ? 'md:col-span-2 lg:col-span-2' : ''
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slateaccent/10 text-slateaccent shrink-0">
                    <Icon className="h-4 w-4" />
                  </span>
                  <h2 className="text-sm font-bold text-ink">{section.titre}</h2>
                </div>

                <a
                  href={section.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-slateaccent shrink-0"
                >
                  <span>Source</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              <p className="mt-2.5 text-xs sm:text-sm leading-relaxed text-slate-700">
                {section.resume}
              </p>

              <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5">
                {section.points.map((point, pointIdx) => (
                  <li key={pointIdx} className="flex items-start gap-2 text-xs leading-snug text-slate-600">
                    <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-tealaccent shrink-0" />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
            </article>
          );
        })}
      </div>

      <p className="mt-4 text-[11px] text-slate-400">
        Dernière vérification des textes de référence : {formatShortDate(rules.updated_at)}.
      </p>
    </div>
  );
}
