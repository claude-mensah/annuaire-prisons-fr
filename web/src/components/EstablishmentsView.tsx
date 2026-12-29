import { useMemo, useState } from 'react';
import { Search, Phone, ShieldCheck, X, Building2 } from 'lucide-react';
import {
  DetaineeDraft,
  Disp,
  Establishment,
  TYPE_CHIPS,
  getShortDispLabel,
  getTypeShort,
} from '../types';
import { normalizeSearch } from '../lib/format';
import { EstablishmentDetail } from './EstablishmentDetail';

interface EstablishmentsViewProps {
  establishments: Establishment[];
  disps: Disp[];
  selectedDisp: string;
  onChangeDisp: (dispCode: string) => void;
  draft: DetaineeDraft;
  onChangeDraft: (next: DetaineeDraft) => void;
}

export function EstablishmentsView({
  establishments,
  disps,
  selectedDisp,
  onChangeDisp,
  draft,
  onChangeDraft,
}: EstablishmentsViewProps) {
  const [query, setQuery] = useState('');
  const [selectedType, setSelectedType] = useState('ALL');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [mobileShowDetail, setMobileShowDetail] = useState(false);

  const filtered = useMemo(() => {
    const q = normalizeSearch(query);
    return establishments.filter((est) => {
      if (selectedType !== 'ALL' && est.type_code !== selectedType) return false;
      if (selectedDisp !== 'ALL' && est.disp_code !== selectedDisp) return false;
      if (!q) return true;
      const haystack = normalizeSearch(
        [
          est.nom,
          est.commune ?? '',
          est.departement ?? '',
          est.code_departement ?? '',
          est.region ?? '',
          est.disp_code ?? '',
          est.type_label,
        ].join(' ')
      );
      return haystack.includes(q);
    });
  }, [establishments, query, selectedType, selectedDisp]);

  const activeEstablishment = useMemo(() => {
    if (selectedId) {
      const found = filtered.find((e) => e.id === selectedId);
      if (found) return found;
    }
    return filtered[0] ?? null;
  }, [filtered, selectedId]);

  const handleSelect = (id: string) => {
    setSelectedId(id);
    setMobileShowDetail(true);
  };

  return (
    <div className="mx-auto flex h-full max-w-[1440px] flex-col gap-3 px-3 py-3 sm:px-5 lg:grid lg:grid-cols-[minmax(320px,380px)_1fr] lg:overflow-hidden">
      {/* Left Column: Search + Filters + Scrollable List */}
      <aside
        className={`flex min-h-0 flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm ${
          mobileShowDetail ? 'hidden lg:flex' : 'flex'
        }`}
      >
        <div className="space-y-2.5 border-b border-slate-200 p-3">
          {/* Search Input */}
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ville, nom, département…"
              aria-label="Rechercher un établissement"
              className="w-full rounded-lg border border-slate-200 bg-slate-50/70 py-2 pl-8 pr-8 text-xs sm:text-sm text-ink placeholder:text-slate-400 focus:border-slateaccent focus:bg-white focus:outline-none focus:ring-2 focus:ring-slateaccent/15"
            />
            {query && (
              <button
                type="button"
                onClick={() => setQuery('')}
                aria-label="Effacer la recherche"
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:bg-slate-200/70 hover:text-ink"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {/* Type Filter Chips */}
          <div className="flex flex-wrap gap-1">
            {TYPE_CHIPS.map((chip) => {
              const active = selectedType === chip.code;
              return (
                <button
                  key={chip.code}
                  type="button"
                  title={chip.label}
                  onClick={() => setSelectedType(chip.code)}
                  className={`rounded-md px-2 py-1 text-[11px] font-semibold transition-colors ${
                    active
                      ? 'bg-slateaccent text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-ink'
                  }`}
                >
                  {chip.short}
                </button>
              );
            })}
          </div>

          {/* DISP Dropdown + Count */}
          <div className="flex items-center justify-between gap-2">
            <select
              value={selectedDisp}
              onChange={(e) => onChangeDisp(e.target.value)}
              aria-label="Filtrer par DISP"
              className="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink focus:border-slateaccent focus:outline-none focus:ring-2 focus:ring-slateaccent/15"
            >
              <option value="ALL">Toutes les DISP ({disps.length})</option>
              {disps.map((disp) => (
                <option key={disp.id} value={disp.code}>
                  {disp.code}
                </option>
              ))}
            </select>
            <span className="shrink-0 text-[11px] font-medium text-slate-500">
              {filtered.length} résultat{filtered.length > 1 ? 's' : ''}
            </span>
          </div>
        </div>

        {/* Scrollable List */}
        <div className="thin-scroll flex-1 overflow-y-auto divide-y divide-slate-100">
          {filtered.length === 0 ? (
            <div className="flex flex-col items-center justify-center px-4 py-10 text-center">
              <Building2 className="h-6 w-6 text-slate-300" />
              <p className="mt-2 text-xs font-medium text-slate-600">
                Aucun établissement ne correspond à ce filtre.
              </p>
              <button
                type="button"
                onClick={() => {
                  setQuery('');
                  setSelectedType('ALL');
                  onChangeDisp('ALL');
                }}
                className="mt-2 text-xs font-semibold text-slateaccent hover:underline"
              >
                Réinitialiser les filtres
              </button>
            </div>
          ) : (
            filtered.map((est) => {
              const isSelected = activeEstablishment?.id === est.id;
              const subline = [est.code_departement, est.commune || est.departement]
                .filter(Boolean)
                .join(' · ');

              return (
                <button
                  key={est.id}
                  type="button"
                  onClick={() => handleSelect(est.id)}
                  className={`w-full px-3 py-2.5 text-left transition-colors border-l-2 ${
                    isSelected
                      ? 'border-l-slateaccent bg-slateaccent/[0.06]'
                      : 'border-l-transparent hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs sm:text-[13px] font-semibold leading-snug text-ink">
                      {est.nom}
                    </span>
                    <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-600">
                      {getTypeShort(est.type_code)}
                    </span>
                  </div>

                  <div className="mt-1 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                    <span className="truncate">{subline || est.type_label}</span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {est.disp_code && (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                          {getShortDispLabel(est.disp_code)}
                        </span>
                      )}
                      {est.telephone && (
                        <span title="Téléphone disponible" className="text-slateaccent">
                          <Phone className="h-3 w-3" />
                        </span>
                      )}
                      {est.rib && (
                        <span title="RIB vérifié" className="text-tealaccent">
                          <ShieldCheck className="h-3 w-3" />
                        </span>
                      )}
                    </div>
                  </div>
                </button>
              );
            })
          )}
        </div>
      </aside>

      {/* Right Column: Focused Tabbed Detail Card */}
      <section className={`min-h-0 flex-1 ${mobileShowDetail ? 'flex flex-col' : 'hidden lg:flex lg:flex-col'}`}>
        {activeEstablishment ? (
          <EstablishmentDetail
            establishment={activeEstablishment}
            draft={draft}
            onChangeDraft={onChangeDraft}
            onBackMobile={() => setMobileShowDetail(false)}
          />
        ) : (
          <div className="flex h-full items-center justify-center rounded-xl border border-slate-200 bg-white p-8 text-center">
            <p className="text-sm text-slate-500">Sélectionnez un établissement pour afficher sa fiche.</p>
          </div>
        )}
      </section>
    </div>
  );
}
