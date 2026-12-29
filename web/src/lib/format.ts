export function normalizeSearch(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

export function toTelHref(phone: string): string {
  const cleaned = phone.replace(/[^\d+]/g, '');
  return `tel:${cleaned}`;
}

export function formatShortDate(isoDate?: string | null): string {
  if (!isoDate) return '—';
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(parsed);
}

export function buildTransferLabel(nom: string, prenom: string, ecrou: string): string {
  const parts: string[] = [];
  const cleanEcrou = ecrou.trim().toUpperCase();
  const cleanNom = normalizeLabelToken(nom);
  const cleanPrenom = normalizeLabelToken(prenom);
  if (cleanEcrou) parts.push(`ECROU ${cleanEcrou}`);
  if (cleanNom) parts.push(cleanNom);
  if (cleanPrenom) parts.push(cleanPrenom);
  if (parts.length === 0) return 'ECROU 123456 NOM PRENOM';
  return parts.join(' ');
}

function normalizeLabelToken(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toUpperCase()
    .replace(/[^A-Z0-9\-\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function buildRibIssueUrl(establishmentName: string, establishmentId: string, commune?: string | null): string {
  const title = `Proposition de RIB vérifié : ${establishmentName}`;
  const body = [
    `### Établissement`,
    `- **Nom** : ${establishmentName}`,
    `- **ID** : \`${establishmentId}\``,
    commune ? `- **Commune** : ${commune}` : '',
    '',
    `### Coordonnées bancaires vérifiées (compte nominatif des détenus)`,
    `- **Titulaire du compte** : `,
    `- **IBAN** : `,
    `- **BIC** : `,
    '',
    `### Source officielle de vérification (obligatoire)`,
    `- **Lien officiel (.gouv.fr / livret d'accueil / courrier officiel)** : `,
    `- **Date de vérification** : ${new Date().toISOString().slice(0, 10)}`,
    '',
    `> Merci de ne pas publier d'informations personnelles (nom/numéro d'écrou d'un proche).`,
  ]
    .filter((line) => line !== undefined)
    .join('\n');

  const params = new URLSearchParams({
    title,
    labels: 'rib-verification',
    body,
  });
  return `https://github.com/claude-mensah/annuaire-prisons-fr/issues/new?${params.toString()}`;
}
