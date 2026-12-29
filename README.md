<div align="center">

# Annuaire Prisons FR — `annuaire-prisons-fr`

**Contacts officiels des 188 prisons françaises, des 10 DISP, virement/RIB, permis de visite & courrier — droit au but**

[![CI](https://github.com/claude-mensah/annuaire-prisons-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/claude-mensah/annuaire-prisons-fr/actions/workflows/ci.yml)
[![GitHub Pages](https://github.com/claude-mensah/annuaire-prisons-fr/actions/workflows/pages.yml/badge.svg)](https://claude-mensah.github.io/annuaire-prisons-fr/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Source: Service Public](https://img.shields.io/badge/API-service--public.gouv.fr-000091.svg)](https://api-lannuaire.service-public.fr/)

**[Ouvrir l’annuaire en ligne](https://claude-mensah.github.io/annuaire-prisons-fr/)** · **[Observatoire Carcéral (statistiques)](https://claude-mensah.github.io/prisons-fr-data/)** · **[Contribuer un RIB vérifié](data/README.md)**

<br />

<img src="web/public/og-image.png" alt="Aperçu d'Annuaire Prisons FR — contacts officiels, 10 DISP et démarches" width="100%" />

</div>

---

## Sommaire

* [Pourquoi ce projet ?](#pourquoi-ce-projet-)
* [Ce que vous trouvez en 1 écran](#ce-que-vous-trouvez-en-1-écran)
* [Politique stricte d’exactitude (zéro fausse donnée)](#politique-stricte-dexactitude-zéro-fausse-donnée)
* [Questions fréquentes](#questions-fréquentes)
* [Structure du dépôt](#structure-du-dépôt)
* [Lancer en local](#lancer-en-local)
* [Projets liés](#projets-liés)
* [Sources & Licence](#sources--licence)

---

## Pourquoi ce projet ?

Lorsqu’un proche est incarcéré, trouver une information fiable — **numéro de téléphone, DISP de rattachement, libellé de virement, pièces pour un permis de visite ou règles d’envoi de courrier/colis** — est souvent un parcours du combattant entre PDF dispersés, articles interminables et sites commerciaux.

`annuaire-prisons-fr` est un outil civique **gratuit, sans pub, sans tracking et open source**, pensé pour afficher l’essentiel immédiatement sur desktop comme sur mobile.

---

## Ce que vous trouvez en 1 écran

* **Recherche instantanée & filtres** : par nom d’établissement, ville, département, type (`MA`, `CP`, `CD`, `MC`, `CSL`, `EPM`) ou **DISP**.
* **Fiche établissement en 4 onglets compacts** :
  1. **Contact & DISP** : téléphone cliquable (`tel:`) et copiable en 1 clic, fax, lien officiel `service-public.gouv.fr`, coordonnées de la **DISP** rattachée et badge de densité carcérale issu de `prisons-fr-data`.
  2. **Argent / RIB** : RIB officiel **uniquement s’il est vérifié avec source**, sinon marche à suivre courte + bouton **« Proposer ce RIB vérifié »** (Issue GitHub pré-remplie). Inclut un **générateur local de libellé de virement** (`ECROU 123456 NOM PRENOM`).
  3. **Permis de visite** : distinguo net **Prévenu(e)** vs **Condamné(e)**, checklist courte des pièces justificatives et lien direct vers `penitentiaire.justice.fr`.
  4. **Courrier & Colis** : **modèle d’enveloppe prêt à copier** (synchronisé avec le générateur local) et règles essentielles sur les colis et le linge.
* **Onglet `Les 10 DISP`** : coordonnées officielles et nombre d’établissements rattachés (clic pour filtrer).
* **Onglet `Règles (30 sec)`** : synthèse factuelle des 5 règles nationales (`service-public.gouv.fr/particuliers/vosdroits/F14149` et `oip.org`).

---

## Politique stricte d’exactitude (zéro fausse donnée)

Aucun IBAN/RIB, aucun numéro de téléphone ni aucune adresse n’est inventé ou deviné :

* **188 établissements** et **10/10 DISP** proviennent directement de l’API officielle [`api-lannuaire.service-public.fr`](https://api-lannuaire.service-public.fr/) (Ministère de la Justice).
* **180/188 établissements** sont rattachés à leur DISP et à leur capacité/densité via le projet frère [`prisons-fr-data`](https://github.com/claude-mensah/prisons-fr-data).
* Les RIB vérifiés ajoutés par la communauté dans [`data/rib_contribues.json`](data/rib_contribues.json) exigent obligatoirement un **`source_url` officiel vérifiable** et une date **`verifie_le`**. Un test automatisé (`pytest`) bloque toute entrée non conforme.

---

## Questions fréquentes

* **Comment envoyer de l’argent à un détenu en France ?**  
  Uniquement par virement bancaire sur le RIB officiel de l’établissement, avec le **numéro d’écrou, nom et prénom** dans le libellé.
* **À qui adresser une demande de permis de visite ?**  
  Au **juge d’instruction ou procureur** si la personne est prévenue, ou au **chef d’établissement** si elle est condamnée définitivement.
* **Mes saisies dans le générateur de libellé sont-elles envoyées sur un serveur ?**  
  Non. Tout fonctionne **100 % en local dans votre navigateur** (zéro backend, zéro cookie, zéro analytics).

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

Build de production : `cd web && npm run build`

---

## Projets liés

* **[`prisons-fr-data`](https://github.com/claude-mensah/prisons-fr-data)** ([dashboard live](https://claude-mensah.github.io/prisons-fr-data/)) — pipeline Open Data mensuel automatisé et tableau de bord interactif sur la surpopulation et la densité carcérale en France (`data.gouv.fr`).

---

## Sources & Licence

* **Contacts & DISP** : API Annuaire de l’administration (`api-lannuaire.service-public.fr` — Ministère de la Justice).
* **Règles pratiques** : [service-public.gouv.fr/particuliers/vosdroits/F14149](https://www.service-public.gouv.fr/particuliers/vosdroits/F14149) et [oip.org](https://oip.org/).
* **Code** : Licence [MIT](LICENSE).
