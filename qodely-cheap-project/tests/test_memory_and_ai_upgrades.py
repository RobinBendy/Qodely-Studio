"""Tests für Persistent Memory, AI Auto-Repair, Multi-Mode AI und neues Skizzen-/Aero-UI."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess

from qodely_cheap.ai_mode import AIConfig, AIModeService
from qodely_cheap.common.memory import PersistentMemoryStore
from qodely_cheap.security.sandbox import run_python_sandboxed

HAS_NODE = shutil.which("node") is not None


def test_persistent_memory_store_survives_restart_and_never_stores_secrets(tmp_path: Path) -> None:
    mem_file = tmp_path / "studio_memory.json"
    store1 = PersistentMemoryStore(path=mem_file)

    store1.update_state(
        preferences={
            "theme": "aero-dark",
            "aero_unlocked": True,
            "api_key": "sk-must-never-be-saved",
            "secret_token": "tok-nope",
        },
        workspace_draft={"mode": "javascript", "source": 'F1(N"Hallo")', "title": "JS Test"},
    )
    entry = store1.add_history_entry(
        title="Konto",
        mode="python",
        source='F1(N"Konto")',
        output_code='print("Konto")\n',
    )
    store1.append_ai_turn(
        prompt="Addiere 1 und 2",
        mode="python",
        provider="mock",
        model="mock",
        qodely_code="B1(s, 1 + 2)\nF1(s)",
        output_code="s = 1 + 2\nprint(s)\n",
        ok=True,
        attempts=1,
    )

    # Frische Instanz liest exakt denselben Zustand von Disk
    store2 = PersistentMemoryStore(path=mem_file)
    loaded = store2.get_all()
    assert loaded["preferences"]["theme"] == "aero-dark"
    assert loaded["preferences"]["aero_unlocked"] is True
    assert "api_key" not in loaded["preferences"]
    assert "secret_token" not in loaded["preferences"]
    assert "sk-must-never-be-saved" not in mem_file.read_text(encoding="utf-8")
    assert loaded["workspace_draft"]["source"] == 'F1(N"Hallo")'
    assert len(loaded["history"]) == 1
    assert loaded["history"][0]["id"] == entry["id"]
    assert len(loaded["ai_memory"]) == 1

    assert store2.delete_history_entry(entry["id"]) is True
    assert store2.get_all()["history"] == []
    store2.clear_ai_memory()
    assert store2.get_all()["ai_memory"] == []


def test_ai_mode_auto_repair_fixes_syntax_error_and_blocks_security_bypass() -> None:
    class RepairingProvider:
        name = "custom_llm"

        def __init__(self) -> None:
            self.calls = 0

        def generate_qodely_code(self, prompt: str, system_context: str, *, model: str | None = None) -> str:
            self.calls += 1
            if self.calls == 1:
                return 'F1("fehlender_N_prefix")'
            assert "LEX001" in prompt
            return 'F1(N"repariert")'

        def check_connection(self) -> tuple[bool, str]:
            return True, "ok"

    provider = RepairingProvider()
    service = AIModeService(config=AIConfig(provider="api"), provider=provider)
    res = service.generate("Gib repariert aus", max_repair_attempts=2)
    assert res.ok is True, res.error
    assert res.attempts == 2
    assert res.repaired is True
    assert res.pipeline_result is not None
    assert res.pipeline_result.python_code is not None
    sb = run_python_sandboxed(res.pipeline_result.python_code)
    assert sb.ok is True
    assert sb.stdout.strip() == "repariert"

    # Sicherheits-Hardstop darf KEINEN Retry durchführen
    class MaliciousProvider:
        name = "evil_llm"
        calls = 0

        def generate_qodely_code(self, prompt: str, system_context: str, *, model: str | None = None) -> str:
            self.calls += 1
            return "import os\nos.system('id')"

        def check_connection(self) -> tuple[bool, str]:
            return True, "ok"

    evil = MaliciousProvider()
    evil_service = AIModeService(config=AIConfig(provider="api"), provider=evil)
    blocked = evil_service.generate("Führe Shell aus", max_repair_attempts=2)
    assert blocked.ok is False
    assert blocked.security_blocked is True
    assert evil.calls == 1


def test_ai_mode_supports_javascript_and_followup_context() -> None:
    service = AIModeService(config=AIConfig(provider="mock"))
    res = service.generate("Addiere 19 und 23", mode="javascript")
    assert res.ok is True, res.error
    assert res.mode == "javascript"
    d = res.to_dict()
    assert d["js_code"]
    assert d["output_code"] == d["js_code"]

    if HAS_NODE:
        proc = subprocess.run(
            ["node", "-e", d["js_code"]],
            capture_output=True,
            text=True,
            timeout=5.0,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert "42" in proc.stdout


def test_liquid_glass_is_exclusive_to_frutiger_aero_themes_and_aero_is_hidden_initially() -> None:
    static_dir = Path(__file__).resolve().parents[1] / "src" / "qodely_cheap" / "studio" / "static"
    html = (static_dir / "index.html").read_text(encoding="utf-8")
    css = (static_dir / "styles.css").read_text(encoding="utf-8")

    # Einstellungs-Zahnrad, Modal, VERLAUF-Sidebar & versteckte Aero Light/Dark Karten
    assert 'id="btn-open-settings"' in html
    assert 'id="settings-modal"' in html
    assert 'data-theme-choice="aero-light"' in html
    assert 'data-theme-choice="aero-dark"' in html
    assert "GSAP Motion" not in html
    assert '[data-theme="aero-light"]' in css
    assert '[data-theme="aero-dark"]' in css

    # Sicherstellen, dass backdrop-filter ausschließlich im Aero-CSS-Block vorkommt
    first_aero_idx = css.index('[data-theme="aero')
    non_aero_css = css[:first_aero_idx]
    assert "backdrop-filter" not in non_aero_css, (
        "Liquid Glass (backdrop-filter) darf nur in den Frutiger-Aero-Themes verwendet werden!"
    )

    # Englisch als Standardsprache + Sprachumschalter + gespeicherte API-Key-Felder + kein sichtbares "GSAP"
    assert '<html lang="en"' in html
    assert 'id="set-language"' in html
    assert 'id="set-ai-api-key"' in html
    assert 'id="btn-clear-saved-key"' in html
    assert 'id="btn-new-chat"' in html
    assert 'id="btn-history-save"' not in html
    assert 'id="history-active-indicator"' in html
    assert 'data-mode="java"' in html
    assert 'id="aero-glass-lens-filter"' in html
    html_without_script = html.replace('<script src="/static/vendor/gsap.min.js" defer></script>', "")
    assert "gsap" not in html_without_script.lower()
    assert "gsap" not in css.lower()


def test_persistent_chat_sessions_auto_save_new_select_and_delete(tmp_path: Path) -> None:
    store = PersistentMemoryStore(path=tmp_path / "chats.json")

    c1 = store.create_chat(title="New Chat", mode="java", source="", output_code="")
    assert store.get_all()["preferences"]["active_chat_id"] == c1["id"]

    saved1 = store.save_chat(
        c1["id"],
        title="Account OOP",
        mode="java",
        source='F1(N"Hallo Java")',
        output_code='public class Main {}',
        append_message={"prompt": "Hallo Java", "ok": True},
    )
    assert saved1["title"] == "Account OOP"
    assert len(store.get_chat_messages(c1["id"])) == 1

    c2 = store.create_chat(title="Second Chat", mode="python", source='F1(N"Hi")')
    assert store.get_all()["preferences"]["active_chat_id"] == c2["id"]

    selected = store.set_active_chat(c1["id"])
    assert selected is not None and selected["id"] == c1["id"]
    assert store.get_all()["preferences"]["active_chat_id"] == c1["id"]

    # Löschen des aktiven Chats wählt automatisch den nächsten verbleibenden Chat aus
    deleted = store.delete_chat(c1["id"])
    assert deleted["removed"] is True
    assert deleted["active_chat_id"] == c2["id"]
    assert len(store.get_all()["history"]) == 1


def test_ai_mode_supports_java_and_blocks_java_security_bypass(tmp_path: Path) -> None:
    service = AIModeService(config=AIConfig(provider="mock"))
    res = service.generate("Addiere 19 und 23", mode="java")
    assert res.ok is True, res.error
    assert res.mode == "java"
    d = res.to_dict()
    assert d["java_code"]
    assert d["output_code"] == d["java_code"]

    if shutil.which("javac") and shutil.which("java"):
        src = tmp_path / "Main.java"
        src.write_text(str(d["java_code"]), encoding="utf-8")
        comp = subprocess.run(["javac", str(src)], capture_output=True, text=True, timeout=15.0, check=False)
        assert comp.returncode == 0, comp.stderr
        run = subprocess.run(["java", "-cp", str(tmp_path), "Main"], capture_output=True, text=True, timeout=10.0, check=False)
        assert run.returncode == 0, run.stderr
        assert "42" in run.stdout

    class MaliciousJavaProvider:
        name = "evil_java_llm"
        calls = 0

        def generate_qodely_code(self, prompt: str, system_context: str, *, model: str | None = None) -> str:
            self.calls += 1
            return 'Runtime.getRuntime().exec("id");'

        def check_connection(self) -> tuple[bool, str]:
            return True, "ok"

    evil = MaliciousJavaProvider()
    evil_svc = AIModeService(config=AIConfig(provider="api"), provider=evil)
    blocked = evil_svc.generate("Shell ausführen", mode="java", max_repair_attempts=2)
    assert blocked.ok is False
    assert blocked.security_blocked is True
    assert evil.calls == 1


def test_local_credentials_store_and_persisted_ai_config(tmp_path: Path) -> None:
    import os
    from qodely_cheap.common.memory import LocalCredentialsStore, PersistentMemoryStore
    from qodely_cheap.studio import create_app

    creds_path = tmp_path / "creds.json"
    creds = LocalCredentialsStore(path=creds_path)
    creds.set_key("groq", "gsk_test_super_secret_9876")
    assert creds.has_key("groq") is True
    assert creds.get_key("groq") == "gsk_test_super_secret_9876"
    masked = creds.get_masked_key("groq")
    assert masked is not None
    assert "super_secret" not in masked
    assert masked.endswith("9876")
    if os.name == "posix":
        mode = os.stat(creds_path).st_mode & 0o777
        assert mode == 0o600

    # AI-Config + gespeicherter Key überleben einen Studio-App-Neustart
    mem_path = tmp_path / "mem.json"
    mem = PersistentMemoryStore(path=mem_path)
    assert mem.get_all()["preferences"]["language"] == "en"
    mem.save_ai_config(
        {
            "provider": "groq",
            "model": "llama-3.3-70b-versatile",
            "base_url": "https://api.groq.com/openai/v1",
            "api_key_env": "GROQ_API_KEY",
            "timeout_seconds": 25.0,
            "temperature": 0.1,
        }
    )

    app2 = create_app(export_dir=tmp_path / "exports", memory_path=mem_path, credentials_path=creds_path)
    assert app2.state.ai_service.config.provider == "groq"
    assert app2.state.ai_service.config.model == "llama-3.3-70b-versatile"
    assert app2.state.credentials_store.get_key("groq") == "gsk_test_super_secret_9876"

    assert creds.delete_key("groq") is True
    assert creds.has_key("groq") is False



def test_memory_chat_creation_redacts_secrets_in_messages(tmp_path: Path) -> None:
    """Regressionstest: create_chat() und save_chat() (Neuanlage) redigieren API-Keys in initialen Nachrichten."""
    mem = PersistentMemoryStore(path=tmp_path / "mem.json")
    c1 = mem.create_chat(
        title="Secret Test",
        messages=[{"role": "user", "prompt": "Use key sk-proj-1234567890abcdefghijklmnop"}],
    )
    assert "sk-proj-1234567890" not in str(c1["messages"])

    c2 = mem.save_chat(
        "fresh_chat_id",
        title="Fresh",
        messages=[{"role": "user", "prompt": "Bearer gsk_supersecretkey1234567890abcdef"}],
    )
    assert "gsk_supersecretkey1234567890" not in str(c2["messages"])


def _iter_css_rule_blocks(css_text: str):
    """Yield (selector_group, body) for non-@keyframes CSS blocks with comments stripped."""
    import re

    stripped = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)

    def _walk(chunk: str):
        i = 0
        n = len(chunk)
        while i < n:
            while i < n and chunk[i].isspace():
                i += 1
            if i >= n:
                break
            brace = chunk.find("{", i)
            if brace == -1:
                break
            header = chunk[i:brace].strip()
            depth = 1
            j = brace + 1
            while j < n and depth > 0:
                if chunk[j] == "{":
                    depth += 1
                elif chunk[j] == "}":
                    depth -= 1
                j += 1
            body = chunk[brace + 1 : j - 1]
            if header.startswith("@media") or header.startswith("@supports"):
                yield from _walk(body)
            elif header.startswith("@keyframes") or header.startswith("@-webkit-keyframes"):
                pass
            else:
                yield header, body
            i = j

    yield from _walk(stripped)


def test_aero_optical_glass_lens_css_scoping_svg_filters_and_js_integrity() -> None:
    import json
    import re
    import xml.etree.ElementTree as ET

    static_dir = Path(__file__).resolve().parents[1] / "src" / "qodely_cheap" / "studio" / "static"
    html = (static_dir / "index.html").read_text(encoding="utf-8")
    css = (static_dir / "styles.css").read_text(encoding="utf-8")
    app_js = (static_dir / "app.js").read_text(encoding="utf-8")

    # 1. Comment-stripped block-level Aero exclusivity across the ENTIRE styles.css (including @media)
    aero_blocks = 0
    for selector_group, body in _iter_css_rule_blocks(css):
        if "backdrop-filter" in body or "url(#aero-" in body:
            aero_blocks += 1
            selectors = [s.strip() for s in selector_group.split(",") if s.strip()]
            assert selectors, f"Leerer Selektor für Aero-Block: {body[:80]!r}"
            for sel in selectors:
                assert '[data-theme="aero' in sel, (
                    f"Unzulässiger nicht-Aero-Selektor für Glass/Lens-Regel: {sel!r}"
                )
    assert aero_blocks >= 10

    # 2. SVG optical filter integrity (3-channel Cauchy RGB displacement + non-dangling url(#...))
    svg_match = re.search(r'<svg[^>]*class="aero-svg-defs"[^>]*>.*?</svg>', html, flags=re.S)
    assert svg_match is not None, "Fehlende <svg class='aero-svg-defs'> in index.html"
    svg_root = ET.fromstring(svg_match.group(0))
    filters_by_id = {
        el.attrib["id"]: el
        for el in svg_root.iter()
        if el.tag.endswith("filter") and "id" in el.attrib
    }
    for expected_filter_id in (
        "aero-glass-lens-filter",
        "aero-glass-lens-row-filter",
        "aero-glass-lens-ring-filter",
    ):
        assert expected_filter_id in filters_by_id, f"Fehlender SVG-Filter: {expected_filter_id}"
        flt = filters_by_id[expected_filter_id]
        assert flt.attrib.get("primitiveUnits") == "userSpaceOnUse"
        disps = [e for e in flt.iter() if e.tag.endswith("feDisplacementMap")]
        feimgs = [e for e in flt.iter() if e.tag.endswith("feImage")]
        mats = [e for e in flt.iter() if e.tag.endswith("feColorMatrix")]
        comps = [e for e in flt.iter() if e.tag.endswith("feComposite")]
        assert len(feimgs) == 1
        assert len(disps) == 3
        assert len(mats) == 3
        assert len(comps) == 3
        assert any(c.attrib.get("operator") == "in" for c in comps)

    html_ids = set(re.findall(r'\bid=["\']([^"\']+)["\']', html))
    url_refs = set(re.findall(r"url\(#([^)\s\"']+)\)", css + "\n" + app_js + "\n" + html))
    dangling = sorted(ref for ref in url_refs if ref not in html_ids)
    assert dangling == [], f"Dangling url(#...) Referenzen gefunden: {dangling}"

    # 3. app.js Syntax-Check + zero GSAP in I18N strings + EN/DE I18N parity
    if HAS_NODE:
        chk = subprocess.run(
            ["node", "--check", str(static_dir / "app.js")],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        assert chk.returncode == 0, f"node --check app.js fehlgeschlagen: {chk.stderr}"

        i18n_script = (
            "const fs = require('fs'), vm = require('vm');"
            "const s = fs.readFileSync(process.argv[1], 'utf8');"
            "const m = s.match(/const I18N\\s*=\\s*(\\{[\\s\\S]*?\\n\\s*\\});/);"
            "if (!m) process.exit(2);"
            "const obj = vm.runInNewContext('(' + m[1] + ')');"
            "console.log(JSON.stringify({en: Object.keys(obj.en), de: Object.keys(obj.de), hasGsap: /gsap/i.test(JSON.stringify(obj))}));"
        )
        res = subprocess.run(
            ["node", "-e", i18n_script, str(static_dir / "app.js")],
            capture_output=True,
            text=True,
            timeout=10.0,
            check=False,
        )
        assert res.returncode == 0, res.stderr
        i18n_info = json.loads(res.stdout)
        assert i18n_info["hasGsap"] is False, "GSAP darf niemals in sichtbaren I18N-Texten vorkommen"
        assert set(i18n_info["en"]) == set(i18n_info["de"])

    # 4. Softbody Jiggle Physics & strict left-click language-switch gating present in app.js
    for symbol in (
        "function stepSoftbodyLens(",
        "function animateSoftbodyTap(",
        "function startSoftbodySettle(",
        "function isSoftbodySettled(",
        "grabbedLens",
        "isPrimaryRelease",
        "ev.button !== 0",
    ):
        assert symbol in app_js, f"Erwartetes Softbody/Linksklick-Symbol fehlt in app.js: {symbol!r}"

