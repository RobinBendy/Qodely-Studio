"""Automatisierte Compliance- und Audit-Tests für Closed-Source-Lizenz & Richtlinien."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICIES_DIR = ROOT / "docs" / "policies"


def test_proprietary_closed_source_license_and_pyproject_metadata() -> None:
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    pyproject_text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert "All Rights Reserved" in license_text
    assert "CLOSED-SOURCE, PROPRIETARY SOFTWARE" in license_text
    assert "§ 69e" in license_text

    assert 'License :: Other/Proprietary License' in pyproject_text
    assert 'license = { file = "LICENSE" }' in pyproject_text
    assert 'License :: OSI Approved' not in pyproject_text


def test_eula_contains_mandatory_eu_de_and_us_statutory_clauses() -> None:
    eula = (POLICIES_DIR / "EULA.md").read_text(encoding="utf-8")

    # Closed-Source & IP-Grenze (Engine vs. User .qc/.py/.js/.java)
    assert "All Rights Reserved" in eula
    assert "closed-source, proprietary software" in eula
    assert ".qc" in eula and ".py" in eula and ".js" in eula and ".java" in eula

    # § 69e UrhG Interoperabilitäts-Ausnahme (verhindert Unwirksamkeit nach § 69g Abs. 2 UrhG)
    assert "§ 69e" in eula
    assert "2009/24/EC" in eula

    # Zweistufige Haftung: Deutsches BGB AGB-Recht (§§ 305-310, 521, 599) + US UCC § 2-316
    assert "Vorsatz" in eula
    assert "grobe Fahrlässigkeit" in eula
    assert "ProdHaftG" in eula
    assert "Kardinalpflicht" in eula
    assert "§§ 521, 599 BGB" in eula
    assert "UCC § 2-316" in eula
    assert '"AS IS"' in eula

    # EU AI Act Annex III High-Risk Ausschluss & DEC-004 Syntax != Sicherheit
    assert "2024/1689" in eula
    assert "NEVER a guarantee" in eula


def test_privacy_policy_covers_gdpr_tdddg_ccpa_local_vault_and_fonts() -> None:
    privacy = (POLICIES_DIR / "PRIVACY_POLICY.md").read_text(encoding="utf-8")

    assert "Art. 25 GDPR" in privacy
    assert "127.0.0.1" in privacy
    assert "0o600" in privacy
    assert "credentials.json" in privacy
    assert "studio_memory.json" in privacy
    assert "OllamaProvider" in privacy
    assert "OpenAICompatibleAPIProvider" in privacy
    assert "TDDDG" in privacy
    assert "Art. 15" in privacy and "Art. 17" in privacy and "Art. 77" in privacy
    assert "CCPA" in privacy and "does not sell" in privacy
    assert "fonts.googleapis.com" in privacy


def test_ai_and_security_policy_enforces_rule_10_ai_act_aup_and_cra() -> None:
    sec = (POLICIES_DIR / "AI_AND_SECURITY_POLICY.md").read_text(encoding="utf-8")

    assert "NEVER a security guarantee" in sec
    assert "DEC-004" in sec
    assert "Art. 50" in sec
    assert "Art. 5 EU AI Act" in sec
    assert "Annex III" in sec
    assert "--qodely-sandbox-worker" in sec
    assert "202a" in sec
    assert "18 U.S.C. § 1030" in sec
    assert "2024/2847" in sec


def test_nda_and_contributor_policy_includes_geschgehg_urhg_and_dtsa_immunity() -> None:
    nda = (POLICIES_DIR / "NDA_AND_CONTRIBUTOR_POLICY.md").read_text(encoding="utf-8")

    assert "GeschGehG" in nda
    assert "ausschließliches Nutzungsrecht" in nda
    assert "§ 29" in nda and "§ 31a" in nda and "§ 69b" in nda
    assert "18 U.S.C. § 1833(b)" in nda
    assert "18 U.S.C. § 1836" in nda


def test_third_party_notices_and_pyinstaller_legal_bundling() -> None:
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    spec = (ROOT / "packaging" / "qodely_studio.spec").read_text(encoding="utf-8")

    for lib in ("FastAPI", "Starlette", "Pydantic", "Uvicorn", "pywebview", "PyInstaller", "GSAP"):
        assert lib in notices

    assert "zero strong copyleft" in notices.lower()
    assert "THIRD_PARTY_NOTICES.md" in spec
    assert '"LICENSE"' in spec
