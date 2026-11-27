# QODELY-CHEAP & QODELY STUDIO — PROPRIETARY END-USER LICENSE AGREEMENT (EULA)

**Copyright (c) 2026 [LICENSOR_NAME] (RobinBendy). All Rights Reserved.**  
**Effective Date:** 2026-11-26  
**Software Version:** `0.1.1` (Python Mode, JavaScript Mode, Java Mode, AI Mode, Sandbox & Qodely Studio Desktop/Web-IDE)

> **IMPORTANT — READ CAREFULLY:** This Software is **closed-source, proprietary software**. It is **NOT** open-source and is **NOT** licensed under any OSI-approved open-source license (such as MIT, Apache-2.0, BSD, or GPL). By downloading, installing, executing, or using **Qodely-Cheap**, **Qodely Studio** (`QodelyStudio.exe`), the **Qodely-Cheap CLI**, or any associated documentation, you agree to be bound by this Agreement.  
> *Legal Notice: This document is a technical-legal compliance draft aligned with EU/German, US, and international statutory requirements and does not constitute formal legal representation by an attorney (keine Rechtsberatung i.S.d. RDG).*

---

## 1. Definitions
1.1 **"Software"** means the proprietary **Qodely-Cheap** language and transpiler engine (`src/qodely_cheap/`), including without limitation:
- the separate language-mode command registries (`CommandRegistry` for Python with 131 commands, `JSCommandRegistry` for JavaScript ES2022+ with 87 commands, and `JavaCommandRegistry` for Java 17/21 with 103 commands across classes `A`–`M` and literal class `N`),
- the deterministic Lexer, Parser, AST, Validators, and Transpilers (operating strictly without a universal intermediate representation / no QIR),
- the isolated Python execution sandbox (`src/qodely_cheap/security/`, `--qodely-sandbox-worker`),
- the AI Mode adapters, system prompt builders, auto-repair orchestrator, and security bypass filters (`src/qodely_cheap/ai_mode/`),
- the persistent studio memory store and local credentials vault (`src/qodely_cheap/common/memory.py`), and
- the **Qodely Studio** local web IDE and desktop executable (`src/qodely_cheap/studio/`, `desktop.py`, `QodelyStudio.exe`), in object code, frozen binary, or source form.

1.2 **"User Code"** means Qodely-Cheap source scripts (`.qc` files) authored by you and the resulting deterministic target source files (`.py`, `.js`, `.java`) exported via the Software's official exporter (`src/qodely_cheap/common/exporter.py`).

---

## 2. Proprietary Ownership & Trade Secrets
The Software is **licensed, not sold**. All title, ownership rights, copyrights (under German **UrhG §§ 69a et seq.**, **17 U.S.C. § 101 et seq.**, the **Berne Convention**, the **WIPO Copyright Treaty**, and **TRIPS Art. 10**), and trade secrets (under German **GeschGehG**, **EU Directive 2016/943**, **18 U.S.C. § 1836 DTSA**, and **TRIPS Art. 39**) in and to the Software remain exclusively with **[LICENSOR_NAME] (RobinBendy)**. All rights not expressly granted herein are reserved (**All Rights Reserved**).

---

## 3. Scope of License Grant
Subject to your continuous compliance with this Agreement, Licensor grants you a limited, revocable, non-exclusive, non-transferable, non-sublicensable license to install and use the Software solely for writing, validating, deterministically transpiling, exporting, and locally testing `.qc` programs in accordance with the official documentation.

---

## 4. Ownership of User Code (`.qc` and Exported `.py` / `.js` / `.java`)
You retain all intellectual property rights in your original **User Code** (`.qc` files) and the deterministic target files (`.py`, `.js`, `.java`) generated from your User Code via `exporter.py`, provided that such exported files do not bundle, extract, emulate, or redistribute the proprietary Qodely-Cheap compiler, validator, command registries, AI adapters, or Qodely Studio engine itself.

---

## 5. Strict Closed-Source Restrictions & Anti-Reverse-Engineering
You shall **NOT** (and shall not permit any third party to):
- **a) Redistribution & Hosting:** copy, redistribute, sell, lease, rent, sublicense, or publicly host the Software or `QodelyStudio.exe` as a standalone product or hosted service without prior written authorization from Licensor;
- **b) Reverse Engineering & Extraction (§ 69e UrhG / DMCA § 1201):** unpack, decompile, disassemble, reverse-engineer, or extract PyInstaller archives, Python bytecode, or embedded command registries from `QodelyStudio.exe` or any component of the Software, **except** to the minimum extent expressly permitted by mandatory statutory law (such as **§ 69e German UrhG** / **EU Directive 2009/24/EC Art. 6** solely for achieving interoperability of an independently created program, and only after requesting the necessary interface information from Licensor in writing and Licensor not making it available within a reasonable period);
- **c) Competitive Extraction & Model Distillation:** use the Software, its `CommandRegistry` / `JSCommandRegistry` / `JavaCommandRegistry` definitions, or bulk deterministic input/output pairs to train, fine-tune, or distill any competing compiler, transpiler, or commercial AI model without Licensor's explicit written consent;
- **d) Security Tampering:** bypass, disable, or tamper with the security policy, AST audit, AI bypass hard-stops, or sandbox worker mechanisms (`src/qodely_cheap/security/`, `--qodely-sandbox-worker`);
- **e) Notice Removal:** remove, alter, or obscure any copyright, trademark, third-party attribution, or proprietary notices (`All Rights Reserved`).

