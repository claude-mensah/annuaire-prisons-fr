import { useState } from 'react';
import {
  Phone,
  Mail,
  MapPin,
  ExternalLink,
  Calendar,
  Building2,
  ShieldCheck,
  AlertCircle,
  Banknote,
  IdCard,
  Package,
  ArrowLeft,
  CheckSquare,
  Printer,
} from 'lucide-react';
import { DetaineeDraft, Establishment, getTypeShort } from '../types';
import { CopyButton } from './CopyButton';
import {
  buildRibIssueUrl,
  buildTransferLabel,
  formatShortDate,
  toTelHref,
} from '../lib/format';

type DetailTab = 'contact' | 'argent' | 'permis' | 'courrier';

interface EstablishmentDetailProps {
  establishment: Establishment;
  draft: DetaineeDraft;
  onChangeDraft: (next: DetaineeDraft) => void;
  onBackMobile: () => void;
}

const TABS: { id: DetailTab; label: string; icon: typeof Phone }[] = [
  { id: 'contact', label: 'Contact & DISP', icon: Phone },
  { id: 'argent', label: 'Argent / RIB', icon: Banknote },
  { id: 'permis', label: 'Permis de visite', icon: IdCard },
  { id: 'courrier', label: 'Courrier & Colis', icon: Mail },
];

