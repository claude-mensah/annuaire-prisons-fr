"""Tests unitaires et d'intégrité pour l'annuaire des prisons françaises."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.build_directory import (
    DATA_DIR,
    PROCESSED_DIR,
    RIB_CONTRIBUES_PATH,
    WEB_DATA_DIR,
    extract_address,
    extract_establishment_type,
    extract_place_key,
    extract_primary_phone,
    extract_website,
    is_valid_iban,
    load_contributed_ribs,
    match_establishment_to_stats,
    normalize_name,
    parse_json_field,
)


def test_normalize_name_expands_prefixes_and_strips_accents() -> None:
    assert normalize_name("MA MONTBELIARD") == "maison arret montbeliard"
    assert normalize_name("Maison d'arrêt de Montbéliard") == "maison d arret de montbeliard"
    assert normalize_name("CP AIX-LUYNES") == "centre penitentiaire aix luynes"
    assert normalize_name("CD ÉYSSES") == "centre detention eysses"
    assert normalize_name("MC ST MARTIN DE RE") == "maison centrale saint martin de re"
    assert normalize_name("CSL LYON") == "centre semi liberte lyon"
    assert normalize_name("EPM LAVAUR") == "etablissement penitentiaire mineurs lavaur"


def test_extract_place_key_matches_short_and_long_names() -> None:
    assert extract_place_key("MA MONTBELIARD") == extract_place_key("Maison d'arrêt de Montbéliard")
    assert extract_place_key("CP AIX-LUYNES") == extract_place_key("Centre pénitentiaire d'Aix-Luynes")
    assert extract_place_key("EPM LAVAUR") == extract_place_key(
        "Etablissement Pénitentiaire spécialisé pour Mineurs de Lavaur"
    )


def test_parse_json_field_handles_strings_objects_and_invalid() -> None:
    assert parse_json_field(None) is None
    assert parse_json_field("") is None
    assert parse_json_field("not json") is None
    assert parse_json_field('[{"valeur": "01 02 03 04 05"}]') == [{"valeur": "01 02 03 04 05"}]
    assert parse_json_field({"a": 1}) == {"a": 1}


def test_extract_primary_phone_and_website() -> None:
    raw_phone = json.dumps([{"valeur": "03 83 65 28 08", "description": ""}])
    assert extract_primary_phone(raw_phone) == "03 83 65 28 08"
    assert extract_primary_phone("[]") is None
    assert extract_primary_phone(None) is None

    raw_site = json.dumps([{"libelle": "", "valeur": "https://www.justice.fr"}])
    assert extract_website(raw_site) == "https://www.justice.fr"
    assert extract_website(None) is None


def test_extract_address_prefers_physical_address() -> None:
    raw_addr = json.dumps(
        [
            {
                "type_adresse": "Adresse postale",
                "numero_voie": "2 boulevard Armand-Duportal",
                "service_distribution": "CS 81501",
                "code_postal": "31015",
                "nom_commune": "Toulouse Cedex 6",
            },
            {
                "type_adresse": "Adresse",
                "complement2": "Cité administrative Bâtiment G",
                "numero_voie": "2 boulevard Armand-Duportal",
                "code_postal": "31000",
                "nom_commune": "Toulouse",
                "pays": "France",
                "latitude": "43.60521",
                "longitude": "1.43516",
            },
        ]
    )
    addr = extract_address(raw_addr)
    assert addr is not None
    assert addr["type_adresse"] == "Adresse"
    assert addr["code_postal"] == "31000"
    assert addr["nom_commune"] == "Toulouse"
    assert math.isclose(addr["latitude"], 43.60521)


def test_extract_establishment_type() -> None:
    assert extract_establishment_type('[{"type_service_local": "csl"}]') == (
        "csl",
        "Centre de semi-liberté",
    )
    assert extract_establishment_type('[{"type_service_local": "esm"}]') == (
        "esm",
        "Établissement pénitentiaire pour mineurs",
    )
    assert extract_establishment_type('[{"type_service_local": "maison_arret"}]') == (
        "maison_arret",
        "Maison d'arrêt",
    )


def test_match_establishment_to_stats() -> None:
    stats = [
        {
            "disp_code": "DISP DIJON",
            "etablissement": "MA MONTBELIARD",
            "norm_name": normalize_name("MA MONTBELIARD"),
            "place_key": extract_place_key("MA MONTBELIARD"),
            "type_hint": "maison_arret",
            "capacite_operationnelle": 100,
            "detenus": 120,
            "densite_pct": 120.0,
        }
    ]
    matched = match_establishment_to_stats(
        "Maison d'arrêt de Montbéliard", "maison_arret", "Montbéliard", stats
    )
    assert matched is not None
    assert matched["disp_code"] == "DISP DIJON"
    assert matched["densite_pct"] == 120.0

    unmatched = match_establishment_to_stats(
        "Maison d'arrêt de Marseille", "maison_arret", "Marseille", stats
    )
    assert unmatched is None


def test_is_valid_iban_mod97() -> None:
    # Exemples officiels ISO 13616 / documentation bancaire (checksum mod-97 == 1)
    assert is_valid_iban("FR76 3000 6000 0112 3456 7890 189") is True
    assert is_valid_iban("FR7630006000011234567890189") is True
    assert is_valid_iban("FR76 3000 4000 0312 3456 7890 143") is True
    # Checksum invalide, longueur incorrecte, vide
    assert is_valid_iban("FR76 3000 6000 0112 3456 7890 188") is False
    assert is_valid_iban("FR7600000000000000000000001") is False
    assert is_valid_iban("FR76123") is False
    assert is_valid_iban("") is False
    assert is_valid_iban(None) is False


def test_load_contributed_ribs_rejects_unverified_entries(tmp_path: Path) -> None:
    sample = tmp_path / "ribs.json"
    sample.write_text(
        json.dumps(
            {
                "id-missing-source": {"iban": "FR7630006000011234567890189"},
                "id-bad-mod97": {
                    "iban": "FR7600000000000000000000001",
                    "source_url": "https://www.justice.gouv.fr/example",
                    "verifie_le": "2026-12-29",
                },
                "id-valid": {
                    "iban": "FR76 3000 6000 0112 3456 7890 189",
                    "source_url": "https://www.justice.gouv.fr/example",
                    "verifie_le": "2026-12-29",
                },
            }
        ),
        encoding="utf-8",
    )
    ribs = load_contributed_ribs(sample)
    assert "id-missing-source" not in ribs
    assert "id-bad-mod97" not in ribs
    assert "id-valid" in ribs


def test_rib_contribues_file_has_no_fake_ibans() -> None:
    assert RIB_CONTRIBUES_PATH.exists()
    content = json.loads(RIB_CONTRIBUES_PATH.read_text(encoding="utf-8"))
    assert isinstance(content, dict)
    for estab_id, entry in content.items():
        assert isinstance(estab_id, str)
        assert entry.get("iban")
        assert is_valid_iban(entry["iban"]), f"Invalid mod-97 IBAN for {estab_id}: {entry['iban']}"
        assert entry.get("source_url")
        assert entry.get("source_url").startswith("https://")
        assert entry.get("verifie_le")


def test_processed_files_schema_integrity_and_no_duplicates() -> None:
    for fname in ["establishments.json", "disps.json", "rules_national.json", "metadata.json"]:
        p = PROCESSED_DIR / fname
        assert p.exists(), f"Missing {p}"
        assert (WEB_DATA_DIR / fname).exists(), f"Missing synced copy in {WEB_DATA_DIR / fname}"

    establishments = json.loads((PROCESSED_DIR / "establishments.json").read_text(encoding="utf-8"))
    disps = json.loads((PROCESSED_DIR / "disps.json").read_text(encoding="utf-8"))
    rules = json.loads((PROCESSED_DIR / "rules_national.json").read_text(encoding="utf-8"))
    metadata = json.loads((PROCESSED_DIR / "metadata.json").read_text(encoding="utf-8"))

    assert len(establishments) >= 170
    assert len(disps) == 10

    est_ids = [e["id"] for e in establishments]
    assert len(est_ids) == len(set(est_ids)), "Duplicate establishment IDs detected"

    disp_ids = [d["id"] for d in disps]
    assert len(disp_ids) == len(set(disp_ids)), "Duplicate DISP IDs detected"

    required_fields = {
        "id",
        "nom",
        "type_code",
        "type_label",
        "telephone",
        "telecopie",
        "email",
        "adresse",
        "url_service_public",
        "url_justice",
        "description",
        "commune",
        "code_departement",
        "departement",
        "region",
        "disp_code",
        "disp_nom",
        "disp_telephone",
        "disp_email",
        "disp_url",
        "rib",
    }
    contributed = json.loads(RIB_CONTRIBUES_PATH.read_text(encoding="utf-8"))
    for est in establishments:
        assert required_fields.issubset(est.keys())
        if est["adresse"] is not None:
            assert {"lignes", "code_postal", "commune", "full"}.issubset(est["adresse"].keys())
        # Zéro RIB inventé : si absent du registre vérifié, rib doit valoir None
        if est["id"] not in contributed:
            assert est["rib"] is None, f"Unexpected RIB for {est['id']}"
        else:
            assert is_valid_iban(est["rib"]["iban"]), f"Invalid IBAN in establishments.json for {est['id']}"
            assert est["rib"]["source_url"]
            assert est["rib"]["verifie_le"]

    assert len(rules["sections"]) == 5
    assert metadata["counts"]["establishments"] == len(establishments)
    assert metadata["counts"]["disps"] == len(disps)
    assert metadata["verified_rib_count"] == sum(1 for e in establishments if e["rib"] is not None)
    assert (DATA_DIR / "README.md").exists()
