"""Enrichit l'annuaire officiel avec des données publiques vérifiées :

1. Fiches officielles du Ministère de la Justice (justice.gouv.fr/annuaire/fiche/<slug>)
   via leur balise JSON-LD Organization / PostalAddress.
2. RIB officiels publics publiés par GEPSA (familles.gepsa.fr WP REST API),
   avec extraction texte PDF (`pypdf`) et validation mathématique ISO 13616 mod-97.

Règle stricte :
- Aucun contact, adresse, IBAN ou BIC n'est jamais inventé ou deviné.
- Tout IBAN échouant au contrôle mod-97 est rejeté.
- Tout PDF ambigu ou non rattachable de manière certaine à un unique établissement est ignoré.
"""

from __future__ import annotations

import html
import io
import json
import re
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urljoin

import requests
from pypdf import PdfReader

from scripts.build_directory import (
    DATA_DIR,
    PROCESSED_DIR,
    RIB_CONTRIBUES_PATH,
    extract_place_key,
    normalize_name,
    strip_accents,
    write_json,
)

JUSTICE_BASE = "https://www.justice.gouv.fr"
JUSTICE_FICHE_BASE = f"{JUSTICE_BASE}/annuaire/fiche/"
JUSTICE_SEARCH_URL = f"{JUSTICE_BASE}/annuaire/recherche"
GEPSA_MEDIA_API = "https://familles.gepsa.fr/wp-json/wp/v2/media"

JUSTICE_ENRICHMENT_PATH = DATA_DIR / "justice_gouv_enrichment.json"

MAX_WORKERS = 6
REQUEST_TIMEOUT = 15
USER_AGENT = "annuaire-prisons-fr/1.0 (+https://github.com/claude-mensah/annuaire-prisons-fr)"

_thread_local = threading.local()


def _get_session() -> requests.Session:
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT})
        _thread_local.session = session
    return session


# ---------------------------------------------------------------------------
# Validation IBAN ISO 13616 (mod-97)
# ---------------------------------------------------------------------------


def clean_iban(iban: str | None) -> str:
    """Supprime espaces/tirets et passe en majuscules."""
    if not iban:
        return ""
    return re.sub(r"[^A-Za-z0-9]", "", iban).upper()


def is_valid_iban(iban: str | None) -> bool:
    """Valide un IBAN selon la norme mathématique ISO 13616 (mod 97 == 1)."""
    normalized = clean_iban(iban)
    if not (15 <= len(normalized) <= 34):
        return False
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]+", normalized):
        return False
    # Longueur spécifique France
    if normalized.startswith("FR") and len(normalized) != 27:
        return False
    rearranged = normalized[4:] + normalized[:4]
    numeric_parts = []
    for ch in rearranged:
        if ch.isdigit():
            numeric_parts.append(ch)
        else:
            numeric_parts.append(str(ord(ch) - 55))
    return int("".join(numeric_parts)) % 97 == 1


def format_iban(iban: str) -> str:
    """Formate un IBAN en blocs de 4 caractères."""
    norm = clean_iban(iban)
    return " ".join(norm[i : i + 4] for i in range(0, len(norm), 4))


def normalize_fr_phone(phone: str | None) -> str | None:
    """Convertit un numéro '+33 X XX XX XX XX' en '0X XX XX XX XX' si métropolitain."""
    if not phone:
        return None
    cleaned = phone.strip()
    if not cleaned:
        return None
    digits = re.sub(r"\D", "", cleaned)
    if digits.startswith("33") and len(digits) == 11:
        local = "0" + digits[2:]
        return f"{local[0:2]} {local[2:4]} {local[4:6]} {local[6:8]} {local[8:10]}"
    if len(digits) == 10 and digits.startswith("0"):
        return f"{digits[0:2]} {digits[2:4]} {digits[4:6]} {digits[6:8]} {digits[8:10]}"
    return cleaned


def clean_description(text: str | None) -> str | None:
    """Nettoie une description HTML/JSON-LD du Ministère de la Justice."""
    if not text:
        return None
    decoded = html.unescape(text)
    decoded = re.sub(r"<[^>]+>", " ", decoded)
    decoded = re.sub(r"\s+", " ", decoded).strip()
    if not decoded:
        return None
    return decoded