export function EstablishmentDetail({
  establishment: est,
  draft,
  onChangeDraft,
  onBackMobile,
}: EstablishmentDetailProps) {
  const [activeTab, setActiveTab] = useState<DetailTab>('contact');

  const locationLine = [
    est.commune,
    est.departement
      ? est.code_departement
        ? `${est.departement} (${est.code_departement})`
        : est.departement
      : est.code_departement
        ? `Dép. ${est.code_departement}`
        : null,
  ]
    .filter(Boolean)
    .join(' · ');

  const displayAddress = est.adresse_postale?.complete || est.adresse?.complete || null;

  const contactSummary = [
    est.nom,
    est.type_label,
    locationLine,
    est.telephone ? `Tél : ${est.telephone}` : null,
    est.telecopie ? `Fax : ${est.telecopie}` : null,
    est.email ? `Email : ${est.email}` : null,
    displayAddress ? `Adresse : ${displayAddress}` : null,
    est.disp_nom ? `DISP : ${est.disp_nom}` : null,
    est.disp_telephone ? `Tél DISP : ${est.disp_telephone}` : null,
    est.url_service_public ? `Fiche officielle : ${est.url_service_public}` : null,
  ]
    .filter(Boolean)
    .join('\n');

  const transferLabel = buildTransferLabel(draft.nom, draft.prenom, draft.ecrou);

  const envelopeLine1 =
    draft.nom.trim() || draft.prenom.trim()
      ? `${draft.nom.trim().toUpperCase()} ${draft.prenom.trim()}`.trim()
      : 'NOM Prénom';
  const envelopeLine2 = draft.ecrou.trim()
    ? `N° d'écrou : ${draft.ecrou.trim()}`
    : "N° d'écrou : [À compléter]";
  const envelopeAddressLines = est.adresse_postale
    ? [
        ...est.adresse_postale.lignes,
        [est.adresse_postale.code_postal, est.adresse_postale.nom_commune].filter(Boolean).join(' '),
      ].filter(Boolean)
    : est.adresse
      ? [
          ...est.adresse.lignes,
          [est.adresse.code_postal, est.adresse.nom_commune].filter(Boolean).join(' '),
        ].filter(Boolean)
      : [est.commune ? `Ville : ${est.commune}` : 'Adresse à vérifier sur la fiche officielle'];

  const envelopeText = [envelopeLine1, envelopeLine2, est.nom, ...envelopeAddressLines].join('\n');

  const densityColor =
    est.densite_pct == null
      ? ''
      : est.densite_pct >= 120
        ? 'bg-amber-50 text-amber-800 border-amber-200'
        : 'bg-slate-50 text-slate-700 border-slate-200';

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
      {/* Compact Header */}
      <div className="border-b border-slate-200 bg-white px-4 py-3 sm:px-5">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <button
              type="button"
              onClick={onBackMobile}
              className="mb-1.5 inline-flex items-center gap-1 text-xs font-medium text-slateaccent lg:hidden"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Retour à la liste</span>
            </button>

            <div className="flex flex-wrap items-center gap-1.5">
              <span className="inline-flex items-center rounded bg-slateaccent px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white">
                {getTypeShort(est.type_code)}
              </span>
              {est.disp_code && (
                <span className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                  {est.disp_code}
                </span>
              )}
              {est.densite_pct != null && (
                <span
                  className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold ${densityColor}`}
                  title={
                    est.capacite_operationnelle != null && est.detenus != null
                      ? `${est.detenus} détenus / ${est.capacite_operationnelle} places (donnée prisons-fr-data)`
                      : 'Taux de densité carcérale'
                  }
                >
                  Densité {est.densite_pct.toFixed(0)} %
                </span>
              )}
              {est.rib && (
                <span className="inline-flex items-center gap-1 rounded bg-tealaccent/10 px-1.5 py-0.5 text-[10px] font-semibold text-tealaccent">
                  <ShieldCheck className="h-3 w-3" />
                  RIB vérifié
                </span>
              )}
            </div>

            <h2 className="mt-1.5 text-base sm:text-lg font-bold leading-snug text-ink">
              {est.nom}
            </h2>
            {locationLine && (
              <p className="mt-0.5 text-xs text-slate-500">
                {est.type_label} · {locationLine}
              </p>
            )}
          </div>

          <div className="flex flex-col sm:flex-row items-end sm:items-center gap-1.5 shrink-0">
            {est.url_service_public && (
              <a
                href={est.url_service_public}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-slateaccent/40 hover:bg-slate-50 whitespace-nowrap"
              >
                <span>Fiche officielle</span>
                <ExternalLink className="h-3 w-3 text-slate-400" />
              </a>
            )}
            <a
              href="https://www.penitentiaire.justice.fr"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-slateaccent px-2.5 py-1.5 text-xs font-medium text-white transition-colors hover:bg-slateaccent/90 whitespace-nowrap"
            >
              <Calendar className="h-3.5 w-3.5" />
              <span>RDV parloir</span>
            </a>
          </div>
        </div>

        {/* 4 Crisp Tabs */}
        <div
          role="tablist"
          aria-label="Informations de l'établissement"
          className="mt-3 flex gap-1 overflow-x-auto pb-0.5"
        >
          {TABS.map(({ id, label, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setActiveTab(id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 ${
                  active
                    ? 'bg-slateaccent/10 text-slateaccent ring-1 ring-inset ring-slateaccent/20'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-ink'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab Content (fits cleanly with minimal scroll) */}
      <div className="thin-scroll flex-1 overflow-y-auto p-4 sm:p-5">
        {activeTab === 'contact' && (
          <div className="space-y-4">
            <div className="grid gap-2.5 sm:grid-cols-2">
              {/* Téléphone */}
              <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Téléphone
                  </span>
                  {est.telephone && <CopyButton text={est.telephone} />}
                </div>
                {est.telephone ? (
                  <a
                    href={toTelHref(est.telephone)}
                    className="mt-1 inline-flex items-center gap-1.5 text-sm font-bold text-slateaccent hover:underline"
                  >
                    <Phone className="h-4 w-4 shrink-0" />
                    <span>{est.telephone}</span>
                  </a>
                ) : (
                  <p className="mt-1 text-xs text-slate-500">Non renseigné en open data</p>
                )}
              </div>

              {/* Email */}
              <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Email
                  </span>
                  {est.email && <CopyButton text={est.email} />}
                </div>
                {est.email ? (
                  <a
                    href={`mailto:${est.email}`}
                    className="mt-1 inline-flex max-w-full items-center gap-1.5 text-xs sm:text-sm font-medium text-ink hover:text-slateaccent hover:underline"
                  >
                    <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    <span className="truncate">{est.email}</span>
                  </a>
                ) : (
                  <p className="mt-1 text-xs text-slate-500">Non publié en open data</p>
                )}
              </div>

              {/* Adresse */}
              <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3 sm:col-span-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    Adresse
                  </span>
                  {displayAddress && <CopyButton text={displayAddress} />}
                </div>
                {displayAddress ? (
                  <p className="mt-1 flex items-start gap-1.5 text-xs sm:text-sm text-ink">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                    <span>{displayAddress}</span>
                  </p>
                ) : (
                  <p className="mt-1 text-xs text-slate-600">
                    Adresse omise dans le jeu open data :{' '}
                    {est.url_service_public ? (
                      <a
                        href={est.url_service_public}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="font-medium text-slateaccent underline decoration-slateaccent/40 hover:decoration-slateaccent"
                      >
                        consulter la fiche officielle service-public.gouv.fr
                      </a>
                    ) : (
                      'vérifier auprès du standard ou de la DISP.'
                    )}
                  </p>
                )}
              </div>

              {/* Fax (only if available) */}
              {est.telecopie && (
                <div className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                      Fax
                    </span>
                    <CopyButton text={est.telecopie} />
                  </div>
                  <p className="mt-1 inline-flex items-center gap-1.5 text-sm font-medium text-ink">
                    <Printer className="h-3.5 w-3.5 text-slate-400" />
                    <span>{est.telecopie}</span>
                  </p>
                </div>
              )}

              {/* Parloir dédié (si disponible) */}
              {est.parloir_telephone && (
                <div className="rounded-lg border border-tealaccent/25 bg-tealaccent/[0.04] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wide text-tealaccent">
                      Tél. parloir / RDV
                    </span>
                    <CopyButton text={est.parloir_telephone} />
                  </div>
                  <p className="mt-1 text-xs sm:text-sm font-semibold text-ink">
                    {est.parloir_telephone}
                  </p>
                </div>
              )}
            </div>

            {(est.parloir_horaires || est.spip || est.chef_etablissement) && (
              <div className="grid gap-2.5 sm:grid-cols-2">
                {est.parloir_horaires && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700">
                    <span className="block text-[10px] font-bold uppercase tracking-wide text-slate-500">
                      Horaires parloirs (à confirmer)
                    </span>
                    <p className="mt-1 leading-snug">{est.parloir_horaires}</p>
                  </div>
                )}
                {est.spip && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700">
                    <span className="block text-[10px] font-bold uppercase tracking-wide text-slate-500">
                      SPIP rattaché
                    </span>
                    <p className="mt-1 leading-snug">{est.spip}</p>
                  </div>
                )}
                {est.chef_etablissement && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700 sm:col-span-2">
                    <span className="block text-[10px] font-bold uppercase tracking-wide text-slate-500">
                      Direction
                    </span>
                    <p className="mt-1 leading-snug">{est.chef_etablissement}</p>
                  </div>
                )}
              </div>
            )}

            {/* Bloc compact DISP */}
            {est.disp_nom && (
              <div className="rounded-xl border border-slateaccent/20 bg-slateaccent/[0.03] p-3.5">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slateaccent">
                      Direction interrégionale (DISP)
                    </span>
                    <h3 className="mt-0.5 flex items-center gap-1.5 text-sm font-semibold text-ink">
                      <Building2 className="h-4 w-4 text-slateaccent shrink-0" />
                      <span>{est.disp_nom}</span>
                    </h3>
                  </div>
                  {est.disp_url && (
                    <a
                      href={est.disp_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-slateaccent hover:underline"
                    >
                      <span>Lien officiel</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>

                <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
                  {est.disp_telephone && (
                    <span className="inline-flex items-center gap-1">
                      <a
                        href={toTelHref(est.disp_telephone)}
                        className="inline-flex items-center gap-1 font-semibold text-slateaccent hover:underline"
                      >
                        <Phone className="h-3.5 w-3.5" />
                        <span>{est.disp_telephone}</span>
                      </a>
                      <CopyButton text={est.disp_telephone} variant="icon" title="Copier le tél DISP" />
                    </span>
                  )}
                  {est.disp_email && (
                    <a
                      href={`mailto:${est.disp_email}`}
                      className="inline-flex items-center gap-1 text-slate-700 hover:text-slateaccent hover:underline"
                    >
                      <Mail className="h-3.5 w-3.5 text-slate-400" />
                      <span>{est.disp_email}</span>
                    </a>
                  )}
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <div className="flex flex-wrap items-center gap-2">
                <CopyButton
                  text={contactSummary}
                  label="Copier la fiche contact"
                  copiedLabel="Fiche copiée"
                  variant="primary"
                />
                {est.url_justice && (
                  <a
                    href={est.url_justice}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slateaccent transition-colors hover:border-slateaccent/40 hover:bg-slate-50"
                  >
                    <span>Fiche justice.gouv.fr</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
              {est.date_modification && (
                <span className="text-[11px] text-slate-400">
                  Fiche source MAJ {formatShortDate(est.date_modification)}
                </span>
              )}
            </div>

            {est.description && (
              <details className="rounded-lg border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-600">
                <summary className="cursor-pointer font-semibold text-slate-700 hover:text-slateaccent">
                  Présentation officielle (Ministère de la Justice)
                </summary>
                <p className="mt-1.5 leading-relaxed whitespace-pre-line">{est.description}</p>
              </details>
            )}
          </div>
        )}

        {activeTab === 'argent' && (
          <div className="space-y-4">
            {est.rib ? (
              <div className="rounded-xl border border-tealaccent/30 bg-tealaccent/[0.04] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-tealaccent">
                    <ShieldCheck className="h-4 w-4" />
                    RIB officiel vérifié
                  </span>
                  <span className="text-[11px] text-slate-500">
                    Vérifié le {formatShortDate(est.rib.verifie_le)}
                  </span>
                </div>

                <dl className="mt-3 space-y-2 text-xs sm:text-sm">
                  {est.rib.titulaire && (
                    <div className="flex items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 border border-slate-200/80">
                      <div className="min-w-0">
                        <dt className="text-[10px] font-semibold uppercase text-slate-500">Titulaire</dt>
                        <dd className="font-semibold text-ink truncate">{est.rib.titulaire}</dd>
                      </div>
                      <CopyButton text={est.rib.titulaire} />
                    </div>
                  )}
                  <div className="flex items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 border border-slate-200/80">
                    <div className="min-w-0">
                      <dt className="text-[10px] font-semibold uppercase text-slate-500">IBAN</dt>
                      <dd className="font-mono text-xs sm:text-sm font-bold text-ink break-all">
                        {est.rib.iban}
                      </dd>
                    </div>
                    <CopyButton text={est.rib.iban} />
                  </div>
                  {est.rib.bic && (
                    <div className="flex items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 border border-slate-200/80">
                      <div className="min-w-0">
                        <dt className="text-[10px] font-semibold uppercase text-slate-500">BIC</dt>
                        <dd className="font-mono text-xs sm:text-sm font-semibold text-ink">
                          {est.rib.bic}
                        </dd>
                      </div>
                      <CopyButton text={est.rib.bic} />
                    </div>
                  )}
                </dl>

                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/90 px-3 py-2 text-[11px] leading-snug text-amber-900">
                  <strong className="font-semibold">Contrôle obligatoire auprès de la régie :</strong>{' '}
                  avant tout virement, vérifiez l&apos;IBAN et le libellé directement auprès de la régie des
                  comptes nominatifs de l&apos;établissement (les coordonnées peuvent changer après un
                  transfert ou une mise à jour interne).
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                  <a
                    href={est.rib.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-tealaccent font-medium hover:underline"
                  >
                    <span>Source</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  {est.rib.notes && <span className="text-right">{est.rib.notes}</span>}
                </div>
              </div>
            ) : (
              <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
                <div className="flex items-start gap-2">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <div>
                    <h3 className="text-sm font-bold text-ink">
                      RIB à obtenir et contrôler auprès de la régie des comptes nominatifs
                    </h3>
                    <ul className="mt-2 space-y-1 text-xs text-slate-700">
                      <li>1. Demander le RIB officiel à votre proche (courrier ou téléphone).</li>
                      <li>
                        2. Contacter la régie via le standard de l&apos;établissement
                        {est.telephone ? ` (${est.telephone})` : ''}.
                      </li>
                      <li>3. Vérifier le livret d&apos;accueil officiel remis à l&apos;arrivée.</li>
                    </ul>
                    <a
                      href={buildRibIssueUrl(est.nom, est.id, est.commune)}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-slateaccent/30 bg-white px-3 py-1.5 text-xs font-semibold text-slateaccent hover:bg-slate-50"
                    >
                      <span>Proposer ce RIB vérifié (GitHub)</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              </div>
            )}

            {/* Mini outil local : Générateur de libellé */}
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-ink">
                  Générateur de libellé de virement
                </h3>
                <span className="rounded bg-white px-2 py-0.5 text-[10px] font-medium text-slate-500 border border-slate-200">
                  100 % local
                </span>
              </div>

              <div className="mt-3 grid gap-2 sm:grid-cols-3">
                <label className="block">
                  <span className="text-[11px] font-medium text-slate-600">NOM</span>
                  <input
                    type="text"
                    value={draft.nom}
                    onChange={(e) => onChangeDraft({ ...draft, nom: e.target.value })}
                    placeholder="DUPONT"
                    className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink focus:border-slateaccent focus:outline-none focus:ring-2 focus:ring-slateaccent/15"
                  />
                </label>
                <label className="block">
                  <span className="text-[11px] font-medium text-slate-600">Prénom</span>
                  <input
                    type="text"
                    value={draft.prenom}
                    onChange={(e) => onChangeDraft({ ...draft, prenom: e.target.value })}
                    placeholder="Jean"
                    className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink focus:border-slateaccent focus:outline-none focus:ring-2 focus:ring-slateaccent/15"
                  />
                </label>
                <label className="block">
                  <span className="text-[11px] font-medium text-slate-600">N° d&apos;écrou</span>
                  <input
                    type="text"
                    value={draft.ecrou}
                    onChange={(e) => onChangeDraft({ ...draft, ecrou: e.target.value })}
                    placeholder="123456"
                    className="mt-0.5 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-ink focus:border-slateaccent focus:outline-none focus:ring-2 focus:ring-slateaccent/15"
                  />
                </label>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2">
                <code className="text-xs sm:text-sm font-bold tracking-wide text-slateaccent break-all">
                  {transferLabel}
                </code>
                <CopyButton text={transferLabel} variant="primary" label="Copier le libellé" />
              </div>

              <p className="mt-2 text-[11px] text-slate-600">
                Virement bancaire uniquement vers le compte nominatif — jamais d&apos;espèces ni de mandat.
              </p>
            </div>
          </div>
        )}

        {activeTab === 'permis' && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5">
                <span className="inline-flex rounded bg-slateaccent/10 px-2 py-0.5 text-[10px] font-bold uppercase text-slateaccent">
                  Si prévenu(e)
                </span>
                <p className="mt-2 text-xs sm:text-sm leading-snug text-ink font-medium">
                  En attente de jugement : écrire au juge d&apos;instruction ou au procureur chargé du dossier.
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5">
                <span className="inline-flex rounded bg-tealaccent/10 px-2 py-0.5 text-[10px] font-bold uppercase text-tealaccent">
                  Si condamné(e)
                </span>
                <p className="mt-2 text-xs sm:text-sm leading-snug text-ink font-medium">
                  Condamnation définitive : écrire au chef d&apos;établissement ({est.nom}).
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink">
                <CheckSquare className="h-4 w-4 text-tealaccent" />
                <span>Pièces généralement demandées</span>
              </h3>
              <ul className="mt-2.5 grid gap-1.5 text-xs text-slate-700 sm:grid-cols-2">
                {[
                  "Copie de la pièce d'identité (CNI / passeport)",
                  "2 photos d'identité récentes",
                  'Justificatif de domicile récent',
                  'Justificatif de lien familial (livret de famille…)',
                  'Enveloppe timbrée à votre adresse (pour la réponse)',
                ].map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-tealaccent shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>

              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                <a
                  href="https://www.penitentiaire.justice.fr"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slateaccent px-3 py-1.5 text-xs font-semibold text-white hover:bg-slateaccent/90"
                >
                  <Calendar className="h-3.5 w-3.5" />
                  <span>Réserver un parloir (penitentiaire.justice.fr)</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
                <span className="text-[11px] text-slate-500">
                  Une fois le permis de visite obtenu.
                </span>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'courrier' && (
          <div className="space-y-4">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-ink">
                  Format d&apos;enveloppe prêt à copier
                </h3>
                <CopyButton text={envelopeText} variant="primary" label="Copier l'adresse" />
              </div>

              <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-dashed border-slate-300 bg-white p-3 font-sans text-xs sm:text-sm leading-relaxed text-ink">
                {envelopeText}
              </pre>

              <p className="mt-2 text-[11px] text-slate-500">
                {draft.nom || draft.prenom || draft.ecrou
                  ? "Complété automatiquement avec les informations saisies dans l'onglet Argent / RIB."
                  : "Astuce : saisissez NOM, Prénom et N° d'écrou dans l'onglet Argent / RIB pour pré-remplir."}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink">
                <Package className="h-4 w-4 text-slateaccent" />
                <span>Colis &amp; Linge — à savoir</span>
              </h3>
              <ul className="mt-2.5 space-y-1.5 text-xs text-slate-700">
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-slateaccent shrink-0" />
                  <span>Accord préalable du chef d&apos;établissement obligatoire avant tout envoi.</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-slateaccent shrink-0" />
                  <span>Règles et listes d&apos;articles autorisés variables d&apos;une prison à l&apos;autre.</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-slateaccent shrink-0" />
                  <span>Pas de colis alimentaire libre envoyé par la poste.</span>
                </li>
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
