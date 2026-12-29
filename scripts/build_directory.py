"""Construit l'annuaire officiel des établissements pénitentiaires français.

Sources officielles :
- API Annuaire de l'administration (api-lannuaire.service-public.fr)
- API Géo (geo.api.gouv.fr)
- Statistiques de densité pénitentiaire (prisons-fr-data, lecture seule)
- Registre local de RIB vérifiés (data/rib_contribues.json, vide par défaut)

Règle stricte : aucune donnée de contact ni aucun RIB n'est jamais inventé.
"""

from __future__ import annotations

import json
import re
import shutil
import unicodedata
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import requests

API_ANNUAIRE_BASE = (
    "https://api-lannuaire.service-public.fr/api/explore/v2.1/"
    "catalog/datasets/api-lannuaire-administration/records"
)
API_GEO_BASE = "https://geo.api.gouv.fr"

ESTABLISHMENTS_WHERE = (
    'search(pivot, "maison_arret") '
    'OR search(pivot, "centre_penitentiaire") '
    'OR search(pivot, "centre_detention") '
    'OR search(pivot, "maison_centrale") '
    'OR search(pivot, "csl") '
    'OR search(pivot, "esm")'
)
DISPS_WHERE = 'search(nom, "interrégionale des services pénitentiaires")'

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
WEB_DATA_DIR = ROOT_DIR / "web" / "public" / "data"
RIB_CONTRIBUES_PATH = DATA_DIR / "rib_contribues.json"
INFOS_CONTRIBUEES_PATH = DATA_DIR / "infos_contribuees.json"
JUSTICE_ENRICHMENT_PATH = DATA_DIR / "justice_gouv_enrichment.json"
PRISONS_FR_DATA_PATH = (
    ROOT_DIR.parent / "prisons-fr-data" / "data" / "processed" / "establishments_latest.json"
)

REQUEST_TIMEOUT = 30

TYPE_LABELS: dict[str, str] = {
    "maison_arret": "Maison d'arrêt",
    "centre_penitentiaire": "Centre pénitentiaire",
    "centre_detention": "Centre de détention",
    "maison_centrale": "Maison centrale",
    "csl": "Centre de semi-liberté",
    "esm": "Établissement pénitentiaire pour mineurs",
}

TYPE_PREFIX_MAP: dict[str, str] = {
    "ma": "maison_arret",
    "cp": "centre_penitentiaire",
    "cd": "centre_detention",
    "mc": "maison_centrale",
    "csl": "csl",
    "epm": "esm",
    "esm": "esm",
}

# Correspondance entre les codes DISP (prisons-fr-data) et les mots-clés officiels des fiches DISP
DISP_CODE_TO_CITY: dict[str, str] = {
    "DISP BORDEAUX": "bordeaux",
    "DISP DIJON": "dijon",
    "DISP LILLE": "lille",
    "DISP LYON": "lyon",
    "DISP MARSEILLE": "marseille",
    "DISP PARIS": "paris",
    "DISP RENNES": "rennes",
    "DISP STRASBOURG": "strasbourg",
    "DISP TOULOUSE": "toulouse",
    "DSPOM": "outre-mer",
}

# Fallback minimal pour les collectivités d'outre-mer si l'API Géo ne renvoie pas le nom
OVERSEAS_DEPARTMENTS: dict[str, tuple[str, str]] = {
    "971": ("Guadeloupe", "Guadeloupe"),
    "972": ("Martinique", "Martinique"),
    "973": ("Guyane", "Guyane"),
    "974": ("La Réunion", "La Réunion"),
    "975": ("Saint-Pierre-et-Miquelon", "Outre-mer"),
    "976": ("Mayotte", "Mayotte"),
    "977": ("Saint-Barthélemy", "Outre-mer"),
    "978": ("Saint-Martin", "Outre-mer"),
    "986": ("Wallis-et-Futuna", "Outre-mer"),
    "987": ("Polynésie française", "Outre-mer"),
    "988": ("Nouvelle-Calédonie", "Outre-mer"),
}

STOPWORDS = {
    "de", "d", "du", "des", "la", "le", "l", "les", "en", "sur", "sous",
    "maison", "arret", "centre", "penitentiaire", "detention", "centrale",
    "semi", "liberte", "etablissement", "specialise", "pour", "mineurs",
    "quartier", "cedex", "bp", "cs", "et", "a", "au", "aux", "saint", "sainte",
}


