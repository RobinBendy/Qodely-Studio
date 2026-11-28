# NON-DISCLOSURE, TRADE SECRET & CONTRIBUTOR IP POLICY (CLOSED-SOURCE)

**Project:** Qodely-Cheap (`RobinBendy/Qdely`) & Qodely Studio  
**Version:** `0.1.2`  
**Classification:** Confidential & Proprietary — *All Rights Reserved*  
**Effective Date:** 2026-11-26

> *Legal Notice: Technical-legal confidentiality and contributor IP policy aligned with German GeschGehG, UrhG §§ 29/31a/69b, EU Directive 2016/943, and U.S. 18 U.S.C. §§ 1833(b), 1836 (DTSA). Does not constitute formal legal representation (keine Rechtsberatung i.S.d. RDG).*

---

## 1. Protected Trade Secrets (GeschGehG § 2 / EU Dir. 2016/943 / 18 U.S.C. § 1836 DTSA)
All non-public source code, documentation, and internal design materials of **Qodely-Cheap** (`RobinBendy/Qdely`) constitute protected **Trade Secrets (*Geschäftsgeheimnisse*)** of **[LICENSOR_NAME] (RobinBendy)**, including without limitation:
- the proprietary Python (131 commands), JavaScript (87 commands), and Java (103 commands) command registries and mapping tables (`src/qodely_cheap/modes/`),
- deterministic AST validation, type-inference, and code-generation algorithms,
- AI Mode system prompt architectures, repair-loop heuristics, and bypass security filters (`src/qodely_cheap/ai_mode/`),
- sandbox hardening and frozen desktop packaging internals (`src/qodely_cheap/security/`, `desktop.py`, `packaging/`),
- Qodely Studio frontend source code and proprietary themes/effects (`src/qodely_cheap/studio/static/`), and
- unreleased architectural designs (including planned C# and C++ language modes).

This policy, repository access controls, and `All Rights Reserved` proprietary notices constitute active **appropriate confidentiality measures** within the meaning of **§ 2 Nr. 1 lit. b GeschGehG**.

---

## 2. Confidentiality & Operational Security Obligations
Any employee, contractor, tester, advisor, or authorized collaborator granted access to the private repository, source archive (`qodely-cheap-project.zip`), or pre-release builds MUST:
1. keep all source code, internal architecture documents (`docs/*.md`), test suites, and build artifacts strictly confidential and use them solely for authorized work on Qodely-Cheap;
2. **never** publish, fork publicly, mirror, or upload any part of the closed-source codebase to public repositories, file-sharing services, or external AI services that retain prompts for model training without prior written approval;
3. enforce multi-factor authentication (2FA), encrypted storage, and least-privilege access on all machines holding repository copies;
4. never commit real API keys, tokens, `credentials.json`, or personal data to source control;
5. promptly return or securely destroy all confidential copies upon termination of access.

---

## 3. Intellectual Property Ownership & Rights Grant (Dual-Jurisdiction Clause)

### 3.1 U.S. / Common Law Assignment
To the extent permitted by applicable law, all authorized contributions (code, command specifications, documentation, UI assets, tests, and inventions) created for Qodely-Cheap are **"works made for hire"** for **[LICENSOR_NAME]**. To the extent any contribution does not qualify as a work made for hire, the contributor hereby irrevocably assigns all right, title, and interest worldwide in and to such contribution to **[LICENSOR_NAME]**.

### 3.2 German Copyright Law Grant (§§ 29, 31a, 69b UrhG)
Because copyright (*Urheberrecht*) as such is non-transferable *inter vivos* under **§ 29 (1) German UrhG**, every contributor hereby grants **[LICENSOR_NAME]** — exclusively, irrevocably, worldwide, perpetually, transferably, and sublicensably — the **exclusive right of use (*ausschließliches Nutzungsrecht*)** in and to all contributions for all known and unknown types of use (**§ 31a UrhG**), including full rights under **§ 69c UrhG** to reproduce, edit, translate, adapt, integrate, re-license, and distribute the contributions in closed-source binary form (`QodelyStudio.exe`). For employment relationships, **§ 69b UrhG** applies automatically.

### 3.3 Clean-Room & Third-Party License Warranty
Contributors represent that their contributions are original work and do **not** introduce unauthorized proprietary code or strong copyleft (`GPL` / `AGPL`) dependencies into the closed-source Qodely-Cheap runtime or `QodelyStudio.exe` build.

---

## 4. Mandatory U.S. Defend Trade Secrets Act (DTSA) Immunity Notice (18 U.S.C. § 1833(b))
Pursuant to **18 U.S.C. § 1833(b)**, an individual shall not be held criminally or civilly liable under any U.S. federal or state trade secret law for the disclosure of a trade secret that is made:
- **(A)** in confidence to a federal, state, or local government official, either directly or indirectly, or to an attorney, and solely for the purpose of reporting or investigating a suspected violation of law; or
- **(B)** in a complaint or other document filed in a lawsuit or other proceeding, if such filing is made under seal.

An individual who files a lawsuit for retaliation by an employer for reporting a suspected violation of law may disclose the trade secret to the attorney of the individual and use the trade secret information in the court proceeding, if the individual files any document containing the trade secret under seal and does not disclose the trade secret, except pursuant to court order.

---

## 5. Contact & Authorization
Written authorizations, NDA executions, and IP inquiries must be addressed to:  
**[LICENSOR_NAME] (RobinBendy)** — `[CONTACT_EMAIL]`
