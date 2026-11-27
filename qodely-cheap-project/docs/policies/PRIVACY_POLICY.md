# PRIVACY POLICY (DATENSCHUTZERKLÄRUNG) — QODELY-CHEAP & QODELY STUDIO

**Last Updated:** 2026-11-26  
**Software Version:** `0.1.1` (Python, JavaScript & Java Modes, Qodely Studio Desktop/Web-IDE, AI Mode)  
**Controller (*Verantwortlicher i.S.d. Art. 4 Nr. 7 DSGVO*):**  
[LICENSOR_NAME] (RobinBendy)  
[LICENSOR_ADDRESS]  
Email: [CONTACT_EMAIL]

> *Legal Notice: Technical-legal privacy compliance draft aligned with GDPR (DSGVO), German TDDDG/DDG, and California CCPA/CPRA. Does not replace individualized legal advice by an attorney (keine Rechtsberatung i.S.d. RDG).*

---

## 1. Privacy-by-Design Architecture (Local-First Principle — Art. 25 GDPR)
**Qodely-Cheap** and **Qodely Studio** (`QodelyStudio.exe` and the local FastAPI backend bound exclusively to `127.0.0.1`) follow **Privacy by Design and by Default (Art. 25 GDPR / DSGVO)**:

- **Human Mode, Compilers & Python Sandbox (100% Local):** All lexing, parsing, AST validation, deterministic transpilation for Python (`.py`), JavaScript (`.js`), and Java (`.java`), file export (`exporter.py`), and local Python sandbox execution (`--qodely-sandbox-worker`) happen **100% locally on your device**. **Zero** source code (`.qc`, `.py`, `.js`, `.java`), usage telemetry, crash reports, or personal data is transmitted to the Licensor.
- **No Tracking Cookies or Analytics:** Qodely Studio does not set advertising cookies, cross-site trackers, or third-party analytics SDKs.

---

## 2. Local Persistent Storage & Local API-Key Vault (§ 25 (2) Nr. 2 TDDDG)
To provide IDE ergonomics and chat session persistence across restarts, Qodely Studio stores data **strictly locally on your device** (necessary for the explicitly requested functionality under **§ 25 (2) Nr. 2 TDDDG** and **Art. 6 (1) (b) GDPR**):

1. **Studio Memory File (`studio_memory.json` / `qodely_memory.json`):**
   - Stored in `~/.qodely_cheap/studio_memory.json` (or next to `QodelyStudio.exe` in frozen desktop mode).
   - Stores UI preferences (language `en`/`de`, theme selection, editor font size, split layout), `.qc` drafts, auto-saved `HISTORY` chat sessions, and redacted AI conversation turns.
   - **Never stores API keys or credentials** (keys/secrets are explicitly stripped from preferences and redacted via `redact_secrets()`).
2. **Local Credentials Vault (`credentials.json` / `qodely_credentials.json`):**
   - Stored separately in `~/.qodely_cheap/credentials.json` (with POSIX `0o600` owner-only permissions on Linux/macOS) when you choose to save an API key in Qodely Studio.
   - Keys are **never** transmitted to Licensor servers, **never** returned in plaintext over GET HTTP endpoints (the UI only displays a masked preview such as `gsk_••••1234`), and can be deleted at any time via **"Remove saved key"** (`btn-clear-saved-key`) or by deleting the local file.
3. **Browser / WebView `localStorage`:** Used solely for functional local UI preferences on `127.0.0.1`.

---

## 3. Data Processing in AI Mode (`src/qodely_cheap/ai_mode/`)
Data processing in **AI Mode** depends exclusively on the provider you explicitly select:

| Provider Category | Providers | Network Transmission | Privacy Responsibility |
|---|---|---|---|
| **Offline Deterministic Mock** | `mock` (`MockAIProvider`) | **None (100% offline)** | All processing stays on your device. |
| **Local LLM Server** | `ollama` (`OllamaProvider`, default `http://localhost:11434`) | **Localhost only** (unless you manually enter a remote URL) | Data remains on your machine under your control. |
| **External Cloud / OpenAI-Compatible APIs** | `groq`, `freellm`, `openrouter`, `gemini`, `deepseek`, `mistral`, custom `api` (`OpenAICompatibleAPIProvider`) | **Direct from your device to your chosen third-party API endpoint** | Governed by your direct contract and privacy policy with that third-party provider. |

- **What is transmitted to external APIs (only when you click Send/Generate):** Your prompt, the selected target mode (`python`, `javascript`, or `java`), the Qodely-Cheap command reference context, optional recent chat turns (if *"Use memory"* is checked), optional current `.qc` editor code (if *"Include .QC"* is checked), and your configured API key for authentication.
- **Legal Basis (Art. 6 (1) (b) & (a) GDPR):** Performance of user-requested AI generation / explicit user configuration.
- **International Data Transfers (Art. 44–49 GDPR):** If your chosen external AI provider processes data outside the EU/EEA (e.g., in the United States), the transfer occurs directly between your device and that provider based on your configuration; review the provider's DPA/SCCs and privacy notice before sending personal or confidential data. **Do not paste personal data or secrets into external AI prompts.**

---

## 4. Typography / Web Fonts Disclosure (Google Fonts — DSGVO Notice)
In the current `v0.1.1` build, `src/qodely_cheap/studio/static/index.html` references the web fonts *IBM Plex Sans* and *JetBrains Mono* from `https://fonts.googleapis.com` / `https://fonts.gstatic.com`. When Qodely Studio is opened with an active internet connection, your browser or WebView transmits your IP address and HTTP headers to **Google LLC (USA)** to fetch those font stylesheets.
- **Offline fallback:** If you use Qodely Studio offline or block external requests, the UI automatically falls back to local system fonts without loss of functionality.
- **Privacy Roadmap Note:** Self-hosting local `.woff2` font files is recommended prior to broad commercial EU distribution to eliminate external font requests entirely (LG München I, 20.01.2022, Az. 3 O 17493/20).

---

## 5. Your Rights Under GDPR (DSGVO Art. 15–22 & Art. 77)
If you are located in the EU/EEA or UK, you have the right to:
- **Access (Art. 15)**, **Rectification (Art. 16)**, **Erasure (Art. 17)**, **Restriction of Processing (Art. 18)**, **Data Portability (Art. 20)**, and **Objection (Art. 21)**,
- **Withdraw Consent (Art. 7 (3))** at any time with future effect, and
- **Lodge a Complaint (Art. 77)** with a competent data protection supervisory authority.

Because Licensor does **not** collect or host your `.qc` files, chats, or API keys on central servers, you can erase all local Qodely Studio data immediately on your own machine (via the `Clear` / Delete buttons in Studio or by removing `~/.qodely_cheap/`). For inquiries sent directly to `[CONTACT_EMAIL]`, contact the Controller above.

---

## 6. California & US State Privacy Notice (CCPA / CPRA)
Under the California Consumer Privacy Act as amended by the CPRA (**Cal. Civ. Code § 1798.100 et seq.**):
- **No Sale or Sharing:** Licensor **does not sell** personal information and **does not share** personal information for cross-context behavioral advertising.
- **Consumer Rights:** California residents have the right to know, delete, correct, and limit the use of any personal information held by Licensor (such as support emails) without discrimination.
- **Exercising Rights:** Submit requests to `[CONTACT_EMAIL]`.

---

## 7. Provider Identification (*Impressum* / § 5 DDG Placeholder)
Before public or commercial distribution in Germany/EU, complete all bracketed fields with statutory provider identification details pursuant to **§ 5 DDG**:
- Name / Legal Entity: `[LICENSOR_NAME]`
- Physical Address: `[LICENSOR_ADDRESS]`
- Electronic Contact: `[CONTACT_EMAIL]`