# ---------------------------------------------------------------------------
# Scraping JSON-LD officiel justice.gouv.fr
# ---------------------------------------------------------------------------


def _slugify_variant(text: str, keep_apostrophe_hyphen: bool = False) -> str:
    """Transforme un texte en slug compatible Drupal / justice.gouv.fr."""
    s = strip_accents(text).lower()
    s = s.replace("’", "'").replace("`", "'")
    # Supprime les parenthèses et leur contenu éventuel
    s = re.sub(r"\([^)]*\)", " ", s)
    if keep_apostrophe_hyphen:
        s = s.replace("'", "-")
    else:
        s = s.replace("'", "")
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s


def generate_justice_slugs(
    nom: str,
    type_code: str,
    commune: str | None = None,
) -> list[str]:
    """Génère une liste ordonnée de slugs candidats pour justice.gouv.fr/annuaire/fiche/<slug>."""
    candidates: list[str] = []

    def _add(slug: str) -> None:
        slug = re.sub(r"-+", "-", slug).strip("-")
        if slug and slug not in candidates:
            candidates.append(slug)

    # 1. Variantes directes du nom officiel
    base_no_apos = _slugify_variant(nom, keep_apostrophe_hyphen=False)
    base_hyphen_apos = _slugify_variant(nom, keep_apostrophe_hyphen=True)
    _add(base_no_apos)
    _add(base_hyphen_apos)

    # 2. Variantes saint/sainte <-> st/ste et cedex
    for b in (base_no_apos, base_hyphen_apos):
        _add(re.sub(r"-cedex(-\d+)?$", "", b))
        _add(re.sub(r"\bsaint-", "st-", b))
        _add(re.sub(r"\bsainte-", "ste-", b))
        _add(re.sub(r"\bst-", "saint-", b))
        _add(re.sub(r"\bste-", "sainte-", b))
        # Retirer "specialise-" dans EPM/ESM
        if "specialise" in b:
            _add(b.replace("-specialise-", "-"))
            _add(b.replace("specialise-", ""))
        # Avec/sans "de-", "du-", "d-", "la-", "le-", "l-"
        _add(re.sub(r"-(de|du|d|la|le|l)-", "-", b))
        # Variante maison-d-arret vs maison-darret
        if "maison-darret" in b:
            _add(b.replace("maison-darret", "maison-d-arret"))
        if "maison-d-arret" in b:
            _add(b.replace("maison-d-arret", "maison-darret"))
        # Variante d'Aix / d'Épinal / etc.
        _add(re.sub(r"-d([aeiouy])", r"-d-\1", b))
        _add(re.sub(r"-l([aeiouy])", r"-l-\1", b))

    # 3. Variantes construites depuis type_code + commune
    type_prefixes = {
        "maison_arret": ["maison-darret", "maison-d-arret"],
        "centre_penitentiaire": ["centre-penitentiaire"],
        "centre_detention": ["centre-de-detention", "centre-detention"],
        "maison_centrale": ["maison-centrale"],
        "csl": ["centre-de-semi-liberte", "centre-semi-liberte"],
        "esm": [
            "etablissement-penitentiaire-pour-mineurs",
            "etablissement-penitentiaire-specialise-pour-mineurs",
        ],
    }
    if commune:
        c_no = _slugify_variant(re.sub(r"\bcedex(\s+\d+)?\b", "", commune, flags=re.I), False)
        c_hy = _slugify_variant(re.sub(r"\bcedex(\s+\d+)?\b", "", commune, flags=re.I), True)
        for prefix in type_prefixes.get(type_code, []):
            for c in (c_no, c_hy):
                if not c:
                    continue
                if c[0] in "aeiouy":
                    _add(f"{prefix}-d{c}")
                    _add(f"{prefix}-d-{c}")
                _add(f"{prefix}-de-{c}")
                _add(f"{prefix}-{c}")
                _add(f"{prefix}-de-la-{c}")
                _add(f"{prefix}-du-{c}")

    return candidates[:14]


