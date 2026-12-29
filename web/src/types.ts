export interface PhoneEntry {
  valeur: string;
  description: string | null;
}

export interface AddressInfo {
  type_adresse: string | null;
  lignes: string[];
  code_postal: string | null;
  nom_commune: string | null;
  pays: string | null;
  complete: string;
  latitude: number | null;
  longitude: number | null;
}

export interface RibInfo {
  titulaire: string | null;
  iban: string;
  bic: string | null;
  banque: string | null;
  reference_virement: string | null;
  source_url: string;
  verifie_le: string;
  notes: string | null;
}

export interface Establishment {
  id: string;
  nom: string;
  type_code: string;
  type_label: string;
  telephone: string | null;
  telephones: PhoneEntry[];
  telecopie: string | null;
  email: string | null;
  adresse: AddressInfo | null;
  adresse_postale: AddressInfo | null;
  site_internet: string | null;
  url_service_public: string | null;
  url_justice?: string | null;
  description?: string | null;
  parloir_telephone?: string | null;
  parloir_horaires?: string | null;
  spip?: string | null;
  chef_etablissement?: string | null;
  code_insee_commune: string | null;
  commune: string | null;
  code_departement: string | null;
  departement: string | null;
  region: string | null;
  disp_code: string | null;
  disp_nom: string | null;
  disp_telephone: string | null;
  disp_email: string | null;
  disp_url: string | null;
  capacite_operationnelle: number | null;
  detenus: number | null;
  densite_pct: number | null;
  rib: RibInfo | null;
  date_modification: string | null;
}

export interface Disp {
  id: string;
  code: string;
  nom: string;
  telephone: string | null;
  telephones: PhoneEntry[];
  telecopie: string | null;
  email: string | null;
  site_internet: string | null;
  url_service_public: string | null;
  adresse: AddressInfo | null;
  adresse_postale: AddressInfo | null;
  code_insee_commune: string | null;
  commune: string | null;
  code_departement: string | null;
  departement: string | null;
  region: string | null;
  date_modification: string | null;
}

export interface RulesSource {
  label: string;
  url: string;
}

export interface RuleSection {
  id: string;
  titre: string;
  resume: string;
  points: string[];
  source_url: string;
}

export interface RulesNational {
  updated_at: string;
  sources: RulesSource[];
  sections: RuleSection[];
}

export interface DetaineeDraft {
  nom: string;
  prenom: string;
  ecrou: string;
}

export const TYPE_CHIPS: { code: string; short: string; label: string }[] = [
  { code: 'ALL', short: 'Tous', label: 'Tous les établissements' },
  { code: 'maison_arret', short: 'MA', label: "Maison d'arrêt" },
  { code: 'centre_penitentiaire', short: 'CP', label: 'Centre pénitentiaire' },
  { code: 'centre_detention', short: 'CD', label: 'Centre de détention' },
  { code: 'maison_centrale', short: 'MC', label: 'Maison centrale' },
  { code: 'csl', short: 'CSL', label: 'Centre de semi-liberté' },
  { code: 'esm', short: 'EPM', label: 'Établissement pour mineurs' },
];

export function getTypeShort(typeCode: string): string {
  switch (typeCode) {
    case 'maison_arret':
      return 'MA';
    case 'centre_penitentiaire':
      return 'CP';
    case 'centre_detention':
      return 'CD';
    case 'maison_centrale':
      return 'MC';
    case 'csl':
      return 'CSL';
    case 'esm':
      return 'EPM';
    default:
      return 'EP';
  }
}

export function getShortDispLabel(dispCode: string | null | undefined): string {
  if (!dispCode) return '';
  return dispCode.replace(/^DISP\s+/i, '');
}