def strip_accents(value: str) -> str:
    """Supprime les accents et diacritiques d'une chaîne."""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_name(name: str | None) -> str:
    """Normalise un nom d'établissement pour le rapprochement inter-sources.

    Développe les sigles courants (MA, CP, CD, MC, CSL, EPM/ESM) et nettoie
    accents, apostrophes, tirets et ponctuation.
    """
    if not name:
        return ""
    text = strip_accents(name).lower()
    text = text.replace("’", "'").replace("`", "'")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    tokens = [tok for tok in text.split() if tok]
    if not tokens:
        return ""

    # Développe un éventuel sigle de tête
    first = tokens[0]
    expansions = {
        "ma": ["maison", "arret"],
        "cp": ["centre", "penitentiaire"],
        "cd": ["centre", "detention"],
        "mc": ["maison", "centrale"],
        "csl": ["centre", "semi", "liberte"],
        "epm": ["etablissement", "penitentiaire", "mineurs"],
        "esm": ["etablissement", "penitentiaire", "mineurs"],
    }
    if first in expansions:
        tokens = expansions[first] + tokens[1:]

    # Normalise quelques abréviations usuelles
    replacements = {
        "st": "saint",
        "ste": "sainte",
        "specialise": "",
        "pour": "",
    }
    cleaned = []
    for tok in tokens:
        mapped = replacements.get(tok, tok)
        if mapped:
            cleaned.append(mapped)
    return " ".join(cleaned)


def extract_place_key(name: str | None) -> str:
    """Extrait la partie géographique/distinctive normalisée d'un nom d'établissement."""
    norm = normalize_name(name)
    if not norm:
        return ""
    # Supprime les préfixes d'article et de type
    tokens = [tok for tok in norm.split() if tok not in STOPWORDS]
    # Uniformise les pluriels fréquents ou particules
    return " ".join(tokens)


def infer_type_from_prefix(name: str | None) -> str | None:
    """Déduit le code de type depuis un nom court (ex: 'MA MONTBELIARD')."""
    if not name:
        return None
    first = strip_accents(name).lower().strip().split()[0] if name.strip() else ""
    return TYPE_PREFIX_MAP.get(first)


def parse_json_field(value: Any) -> Any:
    """Parse un champ potentiellement encodé en JSON dans l'API Service-Public."""
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return None
    return None


def _clean_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


def extract_phones(raw: Any) -> list[dict[str, str | None]]:
    """Extrait l'ensemble des numéros de téléphone officiels d'un champ API."""
    parsed = parse_json_field(raw)
    if not isinstance(parsed, list):
        return []
    phones: list[dict[str, str | None]] = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        valeur = _clean_str(item.get("valeur"))
        if valeur:
            phones.append(
                {
                    "valeur": valeur,
                    "description": _clean_str(item.get("description")),
                }
            )
    return phones


def extract_primary_phone(raw: Any) -> str | None:
    """Retourne le premier numéro de téléphone non vide, ou None."""
    phones = extract_phones(raw)
    return phones[0]["valeur"] if phones else None


def _format_single_address(entry: dict[str, Any]) -> dict[str, Any] | None:
    numero_voie = _clean_str(entry.get("numero_voie"))
    complement1 = _clean_str(entry.get("complement1"))
    complement2 = _clean_str(entry.get("complement2"))
    service_distribution = _clean_str(entry.get("service_distribution"))
    code_postal = _clean_str(entry.get("code_postal"))
    nom_commune = _clean_str(entry.get("nom_commune"))
    pays = _clean_str(entry.get("pays"))

    # Certaines fiches DISP placent la rue dans complement2 lorsque numero_voie est vide
    lignes = [part for part in [complement1, numero_voie, complement2, service_distribution] if part]
    ville = " ".join(part for part in [code_postal, nom_commune] if part) or None
    if not lignes and not ville:
        return None

    lat = _parse_float(entry.get("latitude"))
    lon = _parse_float(entry.get("longitude"))

    return {
        "type_adresse": _clean_str(entry.get("type_adresse")),
        "lignes": lignes,
        "code_postal": code_postal,
        "nom_commune": nom_commune,
        "pays": pays,
        "complete": ", ".join(lignes + ([ville] if ville else [])),
        "latitude": lat,
        "longitude": lon,
    }


def _parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        num = float(value)
        if num != num:  # NaN check
            return None
        return num
    except (TypeError, ValueError):
        return None


def extract_address(raw: Any) -> dict[str, Any] | None:
    """Extrait l'adresse physique principale (ou la première disponible)."""
    parsed = parse_json_field(raw)
    if not isinstance(parsed, list) or not parsed:
        return None

    formatted = [
        addr for item in parsed if isinstance(item, dict) and (addr := _format_single_address(item))
    ]
    if not formatted:
        return None

    for addr in formatted:
        if (addr.get("type_adresse") or "").lower() == "adresse":
            return addr
    return formatted[0]


def extract_postal_address(raw: Any) -> dict[str, Any] | None:
    """Extrait l'adresse postale si distincte et renseignée."""
    parsed = parse_json_field(raw)
    if not isinstance(parsed, list):
        return None
    for item in parsed:
        if isinstance(item, dict) and (item.get("type_adresse") or "").lower() == "adresse postale":
            return _format_single_address(item)
    return None


