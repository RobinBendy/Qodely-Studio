# AI MODE GOVERNANCE, SANDBOX SECURITY & ACCEPTABLE USE POLICY

**Effective Date:** 2026-11-26  
**Applies to:** Qodely-Cheap `v0.1.2` (Python, JavaScript & Java Modes), Qodely Studio (`QodelyStudio.exe`), CLI (`qodely-cheap`), AI Mode (`src/qodely_cheap/ai_mode/`), and Sandbox (`src/qodely_cheap/security/`, `--qodely-sandbox-worker`).

> *Legal Notice: Technical-legal security and AI governance policy aligned with the EU AI Act (Regulation (EU) 2024/1689), EU Cyber Resilience Act (Regulation (EU) 2024/2847), German StGB §§ 202a–202c, and U.S. CFAA (18 U.S.C. § 1030). Not formal legal representation (keine Rechtsberatung i.S.d. RDG).*

---

## 1. Fundamental Security Law of Qodely-Cheap (`PROJECT_SPEC.md` Rule 10 & `DEC-004`)
> **MANDATORY RULE:**  
> **A passed Qodely-Cheap syntax or validation check is NEVER a security guarantee or semantic correctness guarantee.**  
> All AI-generated outputs are treated as **untrusted input** and MUST pass through Qodely-Cheap's security pre-checks, deterministic `Validator`, and deterministic `Transpiler` without exception.

---

## 2. AI Mode Governance & EU AI Act Compliance (Regulation (EU) 2024/1689)

### 2.1 Art. 50 Transparency
- Qodely Studio and the CLI clearly distinguish **Human Mode** (100% manual, offline) from **AI Mode** (AI Copilot dock / `qodely-cheap ai`).
- Outputs produced in AI Mode are labeled as AI-assisted Qodely-Cheap (`.qc`) suggestions alongside the active provider, model, and repair attempt count.

### 2.2 Mandatory Deterministic Gate & Bypass Hard-Stops (`DEC-004`)
- Every AI response (`MockAIProvider`, `OllamaProvider`, `OpenAICompatibleAPIProvider`) is subjected to:
  1. **Security Hard-Stop (`AI002`, zero retries):** Rejects direct Python bypasses (`import os`, `eval`, `exec`, `__import__`, dunder escapes), JavaScript bypasses (`require(`, `child_process`, `process.exit/env`, `new Function`), and Java bypasses (`Runtime.getRuntime()`, `ProcessBuilder`, `System.exit`, `Class.forName`, raw `public class` / `System.out.println`).
  2. **Deterministic Lexer → Parser → Validator → Transpiler Pipeline:** Only valid Qodely-Cheap `.qc` code for the selected target mode (`python`, `javascript`, or `java`) is accepted.
  3. **Bounded Auto-Repair:** Regular syntax/command errors (`LEX*`, `PAR*`, `VAL*`) may trigger at most 2 bounded repair attempts; security violations (`AI002`) immediately halt without retry.

### 2.3 Human Oversight (Art. 14 / Best Practice) & High-Risk Exclusion (Art. 6 / Annex III)
- **Human-in-the-Loop Duty:** You must review both the generated `.qc` code and the deterministically transpiled `.py`, `.js`, or `.java` code before executing it outside the sandbox or deploying it to production.
- **High-Risk Prohibition:** AI Mode and Qodely-Cheap must **not** be used as safety components or decision engines in EU AI Act Annex III high-risk domains (medical, aviation, automotive, critical infrastructure, law enforcement, biometric categorization, credit/social scoring).

---

## 3. Sandbox Security Architecture & Boundaries (`src/qodely_cheap/security/`)

### 3.1 Python-Only Isolated Sandbox
- The integrated execution sandbox (`run_python_sandboxed`) is **exclusively available for Python Mode**. JavaScript and Java modes perform deterministic transpilation and validation only (honestly refusing sandbox execution with HTTP 400).
- **Defense-in-Depth Layers:**
  1. Static AST security policy audit (`audit_python_code()`, `SEC000`–`SEC043`) blocking dangerous imports, builtins (`eval`, `exec`, `compile`, `__import__`), dunder introspection, and disallowed file operations.
  2. Isolated worker subprocess (`python -I -S`, `shell=False`; or `--qodely-sandbox-worker` in frozen `QodelyStudio.exe` builds) with sanitized environment variables, isolated temporary working directory, `pathlib` metadata-probe hardening, CPython audit hooks, POSIX resource limits, output truncation, and strict wall-clock timeouts.
  3. Secret redaction (`redact_secrets()`) across diagnostics, logs, and persistent memory.

### 3.2 Explicit Scope Disclaimer
- The application-level sandbox is a **defense-in-depth engineering safeguard** against accidental infinite loops, path traversal, and common unsafe calls — it is **NOT** a hardware-virtualized hypervisor, OS kernel container, or security boundary against nation-state/zero-day CPython escapes.
- **Operational Rule:** Never run Qodely Studio or untrusted third-party `.qc` scripts with elevated OS privileges (`Administrator` / `root`).

### 3.3 API Key Hygiene
- Never hardcode API keys inside `.qc`, `.py`, `.js`, or `.java` source files or share `credentials.json`.
- Prefer environment variables (`GROQ_API_KEY`, `QODELY_AI_API_KEY`, etc.) or the local `0o600` per-provider vault in Qodely Studio, and rotate keys immediately if exposure is suspected.

---

## 4. Acceptable Use Policy (AUP) — Strictly Prohibited Activities
In compliance with **§§ 202a–202c German StGB**, the **U.S. Computer Fraud and Abuse Act (18 U.S.C. § 1030 CFAA)**, and **Art. 5 EU AI Act**, you may **NOT** use Qodely-Cheap, Qodely Studio, AI Mode, or exported target code to:
1. create, obfuscate, transpile, or distribute malware, ransomware, spyware, keyloggers, exploit kits, or unauthorized network attack tools;
2. attempt sandbox escape, host filesystem probing, path traversal, privilege escalation, or unauthorized access to systems or networks;
3. engage in AI practices prohibited under **Art. 5 EU AI Act** (subliminal manipulation, exploitation of vulnerabilities, social scoring, unlawful emotion recognition, or untargeted facial scraping);
4. infringe third-party intellectual property, violate privacy laws, or exfiltrate confidential data.

---

## 5. Coordinated Vulnerability Disclosure (EU Cyber Resilience Act Alignment)
In alignment with **Regulation (EU) 2024/2847 (EU CRA)** vulnerability handling principles:
- If you discover a security vulnerability in the Qodely-Cheap lexer, parser, validator, transpiler, exporter, AI bypass filter, local credential vault, or `--qodely-sandbox-worker`, please report it confidentially to **[CONTACT_EMAIL]** with reproduction steps before any public disclosure.
- Please allow reasonable time for triage, patch verification, and coordinated release notes.