---

## 6. AI Mode & Deterministic Transpiler Disclaimer
The Software provides an optional **AI Mode** (`MockAIProvider`, `OllamaProvider`, and external OpenAI-compatible API providers such as Groq, FreeLLM, OpenRouter, Gemini, DeepSeek, Mistral, or custom endpoints). While Qodely-Cheap architecturally enforces that all AI-generated outputs pass strictly through security pre-checks and the deterministic Qodely-Cheap `Validator` and `Transpiler` (`DEC-004`), **a passed syntax validation is NEVER a guarantee of semantic correctness, fitness for purpose, or runtime security**. You remain solely responsible for reviewing, testing, and verifying all `.qc` and exported `.py`, `.js`, and `.java` code prior to execution or deployment.

---

## 7. High-Risk & Safety-Critical Exclusion (EU AI Act Annex III)
The Software is a general-purpose software development tool. It is not fault-tolerant and is **not** designed, certified, or intended for use in high-risk or safety-critical environments — including medical devices, nuclear facilities, aviation, autonomous vehicles, law enforcement, biometric identification, or critical infrastructure under **Art. 6 and Annex III of the EU AI Act (Regulation (EU) 2024/1689)**.

---

## 8. Warranty & Liability (Bifurcated Multi-Jurisdictional Clause)

### 8.1 For Users Subject to German / EU Mandatory Law (BGB §§ 305–310 Compliance)
- **a) Unlimited Statutory Liability:** Licensor shall be liable without limitation for damages resulting from **intent (*Vorsatz*)** or **gross negligence (*grobe Fahrlässigkeit*)**, for injury to **life, body, or health**, under the **German Product Liability Act (*ProdHaftG*)**, and within the scope of any expressly assumed written guarantee.
- **b) Essential Contractual Duties (*Kardinalpflichten*):** In the event of a slightly negligent breach of an essential contractual duty whose fulfillment is indispensable for the proper execution of this Agreement and on whose observance you may regularly rely, Licensor's liability shall be limited to the foreseeable damage typical for this type of contract.
- **c) Gratuitous / Free-of-Charge Provision (§§ 521, 599 BGB):** Where the Software is provided **free of charge** (e.g., `v0.1.1` preview/evaluation builds), statutory liability reductions under **§§ 521, 599 BGB** apply (liability restricted to intent, gross negligence, and fraudulently concealed defects).
- **d) Exclusion of Further Liability:** Any further liability of Licensor — regardless of legal grounds — is excluded. This also applies in favor of Licensor's legal representatives and vicarious agents.

### 8.2 For Users Subject to US / Common Law & Other Jurisdictions
**TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE LAW, THE SOFTWARE IS PROVIDED "AS IS" AND "AS AVAILABLE" WITHOUT WARRANTIES OF ANY KIND, WHETHER EXPRESS, IMPLIED, OR STATUTORY, INCLUDING IMPLIED WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, AND NON-INFRINGEMENT (UCC § 2-316). TO THE MAXIMUM EXTENT PERMITTED BY LAW, IN NO EVENT SHALL LICENSOR BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, CONSEQUENTIAL, OR PUNITIVE DAMAGES, OR ANY LOSS OF DATA, CODE, REVENUE, OR PROFITS ARISING OUT OF OR RELATED TO USE OF THE SOFTWARE.**

---

## 9. Third-Party Components
The Software bundles permissive third-party open-source runtime libraries (including Python, FastAPI, Starlette, Pydantic, Uvicorn, AnyIO, Click, and PyWebView) and vendored frontend assets under their respective licenses as documented in [`THIRD_PARTY_NOTICES.md`](../../THIRD_PARTY_NOTICES.md). Those components remain governed solely by their original license terms.

---

## 10. Governing Law, Jurisdiction & Severability
Unless mandatory consumer protection laws of your habitual residence prevail (Art. 6 Rome I Regulation), this Agreement is governed by the laws of **[GOVERNING_JURISDICTION — e.g., the Federal Republic of Germany]**, excluding the UN Convention on Contracts for the International Sale of Goods (CISG). If any provision of this Agreement is held invalid or unenforceable, the remaining provisions shall remain in full force and effect.

**Licensor Contact:**  
[LICENSOR_NAME] (RobinBendy)  
[LICENSOR_ADDRESS]  
Email: [CONTACT_EMAIL]
