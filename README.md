# Annuaire Prisons FR — `annuaire-prisons-fr`

[![CI](https://github.com/claude-mensah/annuaire-prisons-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/claude-mensah/annuaire-prisons-fr/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Annuaire civique **open source, rapide et droit au but** pour accéder en quelques secondes aux coordonnées officielles des établissements pénitentiaires français, aux 10 Directions interrégionales (DISP), aux règles d’envoi d’argent/courrier et aux démarches de permis de visite — **sans murs de texte ni défilement interminable**.

> **Application en ligne (GitHub Pages)** : [claude-mensah.github.io/annuaire-prisons-fr](https://claude-mensah.github.io/annuaire-prisons-fr/)  
> **Projet complémentaire (données & surpopulation)** : [Observatoire Carcéral (`prisons-fr-data`)](https://claude-mensah.github.io/prisons-fr-data/)

---

## Ce que propose l’outil

* **Recherche instantanée & vue partagée (desktop)** : recherche par nom, ville, département ou code, filtres par type (`MA`, `CP`, `CD`, `MC`, `CSL`, `EPM`) et par DISP.
* **Fiche établissement en 4 onglets compacts** :
  1. **Contact & DISP** : téléphone cliquable (`tel:`) et copiable en 1 clic, fax, adresse/email (quand publiés), lien officiel `service-public.gouv.fr`, rattachement **DISP** avec ses coordonnées directes.
  2. **Argent / RIB** : affichage du RIB **uniquement s’il est sourcé et vérifié** (zéro donnée inventée), sinon procédure claire en 3 étapes + bouton **« Proposer ce RIB vérifié »** (Issue GitHub pré-remplie). Inclut un **générateur local de libellé de virement** (`ECROU 123456 NOM PRENOM`).
  3. **Permis de visite** : distinguo clair **Prévenu** vs **Condamné**, checklist courte des pièces justificatives et lien direct vers `penitentiaire.justice.fr`.
  4. **Courrier & Colis** : **format d’enveloppe prêt à copier** (synchronisé avec le générateur local) et rappel synthétique des règles colis/linge.
* **Les 10 DISP** : coordonnées officielles et nombre d’établissements rattachés (clic pour filtrer).
* **Règles (30 sec)** : synthèse factuelle des règles nationales (`service-public.gouv.fr/particuliers/vosdroits/F14149` et `oip.org`).

---

## Politique stricte d’exactitude (zéro fausse donnée)

Aucune coordonnée bancaire (RIB/IBAN/BIC), aucun numéro de téléphone ni aucune adresse n’est inventée ou devinée :

* Les coordonnées de base proviennent directement de l’**API officielle de l’Annuaire de l’administration** (`api-lannuaire.service-public.fr`).
* Le rattachement DISP et les indicateurs de capacité/densité sont enrichis depuis le projet frère [`prisons-fr-data`](https://github.com/claude-mensah/prisons-fr-data) (données `data.gouv.fr`).
* Les RIB communautaires sont stockés dans [`data/rib_contribues.json`](data/rib_contribues.json) et exigent obligatoirement un `source_url` officiel vérifiable et une date de vérification (`verifie_le`). Voir [`data/README.md`](data/README.md).

---

## Structure du dépôt

```text
annuaire-prisons-fr/
├── .github/
│   ├── ISSUE_TEMPLATE/contribuer-rib.yml   # Modèle de soumission d'un RIB vérifié
│   └── workflows/
│       ├── ci.yml                          # Tests Python & build Vite
│       └── pages.yml                       # Déploiement continu GitHub Pages
├── data/
│   ├── rib_contribues.json                 # Contributions vérifiées (vide par défaut)
│   ├── processed/                          # JSON propres (establishments, disps, rules_national)
│   └── README.md                           # Schéma et guide de contribution
├── scripts/build_directory.py              # Extraction & enrichissement depuis les API publiques
├── tests/test_directory.py                 # Tests qualité & vérification zéro faux IBAN
└── web/                                    # Interface React + Vite + TypeScript + Tailwind
```

---

## Lancer en local

```bash
# 1. Reconstruire les données depuis l'API officielle
pip install -r requirements.txt
python -m scripts.build_directory
pytest -v

# 2. Lancer l'interface web
cd web
npm install
npm run dev
```

---

## Sources & Licence

* **Contacts & DISP** : API Annuaire de l’administration (`api-lannuaire.service-public.fr` — Ministère de la Justice).
* **Capacités & densités** : `prisons-fr-data` (Ministère de la Justice / DGAP via `data.gouv.fr`).
* **Code** : Licence [MIT](LICENSE).
