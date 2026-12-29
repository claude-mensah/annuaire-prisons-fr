import { Phone, Mail, ExternalLink, ArrowRight, MapPin } from 'lucide-react';
import { Disp, Establishment } from '../types';
import { CopyButton } from './CopyButton';
import { toTelHref } from '../lib/format';

interface DispViewProps {
  disps: Disp[];
  establishments: Establishment[];
  onFilterByDisp: (dispCode: string) => void;
}

export function DispView({ disps, establishments, onFilterByDisp }: DispViewProps) {
  const counts = establishments.reduce<Record<string, number>>((acc, item) => {
    if (item.disp_code) {
      acc[item.disp_code] = (acc[item.disp_code] ?? 0) + 1;
    }
    return acc;
  }, {});

  return (
    <div className="mx-auto max-w-[1440px] px-3 py-4 sm:px-5 sm:py-6">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold tracking-tight text-ink">
            Les {disps.length} Directions interrégionales (DISP)
          </h1>
          <p className="text-xs sm:text-sm text-slate-600">
            Cliquez sur une DISP pour filtrer immédiatement les établissements rattachés.
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        {disps.map((disp) => {
          const count = counts[disp.code] ?? 0;
          const location = [disp.commune, disp.code_departement ? `(${disp.code_departement})` : null]
            .filter(Boolean)
            .join(' ');

          return (
            <article
              key={disp.id}
              className="flex flex-col rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm transition-colors hover:border-slateaccent/40"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="inline-flex items-center rounded-md bg-slateaccent/10 px-2 py-0.5 text-[11px] font-semibold text-slateaccent">
                  {disp.code}
                </span>
                <span className="text-[11px] font-medium text-slate-500">
                  {count} étab.
                </span>
              </div>

              <h2 className="mt-2 text-sm font-semibold leading-snug text-ink">
                {disp.nom}
              </h2>

              {location && (
                <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                  <MapPin className="h-3 w-3 shrink-0" />
                  <span className="truncate">{location}</span>
                </p>
              )}

              <div className="mt-3 space-y-2 border-t border-slate-100 pt-2.5 text-xs">
                {disp.telephone ? (
                  <div className="flex items-center justify-between gap-1">
                    <a
                      href={toTelHref(disp.telephone)}
                      className="inline-flex items-center gap-1.5 font-medium text-slateaccent hover:underline"
                    >
                      <Phone className="h-3.5 w-3.5 shrink-0" />
                      <span>{disp.telephone}</span>
                    </a>
                    <CopyButton text={disp.telephone} variant="icon" title="Copier le téléphone" />
                  </div>
                ) : (
                  <p className="text-slate-400">Téléphone non renseigné</p>
                )}

                {disp.email && (
                  <div className="flex items-center justify-between gap-1">
                    <a
                      href={`mailto:${disp.email}`}
                      className="inline-flex min-w-0 items-center gap-1.5 text-slate-700 hover:text-slateaccent hover:underline"
                      title={disp.email}
                    >
                      <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span className="truncate">{disp.email}</span>
                    </a>
                    <CopyButton text={disp.email} variant="icon" title="Copier l'email" />
                  </div>
                )}
              </div>

              <div className="mt-auto flex items-center justify-between gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => onFilterByDisp(disp.code)}
                  className="inline-flex items-center gap-1 rounded-md bg-slateaccent px-2.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-slateaccent/90"
                >
                  <span>Voir ({count})</span>
                  <ArrowRight className="h-3 w-3" />
                </button>

                {disp.url_service_public && (
                  <a
                    href={disp.url_service_public}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slateaccent"
                  >
                    <span>Fiche</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