def parse_justice_jsonld(page_html: str) -> dict[str, Any] | None:
    """Extrait l'objet JSON-LD Organization / PostalAddress d'une fiche justice.gouv.fr."""
    pattern = re.compile(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.IGNORECASE | re.DOTALL,
    )
    for match in pattern.finditer(page_html):
        raw = match.group(1).strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            continue

        items: list[dict[str, Any]] = []
        if isinstance(payload, dict):
            if "@graph" in payload and isinstance(payload["@graph"], list):
                items.extend(x for x in payload["@graph"] if isinstance(x, dict))
            else:
                items.append(payload)
        elif isinstance(payload, list):
            items.extend(x for x in payload if isinstance(x, dict))

        for item in items:
            if item.get("@type") != "Organization" and "address" not in item:
                continue
            addr = item.get("address")
            if not isinstance(addr, dict):
                continue
            street = (addr.get("streetAddress") or "").strip() or None
            postal_code = (addr.get("postalCode") or "").strip() or None
            locality = (addr.get("addressLocality") or "").strip() or None
            if not any([street, postal_code, locality]):
                continue
            return {
                "name": (item.get("name") or "").strip() or None,
                "streetAddress": street,
                "postalCode": postal_code,
                "addressLocality": locality,
                "telephone": normalize_fr_phone(item.get("telephone")),
                "faxNumber": normalize_fr_phone(item.get("faxNumber")),
                "url": (item.get("url") or "").strip() or None,
                "description": clean_description(item.get("description")),
            }
    return None


def verify_justice_match(est: dict[str, Any], parsed: dict[str, Any]) -> bool:
    """Vérifie que la fiche JSON-LD correspond bien à l'établissement ciblé."""
    est_name = est.get("nom") or ""
    ld_name = parsed.get("name") or ""
    if not ld_name:
        return False

    norm_est = normalize_name(est_name)
    norm_ld = normalize_name(ld_name)
    if norm_est == norm_ld:
        return True

    # Comparaison des mots géographiques distinctifs
    pk_est = set(extract_place_key(est_name).split())
    pk_ld = set(extract_place_key(ld_name).split())
    if pk_est and pk_ld and (pk_est == pk_ld or pk_est.issubset(pk_ld) or pk_ld.issubset(pk_est)):
        # Vérifie que le code postal correspond au département si disponible
        est_dep = (est.get("code_departement") or "").strip()
        ld_cp = (parsed.get("postalCode") or "").strip()
        if est_dep and ld_cp:
            if est_dep in ("2A", "2B"):
                return ld_cp.startswith("20")
            return ld_cp.startswith(est_dep)
        return True

    return False


def _search_justice_urls(nom: str, session: requests.Session) -> list[str]:
    """Fallback via le moteur de recherche officiel de l'annuaire justice.gouv.fr."""
    query = re.sub(r"\([^)]*\)", "", nom).strip()
    url = f"{JUSTICE_SEARCH_URL}?keys={quote_plus(query)}"
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return []
    except requests.RequestException:
        return []
    hrefs = re.findall(r'href=["\'](/annuaire/fiche/[^"\'#?]+)["\']', resp.text)
    seen: list[str] = []
    for href in hrefs:
        full = urljoin(JUSTICE_BASE, href)
        if full not in seen:
            seen.append(full)
        if len(seen) >= 6:
            break
    return seen