def extract_website(raw: Any) -> str | None:
    """Extrait la première URL de site internet non vide."""
    parsed = parse_json_field(raw)
    if not isinstance(parsed, list):
        return None
    for item in parsed:
        if isinstance(item, dict):
            url = _clean_str(item.get("valeur"))
            if url:
                return url
    return None


def extract_establishment_type(pivot_raw: Any, nom: str | None = None) -> tuple[str, str]:
    """Détermine le code et le libellé de type d'établissement depuis le pivot officiel."""
    parsed = parse_json_field(pivot_raw)
    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, dict):
                t = _clean_str(item.get("type_service_local"))
                if t and t in TYPE_LABELS:
                    return t, TYPE_LABELS[t]

    # Fallback prudent basé uniquement sur l'intitulé officiel
    norm = strip_accents(nom or "").lower()
    if "maison d'arret" in norm or "maison d arret" in norm:
        return "maison_arret", TYPE_LABELS["maison_arret"]
    if "centre penitentiaire" in norm:
        return "centre_penitentiaire", TYPE_LABELS["centre_penitentiaire"]
    if "centre de detention" in norm:
        return "centre_detention", TYPE_LABELS["centre_detention"]
    if "maison centrale" in norm:
        return "maison_centrale", TYPE_LABELS["maison_centrale"]
    if "semi-liberte" in norm or "semi liberte" in norm:
        return "csl", TYPE_LABELS["csl"]
    if "pour mineurs" in norm:
        return "esm", TYPE_LABELS["esm"]
    return "autre", "Établissement pénitentiaire"


def parse_url_location(url_service_public: str | None) -> tuple[str | None, str | None]:
    """Extrait les slugs région / département depuis l'URL lannuaire.service-public.gouv.fr."""
    if not url_service_public:
        return None, None
    match = re.search(r"lannuaire\.service-public\.[a-z.]+/([^/]+)/([^/]+)/", url_service_public)
    if not match:
        return None, None
    region_slug = match.group(1).replace("-", " ").title()
    dept_slug = match.group(2).replace("-", " ").title()
    return region_slug, dept_slug


