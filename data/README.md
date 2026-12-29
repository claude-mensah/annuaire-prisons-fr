# Données — Annuaire des prisons de France

Ce dossier contient les données officielles agrégées par `scripts/build_directory.py` ainsi que le registre collaboratif des RIB vérifiés (`rib_contribues.json`).

## Règle stricte d'intégrité

- **Aucune donnée inventée** : aucun IBAN, RIB, BIC, numéro de téléphone, courriel ou adresse postale n'est jamais deviné ou fabriqué.
- Toutes les coordonnées présentes dans `data/processed/` proviennent directement de l'API officielle `api-lannuaire.service-public.fr` (ou valent `null` si non renseignées par l'administration).
- Le fichier `rib_contribues.json` est initialisé à `{}` (aucun RIB fictif).

## Fichiers générés (`data/processed/`)

Exécuter `python3 -m scripts.build_directory` génère les fichiers suivants et les synchronise vers `web/public/data/` :

- `establishments.json` : liste des établissements pénitentiaires (MA, CP, CD, MC, CSL, ESM) enrichis avec commune, département, région, DISP de rattachement et, lorsqu'une correspondance propre est établie avec `prisons-fr-data`, capacité opérationnelle, nombre de détenus et densité.
- `disps.json` : les 10 directions interrégionales des services pénitentiaires (DISP / Outre-mer).
- `rules_national.json` : repères factuels nationaux (virement/compte nominatif, permis de visite prévenu/condamné, courrier, colis/linge, téléphone) sourcés depuis Service-Public et l'OIP.
- `metadata.json` : date de génération, source API et compteurs de qualité/couverture.

## Contribuer un RIB vérifié (`data/rib_contribues.json`)

Le fichier `data/rib_contribues.json` est un objet JSON indexé par l'identifiant officiel `id` de l'établissement (UUID présent dans `data/processed/establishments.json`).

### Schéma obligatoire par établissement

```json
{
  "<id-officiel-etablissement>": {
    "titulaire": "Régisseur des comptes nominatifs — <Nom exact de l'établissement>",
    "iban": "FR76...",
    "bic": "TRPUFRP1",
    "banque": "Trésor Public",
    "reference_virement": "NOM PRÉNOM - N° ÉCROU",
    "source_url": "https://www.justice.gouv.fr/...",
    "verifie_le": "2026-12-29",
    "notes": "Optionnel : précision issue de la source officielle."
  }
}
```

### Champs requis

| Champ | Obligatoire | Description |
| --- | --- | --- |
| `iban` | Oui | IBAN exact tel que publié sur un document officiel de l'administration pénitentiaire. |
| `source_url` | Oui | URL publique officielle (ou lien vers un document officiel publié) permettant la vérification indépendante. |
| `verifie_le` | Oui | Date de vérification au format ISO `AAAA-MM-JJ`. |
| `titulaire` | Recommandé | Intitulé exact du compte tel que fourni par l'établissement. |
| `bic` | Recommandé | Code BIC exact si indiqué sur la source. |
| `banque` | Non | Nom de l'établissement bancaire / Trésor Public. |
| `reference_virement` | Non | Consigne de libellé publiée par l'établissement. |
| `notes` | Non | Précision factuelle supplémentaire. |

Les entrées ne comportant pas `iban`, `source_url` et `verifie_le` ne sont pas fusionnées lors de la construction de l'annuaire.