def fetch_justice_for_establishment(est: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    """Tente de récupérer la fiche officielle justice.gouv.fr d'un établissement."""
    session = _get_session()
    est_id = est["id"]
    nom = est["nom"]
    type_code = est.get("type_code", "")
    commune = est.get("commune")

    tried: set[str] = set()
    slugs = generate_justice_slugs(nom, type_code, commune)

    for slug in slugs:
        url = f"{JUSTICE_FICHE_BASE}{slug}"
        tried.add(url)
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code != 200 or "ld+json" not in resp.text:
                continue
        except requests.RequestException:
            continue

        parsed = parse_justice_jsonld(resp.text)
        if parsed and verify_justice_match(est, parsed):
            parsed["url"] = parsed.get("url") or url
            parsed["fetched_url"] = url
            parsed["fetched_at"] = datetime.now(timezone.utc).date().isoformat()
            return est_id, parsed

    # Fallback via /annuaire/recherche
    for url in _search_justice_urls(nom, session):
        if url in tried:
            continue
        tried.add(url)
        try:
            resp = session.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code != 200 or "ld+json" not in resp.text:
                continue
        except requests.RequestException:
            continue

        parsed = parse_justice_jsonld(resp.text)
        if parsed and verify_justice_match(est, parsed):
            parsed["url"] = parsed.get("url") or url
            parsed["fetched_url"] = url
            parsed["fetched_at"] = datetime.now(timezone.utc).date().isoformat()
            return est_id, parsed

    return est_id, None


def format_justice_address(entry: dict[str, Any]) -> dict[str, Any] | None:
    """Construit l'objet adresse normalisé depuis une entrée JSON-LD justice.gouv.fr."""
    street = (entry.get("streetAddress") or "").strip() or None
    postal_code = (entry.get("postalCode") or "").strip() or None
    locality = (entry.get("addressLocality") or "").strip() or None
    lignes = [street] if street else []
    ville = " ".join(p for p in [postal_code, locality] if p) or None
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


def enrich_all_justice(establishments: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Récupère en parallèle (max 6 workers) les fiches justice.gouv.fr."""
    print(f"Enrichissement justice.gouv.fr pour {len(establishments)} établissements ({MAX_WORKERS} workers)...")
    results: dict[str, dict[str, Any]] = {}
    missing: list[str] = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(fetch_justice_for_establishment, est): est
            for est in establishments
        }
        done = 0
        for future in as_completed(futures):
            est = futures[future]
            done += 1
            try:
                est_id, parsed = future.result()
            except Exception as exc:
                print(f"  [ERREUR] {est['nom']}: {exc}")
                missing.append(est["nom"])
                continue

            if parsed:
                results[est_id] = parsed
            else:
                missing.append(est["nom"])

            if done % 25 == 0 or done == len(establishments):
                print(f"  Progression : {done}/{len(establishments)} ({len(results)} trouvés)")

    if missing:
        print(f"  Non trouvés sur justice.gouv.fr ({len(missing)}) :")
        for name in sorted(missing):
            print(f"    - {name}")

    write_json(JUSTICE_ENRICHMENT_PATH, results)
    return results


# ---------------------------------------------------------------------------
# Extraction RIB depuis PDFs publics GEPSA (familles.gepsa.fr)
# ---------------------------------------------------------------------------

# Abréviations connues et non ambiguës présentes dans les titres de PDF GEPSA
GEPSA_KNOWN_ALIASES: dict[str, str] = {
    "cp pls": "paris la sante",
    "pls": "paris la sante",
    "la sante": "paris la sante",
    "paris la sante": "paris la sante",
    "mdm": "mont de marsan",
    "beb": "bourg en bresse",
    "baumettes": "marseille",
    "conde": "alencon conde sur sarthe",
    "osny": "osny pontoise",
    "le mans": "mans les croisettes",
    "toulon": "toulon la farlede",
}


def extract_ibans_from_text(text: str) -> tuple[list[str], list[str]]:
    """Extrait tous les IBAN français candidats et les sépare en (valides, rejetés)."""
    # Capture les séquences FR + 2 chiffres + 23 caractères alphanumériques (espaces, tirets ou '/' tolérés)
    pattern = re.compile(
        r"\b(FR\s*\d{2}(?:[\s\-/]*[A-Z0-9]){23})\b",
        re.IGNORECASE,
    )
    valid: list[str] = []
    rejected: list[str] = []
    seen: set[str] = set()
    for match in pattern.finditer(text):
        raw = clean_iban(match.group(1))
        if len(raw) != 27 or raw in seen:
            continue
        seen.add(raw)
        if is_valid_iban(raw):
            valid.append(raw)
        else:
            rejected.append(raw)
    return valid, rejected


def extract_bic_from_text(text: str) -> str | None:
    """Extrait un code BIC français plausible (ex: TRPUFRP1, BDFEFRPPXXX)."""
    # Priorité à une mention explicite près de "BIC"
    m_explicit = re.search(
        r"BIC\s*[:\-]?\s*\b([A-Z]{4}FR[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b",
        text,
        re.IGNORECASE,
    )
    if m_explicit:
        return m_explicit.group(1).upper()
    # Sinon recherche TRPUFRP1 / codes BIC bancaires français
    m_trpu = re.search(r"\b(TRPUFRP1)\b", text, re.IGNORECASE)
    if m_trpu:
        return m_trpu.group(1).upper()
    m_any = re.search(r"\b([A-Z]{4}FR[A-Z0-9]{2}(?:[A-Z0-9]{3})?)\b", text)
    if m_any:
        candidate = m_any.group(1).upper()
        if candidate not in {"FRANCE", "FRANCAIS"}:
            return candidate
    return None


def extract_titulaire_from_text(text: str) -> str | None:
    """Tente d'extraire la ligne titulaire (Régie / Compte nominatif)."""
    for line in text.splitlines():
        clean_line = re.sub(r"\s+", " ", line).strip()
        if not clean_line or len(clean_line) > 120:
            continue
        low = strip_accents(clean_line).lower()
        if any(k in low for k in ("regisseur", "regie des comptes", "compte nominatif", "regie de recettes", "rcn")):
            # Ignore les lignes génériques purement titres
            if len(clean_line) >= 8:
                return clean_line
    return None


def _pdf_text(pdf_bytes: bytes) -> str:
    """Extrait le texte brut d'un PDF via pypdf."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks = []
    for page in reader.pages:
        try:
            chunks.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(chunks)


def _norm_for_match(text: str) -> str:
    s = strip_accents(text).lower()
    s = s.replace("’", "'").replace("`", "'")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _treasury_dept_from_iban(iban: str | None) -> str | None:
    """Pour un compte Trésor Public (banque 10071), extrait le code département du guichet (ex: 10071 75000 -> '75')."""
    norm = clean_iban(iban)
    if len(norm) == 27 and norm.startswith("FR") and norm[4:9] == "10071":
        guichet = norm[9:14]
        if guichet.endswith("000"):
            return guichet[:2]
    return None


def match_pdf_to_establishment(
    title: str,
    filename: str,
    pdf_text: str,
    establishments: list[dict[str, Any]],
    iban: str | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """Rapproche strictement un PDF GEPSA à un UNIQUE établissement.

    Retourne (establishment, reason) ou (None, reason_if_skipped).
    """
    combined_meta = _norm_for_match(f"{title} {filename}")
    combined_text = _norm_for_match(pdf_text)
    iban_dept = _treasury_dept_from_iban(iban)

    # 1. Vérifier les alias connus explicites dans titre/filename ou texte
    hint_places: list[str] = []
    for alias, target in GEPSA_KNOWN_ALIASES.items():
        if re.search(rf"(?:^|\b|rib){re.escape(alias)}(?:\b|\d|$)", combined_meta) or re.search(
            rf"\b{re.escape(alias)}\b", combined_text
        ):
            hint_places.append(target)

    # 2. Scorer chaque établissement sur le titre/filename, le texte du PDF et le code département Trésor Public
    candidates: list[tuple[int, dict[str, Any], str]] = []
    for est in establishments:
        pk = extract_place_key(est["nom"])
        if not pk or len(pk) < 3:
            continue
        commune_pk = extract_place_key(est.get("commune") or "")
        cp = (est.get("code_postal") or "")
        if not cp and isinstance(est.get("adresse"), dict):
            cp = est["adresse"].get("code_postal") or ""
        est_dept = (est.get("code_departement") or "").strip()

        score = 0
        reasons: list[str] = []

        # Correspondance exacte de nom normalisé dans le texte PDF
        norm_est_name = _norm_for_match(est["nom"])
        if norm_est_name and norm_est_name in combined_text:
            score += 10
            reasons.append("nom_exact_texte")

        # Correspondance place_key dans titre/filename (tolère 'rib<ville>')
        if re.search(rf"(?:\b|rib){re.escape(pk)}(?:\b|\d|$)", combined_meta):
            score += 6
            reasons.append("place_meta")
        elif any(h == pk for h in hint_places):
            score += 5
            reasons.append("alias_match")
        elif commune_pk and len(commune_pk) >= 4 and re.search(
            rf"(?:\b|rib){re.escape(commune_pk)}(?:\b|\d|$)", combined_meta
        ):
            score += 4
            reasons.append("commune_meta")

        # Correspondance place_key dans le texte du PDF
        if re.search(rf"\b{re.escape(pk)}\b", combined_text):
            score += 4
            reasons.append("place_texte")
        elif commune_pk and len(commune_pk) >= 4 and re.search(rf"\b{re.escape(commune_pk)}\b", combined_text):
            score += 2
            reasons.append("commune_texte")

        # Correspondance des tokens significatifs de place_key dans le texte
        pk_tokens = set(pk.split())
        if len(pk_tokens) >= 2 and pk_tokens.issubset(set(combined_text.split())):
            score += 4
            reasons.append("tokens_texte")

        # Bonus code postal exact présent dans le texte du PDF
        if cp and re.search(rf"\b{re.escape(cp)}\b", combined_text):
            score += 4
            reasons.append("cp_texte")

        # Vérification forte du code département Trésor Public (10071 XX000)
        if iban_dept and est_dept:
            if est_dept == iban_dept or (est_dept in ("2A", "2B") and iban_dept == "20"):
                score += 4
                reasons.append("dept_iban_ok")
            elif est_dept.isdigit() and len(est_dept) == 2:
                # Contradiction de département : on ne fait JAMAIS confiance à un match contradictoire
                continue

        # Bonus si le type d'établissement apparaît dans le texte PDF
        type_kw = {
            "maison_arret": "maison d arret",
            "centre_penitentiaire": "centre penitentiaire",
            "centre_detention": "centre de detention",
            "maison_centrale": "maison centrale",
            "csl": "semi liberte",
            "esm": "mineurs",
        }.get(est.get("type_code", ""), "")
        if type_kw and type_kw in combined_text:
            score += 2
            reasons.append("type_texte")

        if score >= 8:
            candidates.append((score, est, "+".join(reasons)))

    if not candidates:
        return None, "aucun_match_fiable"

    candidates.sort(key=lambda x: x[0], reverse=True)
    top_score, top_est, top_reason = candidates[0]

    # Refuser toute ambiguïté (ex: deux établissements avec un score trop proche)
    if len(candidates) > 1 and candidates[1][0] >= top_score - 1:
        top_has_strong = ("nom_exact_texte" in top_reason) or ("cp_texte" in top_reason)
        second_has_strong = ("nom_exact_texte" in candidates[1][2]) or ("cp_texte" in candidates[1][2])
        if not (top_has_strong and not second_has_strong):
            tied = f"{top_est['nom']} ({top_score}) vs {candidates[1][1]['nom']} ({candidates[1][0]})"
            return None, f"ambigu: {tied}"

    return top_est, f"score={top_score} ({top_reason})"


def fetch_and_extract_gepsa_ribs(
    establishments: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
    """Récupère les PDFs RIB publics sur familles.gepsa.fr, valide mod-97 et matche."""
    print(f"Récupération de la liste des PDFs RIB sur {GEPSA_MEDIA_API}...")
    session = _get_session()
    resp = session.get(
        GEPSA_MEDIA_API,
        params={"search": "RIB", "per_page": 100},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    items = resp.json()

    pdf_items = []
    for it in items:
        if it.get("mime_type") != "application/pdf":
            continue
        title = html.unescape((it.get("title") or {}).get("rendered") or "")
        source_url = it.get("source_url") or ""
        if "rib" not in title.lower() and "rib" not in source_url.lower():
            continue
        pdf_items.append(
            {
                "id": it.get("id"),
                "date": (it.get("date") or "")[:10],
                "title": title,
                "source_url": source_url,
            }
        )

    # Trier du plus récent au plus ancien
    pdf_items.sort(key=lambda x: x["date"], reverse=True)
    print(f"  {len(pdf_items)} PDFs RIB candidats trouvés (triés du plus récent au plus ancien).")

    today_iso = datetime.now(timezone.utc).date().isoformat()
    matched_ribs: dict[str, dict[str, Any]] = {}
    report: list[dict[str, Any]] = []

    for item in pdf_items:
        url = item["source_url"]
        title = item["title"]
        pub_date = item["date"]
        filename = url.rsplit("/", 1)[-1]

        try:
            r = session.get(url, timeout=REQUEST_TIMEOUT)
            if r.status_code != 200:
                report.append({**item, "status": f"http_{r.status_code}"})
                continue
            text = _pdf_text(r.content)
        except Exception as exc:
            report.append({**item, "status": f"error: {exc}"})
            continue

        if not text.strip():
            report.append({**item, "status": "pdf_sans_texte_scanne"})
            print(f"  [SCAN] {pub_date} | {title} | texte vide (PDF scanné)")
            continue

        valid_ibans, rejected_ibans = extract_ibans_from_text(text)
        if rejected_ibans:
            print(f"  [MOD97 REJET] {pub_date} | {title} | rejetés: {rejected_ibans}")
        if not valid_ibans:
            report.append({**item, "status": "aucun_iban_valide", "rejected": rejected_ibans})
            print(f"  [NO IBAN] {pub_date} | {title}")
            continue

        est, reason = match_pdf_to_establishment(
            title,
            filename,
            text,
            establishments,
            iban=valid_ibans[0] if len(valid_ibans) == 1 else None,
        )
        if not est:
            report.append({**item, "status": f"non_matche: {reason}", "ibans": valid_ibans})
            print(f"  [SKIP] {pub_date} | {title} | {reason}")
            continue

        est_id = est["id"]
        if est_id in matched_ribs:
            # Déjà un PDF plus récent pour cet établissement
            report.append({**item, "status": f"doublon_plus_ancien_ignore ({est['nom']})"})
            print(f"  [OLD]  {pub_date} | {title} -> {est['nom']} (version plus récente conservée)")
            continue

        # Si plusieurs IBAN valides dans le même PDF, on signale et on ne devine pas
        if len(valid_ibans) > 1:
            report.append({**item, "status": f"multiple_ibans: {len(valid_ibans)}", "ibans": valid_ibans})
            print(f"  [MULTI] {pub_date} | {title} -> {est['nom']} ({len(valid_ibans)} IBANs, ignoré par prudence)")
            continue

        iban = format_iban(valid_ibans[0])
        bic = extract_bic_from_text(text)
        titulaire = extract_titulaire_from_text(text) or f"Régisseur des comptes nominatifs — {est['nom']}"
        banque = "Trésor Public" if (bic and bic.startswith("TRPU")) else None

        matched_ribs[est_id] = {
            "titulaire": titulaire,
            "iban": iban,
            "bic": bic,
            "banque": banque,
            "reference_virement": "NOM PRÉNOM - N° ÉCROU",
            "source_url": url,
            "verifie_le": today_iso,
            "notes": f"Source officielle GEPSA (publication {pub_date}) — IBAN validé ISO 13616 mod-97.",
        }
        report.append({**item, "status": "matched", "estab_id": est_id, "estab_nom": est["nom"], "iban": iban, "bic": bic, "reason": reason})
        print(f"  [OK]   {pub_date} | {title} -> {est['nom']} ({reason}) | {iban} | BIC={bic}")

    write_json(RIB_CONTRIBUES_PATH, matched_ribs)
    return matched_ribs, report


def main() -> None:
    """Point d'entrée CLI : enrichissement officiel justice.gouv.fr + GEPSA RIBs."""
    estabs_path = PROCESSED_DIR / "establishments.json"
    if not estabs_path.exists():
        raise FileNotFoundError(
            f"{estabs_path} introuvable. Lancez d'abord `python3 -m scripts.build_directory`."
        )
    establishments = json.loads(estabs_path.read_text(encoding="utf-8"))

    # 1. Enrichissement justice.gouv.fr
    justice_results = enrich_all_justice(establishments)
    print(f"\njustice.gouv.fr : {len(justice_results)} / {len(establishments)} fiches officielles enregistrées dans {JUSTICE_ENRICHMENT_PATH}")

    # Injecter les adresses fraîchement trouvées pour aider le matching code postal des PDFs GEPSA
    for est in establishments:
        j = justice_results.get(est["id"])
        if j and not est.get("adresse"):
            addr = format_justice_address(j)
            if addr:
                est["adresse"] = addr

    # 2. Extraction & validation mod-97 des RIB publics GEPSA
    matched_ribs, rib_report = fetch_and_extract_gepsa_ribs(establishments)
    print(f"\nGEPSA RIBs : {len(matched_ribs)} / {len(establishments)} RIB vérifiés enregistrés dans {RIB_CONTRIBUES_PATH}")


if __name__ == "__main__":
    main()