def fetch_all_records(
    where: str,
    page_size: int = 100,
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Récupère tous les enregistrements correspondant à une requête avec pagination."""
    client = session or requests.Session()
    records: list[dict[str, Any]] = []
    offset = 0
    while True:
        response = client.get(
            API_ANNUAIRE_BASE,
            params={"where": where, "limit": page_size, "offset": offset},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
        batch = payload.get("results") or []
        records.extend(batch)
        total = payload.get("total_count", len(records))
        if not batch or len(records) >= total:
            break
        offset += page_size
    return records


def fetch_geo_maps(session: requests.Session | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Charge les référentiels départements et régions depuis geo.api.gouv.fr."""
    client = session or requests.Session()
    dept_names: dict[str, str] = {}
    region_names: dict[str, str] = {}

    try:
        r_dep = client.get(f"{API_GEO_BASE}/departements", timeout=REQUEST_TIMEOUT)
        r_dep.raise_for_status()
        for item in r_dep.json():
            if item.get("code") and item.get("nom"):
                dept_names[str(item["code"])] = str(item["nom"])
    except requests.RequestException:
        pass

    try:
        r_reg = client.get(f"{API_GEO_BASE}/regions", timeout=REQUEST_TIMEOUT)
        r_reg.raise_for_status()
        for item in r_reg.json():
            if item.get("code") and item.get("nom"):
                region_names[str(item["code"])] = str(item["nom"])
    except requests.RequestException:
        pass

    return dept_names, region_names


def fetch_commune_info(
    code_insee: str | None,
    cache: dict[str, dict[str, str | None]],
    dept_names: dict[str, str],
    region_names: dict[str, str],
    session: requests.Session | None = None,
) -> dict[str, str | None]:
    """Enrichit un code INSEE via geo.api.gouv.fr avec cache mémoire et fallback."""
    if not code_insee:
        return {
            "commune": None,
            "code_departement": None,
            "departement": None,
            "code_region": None,
            "region": None,
        }

    if code_insee in cache:
        return cache[code_insee]

    client = session or requests.Session()
    info: dict[str, str | None] = {
        "commune": None,
        "code_departement": None,
        "departement": None,
        "code_region": None,
        "region": None,
    }

    try:
        resp = client.get(
            f"{API_GEO_BASE}/communes/{code_insee}",
            params={"fields": "nom,codeDepartement,codeRegion", "format": "json"},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            data = resp.json()
            code_dep = _clean_str(data.get("codeDepartement"))
            code_reg = _clean_str(data.get("codeRegion"))
            info["commune"] = _clean_str(data.get("nom"))
            info["code_departement"] = code_dep
            info["code_region"] = code_reg
            if code_dep:
                info["departement"] = dept_names.get(code_dep) or (
                    OVERSEAS_DEPARTMENTS[code_dep][0] if code_dep in OVERSEAS_DEPARTMENTS else None
                )
            if code_reg:
                info["region"] = region_names.get(code_reg) or (
                    OVERSEAS_DEPARTMENTS[code_reg][1] if code_reg in OVERSEAS_DEPARTMENTS else None
                )
    except requests.RequestException:
        pass

    # Fallback minimal sur préfixe code INSEE
    if not info["code_departement"] and len(code_insee) >= 3:
        prefix = code_insee[:3] if code_insee.startswith(("97", "98")) else code_insee[:2]
        info["code_departement"] = prefix
        if prefix in OVERSEAS_DEPARTMENTS:
            info["departement"], info["region"] = OVERSEAS_DEPARTMENTS[prefix]
        elif prefix in dept_names:
            info["departement"] = dept_names[prefix]

    cache[code_insee] = info
    return info


def classify_disp_code(disp_nom: str) -> str:
    """Associe le libellé officiel d'une DISP à son code court (ex: DISP DIJON, DSPOM)."""
    norm = strip_accents(disp_nom).lower()
    for code, keyword in DISP_CODE_TO_CITY.items():
        if keyword in norm:
            return code
    return disp_nom.upper()


def build_disps(
    raw_disps: list[dict[str, Any]],
    geo_cache: dict[str, dict[str, str | None]],
    dept_names: dict[str, str],
    region_names: dict[str, str],
    session: requests.Session | None = None,
) -> list[dict[str, Any]]:
    """Transforme les fiches officielles des 10 DISP en schéma normalisé."""
    disps: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for rec in raw_disps:
        rec_id = _clean_str(rec.get("id"))
        nom = _clean_str(rec.get("nom"))
        if not rec_id or not nom or rec_id in seen_ids:
            continue
        seen_ids.add(rec_id)

        code_insee = _clean_str(rec.get("code_insee_commune"))
        geo = fetch_commune_info(code_insee, geo_cache, dept_names, region_names, session=session)
        adresse = extract_address(rec.get("adresse"))
        adresse_postale = extract_postal_address(rec.get("adresse"))
        region_fallback, dept_fallback = parse_url_location(_clean_str(rec.get("url_service_public")))

        disps.append(
            {
                "id": rec_id,
                "code": classify_disp_code(nom),
                "nom": nom,
                "telephone": extract_primary_phone(rec.get("telephone")),
                "telephones": extract_phones(rec.get("telephone")),
                "telecopie": _clean_str(rec.get("telecopie")),
                "email": _clean_str(rec.get("adresse_courriel")),
                "site_internet": extract_website(rec.get("site_internet")),
                "url_service_public": _clean_str(rec.get("url_service_public")),
                "adresse": adresse,
                "adresse_postale": adresse_postale,
                "code_insee_commune": code_insee,
                "commune": (adresse or {}).get("nom_commune") or geo["commune"],
                "code_departement": geo["code_departement"],
                "departement": geo["departement"] or dept_fallback,
                "region": geo["region"] or region_fallback,
                "date_modification": _clean_str(rec.get("date_modification_datetime"))
                or _clean_str(rec.get("date_modification")),
            }
        )

    disps.sort(key=lambda d: d["code"])
    return disps


def load_prisons_fr_data(path: Path = PRISONS_FR_DATA_PATH) -> list[dict[str, Any]]:
    """Charge et agrège les statistiques de densité par établissement (lecture seule)."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        raw_rows = json.load(fh)
    if not isinstance(raw_rows, list):
        return []

    aggregated: dict[tuple[str, str], dict[str, Any]] = {}
    for row in raw_rows:
        if not isinstance(row, dict):
            continue
        disp_code = _clean_str(row.get("disp"))
        etab_name = _clean_str(row.get("etablissement"))
        if not disp_code or not etab_name:
            continue

        key = (disp_code, etab_name)
        entry = aggregated.setdefault(
            key,
            {
                "disp_code": disp_code,
                "etablissement": etab_name,
                "norm_name": normalize_name(etab_name),
                "place_key": extract_place_key(etab_name),
                "type_hint": infer_type_from_prefix(etab_name),
                "capacite_operationnelle": 0,
                "detenus": 0,
                "quartiers": [],
            },
        )
        cap = row.get("capacite_operationnelle")
        det = row.get("detenus")
        if isinstance(cap, (int, float)):
            entry["capacite_operationnelle"] += int(cap)
        if isinstance(det, (int, float)):
            entry["detenus"] += int(det)
        q = _clean_str(row.get("quartier"))
        if q and q not in entry["quartiers"]:
            entry["quartiers"].append(q)

    result: list[dict[str, Any]] = []
    for entry in aggregated.values():
        cap = entry["capacite_operationnelle"]
        det = entry["detenus"]
        entry["densite_pct"] = round((det / cap) * 100, 1) if cap > 0 else None
        result.append(entry)
    return result


def match_establishment_to_stats(
    nom: str,
    type_code: str,
    commune: str | None,
    stats_records: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Rapproche un établissement officiel avec une entrée agrégée de prisons-fr-data."""
    if not stats_records:
        return None

    target_norm = normalize_name(nom)
    target_place = extract_place_key(nom)
    commune_place = extract_place_key(commune) if commune else ""

    # 1. Correspondance exacte sur le nom normalisé
    for rec in stats_records:
        if rec["norm_name"] == target_norm:
            return rec

    # 2. Score combiné (place_key + bonus type + bonus commune)
    best_rec: dict[str, Any] | None = None
    best_score = 0.0

    target_tokens = set(target_place.split())
    for rec in stats_records:
        rec_place = rec["place_key"]
        rec_tokens = set(rec_place.split())
        if not target_tokens or not rec_tokens:
            continue

        # Comparaison principale sur le nom géographique
        seq_ratio = SequenceMatcher(None, target_place, rec_place).ratio()
        overlap = len(target_tokens & rec_tokens) / max(len(target_tokens), len(rec_tokens))
        score = max(seq_ratio, overlap)

        # Bonus / léger ajustement sur la concordance de type
        if rec.get("type_hint") and rec["type_hint"] == type_code:
            score += 0.08
        elif rec.get("type_hint") and rec["type_hint"] != type_code:
            # Certaines structures ont changé de statut (ex: MA -> CP), on pénalise légèrement
            score -= 0.06

        # Bonus si la commune officielle correspond
        if commune_place and (commune_place == rec_place or commune_place in rec_tokens):
            score += 0.05

        # Garde-fou : rejeter si aucun mot commun et similarité faible
        if not (target_tokens & rec_tokens) and seq_ratio < 0.85:
            continue

        if score > best_score:
            best_score = score
            best_rec = rec

    if best_rec and best_score >= 0.84:
        return best_rec
    return None


def is_valid_iban(iban: str | None) -> bool:
    """Valide un IBAN selon la norme mathématique ISO 13616 (mod 97 == 1)."""
    if not iban:
        return False
    normalized = re.sub(r"[^A-Za-z0-9]", "", iban).upper()
    if not (15 <= len(normalized) <= 34):
        return False
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", normalized):
        return False
    if normalized.startswith("FR") and len(normalized) != 27:
        return False
    rearranged = normalized[4:] + normalized[:4]
    numeric = "".join(ch if ch.isdigit() else str(ord(ch) - 55) for ch in rearranged)
    return int(numeric) % 97 == 1


def load_justice_enrichment(path: Path = JUSTICE_ENRICHMENT_PATH) -> dict[str, dict[str, Any]]:
    """Charge le cache d'enrichissement officiel justice.gouv.fr."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def _format_justice_address(entry: dict[str, Any]) -> dict[str, Any] | None:
    """Formate l'adresse issue du JSON-LD officiel justice.gouv.fr."""
    street = _clean_str(entry.get("streetAddress"))
    postal_code = _clean_str(entry.get("postalCode"))
    locality = _clean_str(entry.get("addressLocality"))
    lignes = [street] if street else []
    ville = " ".join(part for part in [postal_code, locality] if part) or None
    if not lignes and not ville:
        return None
    full = ", ".join(lignes + ([ville] if ville else []))
    return {
        "lignes": lignes,
        "code_postal": postal_code,
        "commune": locality,
        "full": full,
        # Alias conservés pour compatibilité avec l'interface web existante
        "type_adresse": "Adresse officielle",
        "nom_commune": locality,
        "pays": "France",
        "complete": full,
        "latitude": None,
        "longitude": None,
    }


def load_contributed_ribs(path: Path = RIB_CONTRIBUES_PATH) -> dict[str, dict[str, Any]]:
    """Charge et valide les RIB vérifiés contribués dans data/rib_contribues.json."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        return {}

    validated: dict[str, dict[str, Any]] = {}
    for estab_id, entry in data.items():
        if not isinstance(entry, dict):
            continue
        iban = _clean_str(entry.get("iban"))
        source_url = _clean_str(entry.get("source_url"))
        verifie_le = _clean_str(entry.get("verifie_le"))
        # N'accepte aucune entrée sans source vérifiable, date et IBAN valide mod-97
        if not iban or not source_url or not verifie_le or not is_valid_iban(iban):
            continue
        validated[str(estab_id)] = {
            "titulaire": _clean_str(entry.get("titulaire")),
            "iban": iban,
            "bic": _clean_str(entry.get("bic")),
            "banque": _clean_str(entry.get("banque")),
            "reference_virement": _clean_str(entry.get("reference_virement")),
            "source_url": source_url,
            "verifie_le": verifie_le,
            "notes": _clean_str(entry.get("notes")),
        }
    return validated


def build_establishments(
    raw_records: list[dict[str, Any]],
    disps: list[dict[str, Any]],
    stats_records: list[dict[str, Any]],
    contributed_ribs: dict[str, dict[str, Any]],
    geo_cache: dict[str, dict[str, str | None]],
    dept_names: dict[str, str],
    region_names: dict[str, str],
    session: requests.Session | None = None,
    justice_enrichment: dict[str, dict[str, Any]] | None = None,
    contributed_infos: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Construit la liste normalisée et enrichie des établissements pénitentiaires."""
    disp_by_code = {d["code"]: d for d in disps}
    justice_map = justice_enrichment or {}
    establishments: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for rec in raw_records:
        if rec.get("partenaire") != "ministere_justice":
            continue
        pivot_str = json.dumps(rec.get("pivot")) if not isinstance(rec.get("pivot"), str) else rec["pivot"]
        if "point_justice" in (pivot_str or ""):
            continue

        rec_id = _clean_str(rec.get("id"))
        nom = _clean_str(rec.get("nom"))
        if not rec_id or not nom or rec_id in seen_ids:
            continue
        seen_ids.add(rec_id)

        type_code, type_label = extract_establishment_type(rec.get("pivot"), nom)
        code_insee = _clean_str(rec.get("code_insee_commune"))
        geo = fetch_commune_info(code_insee, geo_cache, dept_names, region_names, session=session)
        adresse = extract_address(rec.get("adresse"))
        adresse_postale = extract_postal_address(rec.get("adresse"))
        region_fallback, dept_fallback = parse_url_location(_clean_str(rec.get("url_service_public")))

        # Enrichissement officiel justice.gouv.fr (JSON-LD)
        j_info = justice_map.get(rec_id) or {}
        if not adresse and j_info:
            adresse = _format_justice_address(j_info)
        elif adresse and "commune" not in adresse:
            adresse["commune"] = adresse.get("nom_commune")
            adresse["full"] = adresse.get("complete")

        telephone = extract_primary_phone(rec.get("telephone"))
        telephones = extract_phones(rec.get("telephone"))
        j_tel = _clean_str(j_info.get("telephone"))
        if not telephone and j_tel:
            telephone = j_tel
            if not telephones:
                telephones = [{"valeur": j_tel, "description": "justice.gouv.fr"}]

        telecopie = _clean_str(rec.get("telecopie")) or _clean_str(j_info.get("faxNumber"))
        url_justice = _clean_str(j_info.get("url"))
        description = _clean_str(j_info.get("description"))

        commune = geo["commune"] or (adresse or {}).get("commune") or (adresse or {}).get("nom_commune")
        stats = match_establishment_to_stats(nom, type_code, commune, stats_records)
        disp_code = stats["disp_code"] if stats else None
        disp = disp_by_code.get(disp_code) if disp_code else None
        rib = contributed_ribs.get(rec_id)
        extra = (contributed_infos or {}).get(rec_id) or {}

        # Backfill phone/address strictly when absent from official APIs
        if not telephone and extra.get("telephone_fallback"):
            telephone = _clean_str(extra.get("telephone_fallback"))
            if telephone and not telephones:
                telephones = [{"valeur": telephone, "description": "complément vérifié"}]
        if not adresse and extra.get("adresse_fallback"):
            addr_fb = _clean_str(extra.get("adresse_fallback"))
            if addr_fb:
                adresse = {
                    "type_adresse": "postale",
                    "lignes": [addr_fb],
                    "code_postal": None,
                    "nom_commune": commune,
                    "commune": commune,
                    "pays": "France",
                    "complete": addr_fb,
                    "full": addr_fb,
                    "latitude": None,
                    "longitude": None,
                }

        establishments.append(
            {
                "id": rec_id,
                "nom": nom,
                "type_code": type_code,
                "type_label": type_label,
                "telephone": telephone,
                "telephones": telephones,
                "telecopie": telecopie,
                "email": _clean_str(rec.get("adresse_courriel")),
                "adresse": adresse,
                "adresse_postale": adresse_postale,
                "site_internet": extract_website(rec.get("site_internet")),
                "url_service_public": _clean_str(rec.get("url_service_public")),
                "url_justice": url_justice,
                "description": description,
                "parloir_telephone": _clean_str(extra.get("parloir_telephone")),
                "parloir_horaires": _clean_str(extra.get("parloir_horaires")),
                "spip": _clean_str(extra.get("spip")),
                "chef_etablissement": _clean_str(extra.get("chef_etablissement")),
                "code_insee_commune": code_insee,
                "commune": commune,
                "code_departement": geo["code_departement"],
                "departement": geo["departement"] or dept_fallback,
                "region": geo["region"] or region_fallback,
                "disp_code": disp_code,
                "disp_nom": disp["nom"] if disp else None,
                "disp_telephone": disp["telephone"] if disp else None,
                "disp_email": disp["email"] if disp else None,
                "disp_url": disp["url_service_public"] if disp else None,
                "capacite_operationnelle": stats["capacite_operationnelle"] if stats else None,
                "detenus": stats["detenus"] if stats else None,
                "densite_pct": stats["densite_pct"] if stats else None,
                "rib": rib if rib else None,
                "date_modification": _clean_str(rec.get("date_modification_datetime"))
                or _clean_str(rec.get("date_modification")),
            }
        )

    establishments.sort(key=lambda e: (e["code_departement"] or "ZZZ", e["nom"]))
    return establishments


def build_rules_national() -> dict[str, Any]:
    """Retourne les règles nationales factuelles et concises issues de sources officielles."""
    return {
        "updated_at": datetime.now(timezone.utc).date().isoformat(),
        "sources": [
            {
                "label": "Service-Public.gouv.fr — Personne détenue : droit de visite, courrier, argent, téléphone",
                "url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F14149",
            },
            {
                "label": "Observatoire International des Prisons (OIP) — Guide du prisonnier",
                "url": "https://oip.org",
            },
        ],
        "sections": [
            {
                "id": "argent",
                "titre": "Argent & virement (compte nominatif)",
                "resume": (
                    "L'envoi d'argent s'effectue par virement bancaire vers le compte nominatif de "
                    "l'établissement (RIB à demander directement au greffe ou à la régie des comptes "
                    "nominatifs). Les espèces et les mandats cash sont interdits."
                ),
                "points": [
                    "Indiquer obligatoirement le nom, prénom et numéro d'écrou de la personne détenue en libellé.",
                    "Ne jamais utiliser un RIB non vérifié ou transmis par une source non officielle.",
                    "Les sommes versées alimentent la part disponible (achats en cantine), la part réservée aux parties civiles et la part pécule.",
                ],
                "source_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F14149",
            },
            {
                "id": "permis_visite",
                "titre": "Permis de visite (parloir)",
                "resume": (
                    "L'accès au parloir nécessite un permis de visite préalable. L'autorité compétente "
                    "dépend du statut pénal de la personne détenue."
                ),
                "points": [
                    "Personne prévenue (en attente de jugement) : demande à adresser au juge d'instruction ou au procureur de la République chargé du dossier.",
                    "Personne condamnée (définitivement) : demande à adresser au chef de l'établissement pénitentiaire.",
                    "Pièces usuelles : formulaire Cerfa n°13960*02, pièce d'identité, 2 photos d'identité et justificatif de lien familial le cas échéant.",
                ],
                "source_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F14149",
            },
            {
                "id": "courrier",
                "titre": "Courrier",
                "resume": (
                    "Les personnes détenues peuvent envoyer et recevoir des lettres sans limitation de "
                    "nombre ni de longueur, sous réserve des règles de sécurité et d'instruction."
                ),
                "points": [
                    "Faire figurer lisiblement le nom, le prénom et le numéro d'écrou sur l'enveloppe.",
                    "Le courrier entrant et sortant peut être lu et contrôlé par l'administration, sauf exceptions protégées (avocat, autorités judiciaires, Contrôleur général des lieux de privation de liberté, etc.).",
                    "Pour une personne prévenue, le juge d'instruction peut interdire la correspondance ou soumettre son contrôle.",
                ],
                "source_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F14149",
            },
            {
                "id": "colis_linge",
                "titre": "Colis & linge",
                "resume": (
                    "L'envoi libre de colis alimentaires ou d'objets par la poste est interdit. "
                    "L'apport ou l'envoi de linge et de vêtements est encadré par chaque établissement."
                ),
                "points": [
                    "Les dépôts de linge (lors des parloirs ou par colis autorisé) sont contrôlés et doivent respecter les listes d'articles autorisés propres à l'établissement.",
                    "Pour les objets particuliers (livres, lunettes, matériel autorisé), vérifier les modalités auprès de l'établissement ou de la DISP de rattachement.",
                ],
                "source_url": "https://oip.org",
            },
            {
                "id": "telephone",
                "titre": "Téléphone",
                "resume": (
                    "Les personnes détenues ne peuvent pas détenir de téléphone portable. Les appels "
                    "sortants passent par les téléphones autorisés en détention vers une liste de numéros validés."
                ),
                "points": [
                    "Un proche ne peut pas appeler directement une personne détenue : c'est elle qui appelle.",
                    "Le numéro appelé doit être préalablement inscrit et validé (avec justificatif d'identité/facture) ; pour les prévenus, l'accord de l'autorité judiciaire est requis.",
                ],
                "source_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F14149",
            },
        ],
    }


def write_json(path: Path, data: Any) -> None:
    """Écrit un fichier JSON UTF-8 strictement valide (sans NaN/Infinity)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2, allow_nan=False)
        fh.write("\n")


def sync_to_web(src_dir: Path = PROCESSED_DIR, dst_dir: Path = WEB_DATA_DIR) -> list[str]:
    """Copie tous les fichiers JSON traités vers web/public/data/."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for item in sorted(src_dir.glob("*.json")):
        shutil.copy2(item, dst_dir / item.name)
        copied.append(item.name)
    return copied


def main() -> None:
    """Point d'entrée CLI : récupère, enrichit, écrit et synchronise les données."""
    session = requests.Session()
    session.headers.update({"User-Agent": "annuaire-prisons-fr/1.0 (+https://github.com)"})

    print("1. Récupération des référentiels géographiques (geo.api.gouv.fr)...")
    dept_names, region_names = fetch_geo_maps(session=session)
    geo_cache: dict[str, dict[str, str | None]] = {}

    print("2. Récupération des 10 DISP (api-lannuaire.service-public.fr)...")
    raw_disps = fetch_all_records(DISPS_WHERE, page_size=20, session=session)
    disps = build_disps(raw_disps, geo_cache, dept_names, region_names, session=session)

    print("3. Récupération des établissements pénitentiaires...")
    raw_estabs = fetch_all_records(ESTABLISHMENTS_WHERE, page_size=100, session=session)

    print("4. Chargement optionnel de prisons-fr-data (lecture seule), justice_gouv_enrichment.json, rib_contribues.json et infos_contribuees.json...")
    stats_records = load_prisons_fr_data(PRISONS_FR_DATA_PATH)
    justice_enrichment = load_justice_enrichment(JUSTICE_ENRICHMENT_PATH)
    contributed_ribs = load_contributed_ribs(RIB_CONTRIBUES_PATH)
    contributed_infos: dict[str, dict[str, Any]] = {}
    if INFOS_CONTRIBUEES_PATH.exists():
        with INFOS_CONTRIBUEES_PATH.open(encoding="utf-8") as fh:
            raw_infos = json.load(fh)
            if isinstance(raw_infos, dict):
                contributed_infos = raw_infos

    print("5. Construction et enrichissement des fiches...")
    establishments = build_establishments(
        raw_estabs,
        disps,
        stats_records,
        contributed_ribs,
        geo_cache,
        dept_names,
        region_names,
        session=session,
        justice_enrichment=justice_enrichment,
        contributed_infos=contributed_infos,
    )
    rules_national = build_rules_national()

    type_counts: dict[str, int] = {}
    for est in establishments:
        type_counts[est["type_code"]] = type_counts.get(est["type_code"], 0) + 1

    metadata = {
        "source_api": API_ANNUAIRE_BASE,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "counts": {
            "establishments": len(establishments),
            "disps": len(disps),
            "with_phone": sum(1 for e in establishments if e["telephone"]),
            "with_fax": sum(1 for e in establishments if e["telecopie"]),
            "with_email": sum(1 for e in establishments if e["email"]),
            "with_address": sum(1 for e in establishments if e["adresse"]),
            "with_url_justice": sum(1 for e in establishments if e["url_justice"]),
            "with_description": sum(1 for e in establishments if e["description"]),
            "with_parloir_phone": sum(1 for e in establishments if e["parloir_telephone"]),
            "with_parloir_hours": sum(1 for e in establishments if e["parloir_horaires"]),
            "with_spip": sum(1 for e in establishments if e["spip"]),
            "with_capacity": sum(1 for e in establishments if e["capacite_operationnelle"] is not None),
            "by_type": dict(sorted(type_counts.items())),
        },
        "matched_disp_count": sum(1 for e in establishments if e["disp_code"]),
        "verified_rib_count": sum(1 for e in establishments if e["rib"]),
    }

    print("6. Écriture des JSON dans data/processed/...")
    write_json(PROCESSED_DIR / "establishments.json", establishments)
    write_json(PROCESSED_DIR / "disps.json", disps)
    write_json(PROCESSED_DIR / "rules_national.json", rules_national)
    write_json(PROCESSED_DIR / "metadata.json", metadata)

    print("7. Synchronisation vers web/public/data/...")
    copied = sync_to_web(PROCESSED_DIR, WEB_DATA_DIR)

    print("\nRésumé :")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(f"Fichiers copiés vers web/public/data/ : {', '.join(copied)}")


if __name__ == "__main__":
    main()
