import { ExternalLink } from 'lucide-react';
import { formatShortDate } from '../lib/format';

interface FooterProps {
  updatedAt?: string | null;
}

export function Footer({ updatedAt }: FooterProps) {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-x-4 gap-y-1 px-3 py-2 text-[11px] text-slate-500 sm:px-5">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
          <span>
            Sources :{' '}
            <a
              href="https://api-lannuaire.service-public.fr"
              target="_blank"
              rel="noopener noreferrer"
              className="underline decoration-slate-300 hover:text-slateaccent"
            >
              api-lannuaire.service-public.fr
            </a>
            {' & '}
            <a
              href="https://www.data.gouv.fr"
              target="_blank"
              rel="noopener noreferrer"
              className="underline decoration-slate-300 hover:text-slateaccent"
            >
              data.gouv.fr
            </a>
          </span>
          {updatedAt && (
            <>
              <span aria-hidden="true">·</span>
              <span>MAJ {formatShortDate(updatedAt)}</span>
            </>
          )}
          <span aria-hidden="true">·</span>
          <span className="font-medium text-amber-800">
            Avant tout virement, contrôlez le RIB auprès de la régie des comptes nominatifs.
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span>Licence MIT</span>
          <a
            href="https://github.com/claude-mensah/annuaire-prisons-fr"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 hover:text-slateaccent"
          >
            <span>GitHub</span>
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>
    </footer>
  );
}
