# Third-Party Open-Source & Vendor License Notices (`THIRD_PARTY_NOTICES.md`)

**Product:** Qodely-Cheap & Qodely Studio (`QodelyStudio.exe`, Version `0.1.1`)  
**Proprietary Licensor:** RobinBendy — *All Rights Reserved* (see [`LICENSE`](LICENSE) and [`docs/policies/EULA.md`](docs/policies/EULA.md))  
**Audit Date:** 2026-11-26

> **Compliance Notice:** Qodely-Cheap and Qodely Studio are **closed-source, proprietary software**. The software bundles or interacts with the third-party components listed below under their respective original licenses. This audit confirms **zero strong copyleft (`GPL` / `AGPL`) runtime contamination** in `QodelyStudio.exe`.  
> *Hinweis: Technisch-rechtliche Compliance-Dokumentation; keine Rechtsberatung i.S.d. RDG.*

---

## 1. Runtime & Bundled Python Dependencies (`pyproject.toml` & `packaging/qodely_studio.spec`)

All runtime libraries bundled into `QodelyStudio.exe` use permissive licenses (`MIT`, `BSD-3-Clause`, `Apache-2.0`, `PSF-2.0`) compatible with closed-source proprietary binary distribution, subject to retaining copyright and license attributions:

| Component | Version (Audited) | License | Copyleft Risk | Attribution / Project URL |
|---|---|---|---|---|
| **Python Runtime (CPython)** | `>= 3.11` (`3.12.x`) | PSF-2.0 | None (Permissive) | Copyright © Python Software Foundation — https://docs.python.org/3/license.html |
| **FastAPI** | `>= 0.110.0` (`0.163.2`) | MIT | None (Permissive) | Copyright © Sebastián Ramírez — https://github.com/fastapi/fastapi |
| **Starlette** | `0.x` (`1.10.0`) | BSD-3-Clause | None (Permissive) | Copyright © Encode OSS Ltd. — https://github.com/encode/starlette |
| **Pydantic** | `>= 2.6.0` (`2.14.3`) | MIT | None (Permissive) | Copyright © Pydantic Services Inc. / Samuel Colvin — https://github.com/pydantic/pydantic |
| **pydantic-core** | `2.x` (`2.50.4`) | MIT | None (Permissive) | Copyright © Pydantic Services Inc. — https://github.com/pydantic/pydantic-core |
| **annotated-types** | `0.x` (`0.8.0`) | MIT | None (Permissive) | Copyright © Adrian Garcia Badaracco & contributors — https://github.com/annotated-types/annotated-types |
| **Uvicorn** | `>= 0.27.0` (`0.54.0`) | BSD-3-Clause | None (Permissive) | Copyright © Encode OSS Ltd. — https://github.com/encode/uvicorn |
| **AnyIO** | `4.x` (`4.16.0`) | MIT | None (Permissive) | Copyright © Alex Grönholm — https://github.com/agronholm/anyio |
| **Click** | `8.x` (`8.5.1`) | BSD-3-Clause | None (Permissive) | Copyright © Pallets — https://github.com/pallets/click |
| **h11** | `0.x` (`0.16.0`) | MIT | None (Permissive) | Copyright © Nathaniel J. Smith & contributors — https://github.com/python-hyper/h11 |
| **sniffio** | `1.x` (`1.3.1`) | MIT OR Apache-2.0 | None (Permissive) | Copyright © Nathaniel J. Smith & contributors — https://github.com/python-trio/sniffio |
| **idna** | `3.x` (`3.20`) | BSD-3-Clause | None (Permissive) | Copyright © Kim Davies — https://github.com/kjd/idna |
| **typing-extensions** | `4.x` (`4.16.0`) | PSF-2.0 | None (Permissive) | Copyright © Python Software Foundation — https://github.com/python/typing_extensions |
| **pywebview** *(optional desktop extra)* | `>= 5.0.0` | BSD-3-Clause | None (Permissive) | Copyright © Roman Sirokov — https://github.com/r0x0r/pywebview |

---

## 2. Build-Time & Development Tools (Not Imported at Runtime)

| Component | Role | License | Closed-Source Distribution Compatibility |
|---|---|---|---|
| **PyInstaller** (`>= 6.6.0`) | Build-time bundler for `QodelyStudio.exe` | GPL-2.0 **with Bootloader Exception** | Compatible with proprietary binaries per the PyInstaller Bootloader Exception, provided PyInstaller itself is not imported or modified inside the runtime application (`src/qodely_cheap/` does not import `PyInstaller`). |
| **Setuptools** (`>= 68.0`) | Build-time packaging | MIT | Build-time only; permissive. |
| **pytest** (`>= 8.0.0`) | Development/QA test runner | MIT | Explicitly excluded from `QodelyStudio.exe` (`excludes=["pytest", "unittest.mock"]` in `packaging/qodely_studio.spec`). |

---

## 3. Frontend Static Assets & Typography

| Component | Location | License | Attribution & Compliance Note |
|---|---|---|---|
| **GSAP (GreenSock Animation Platform)** `3.12.7` | `src/qodely_cheap/studio/static/vendor/gsap.min.js` | **Standard "No Charge" License (GreenSock / Webflow)** | `Copyright 2025, GreenSock. All rights reserved.` Subject to https://gsap.com/standard-license. **Commercial Distribution Check:** Retain the license header in `gsap.min.js`; before launching paid multi-user/seat commercial tiers of `QodelyStudio.exe`, verify current Webflow/GSAP Standard License terms for the chosen distribution model. |
| **IBM Plex Sans** | External stylesheet (`fonts.googleapis.com`) | SIL Open Font License 1.1 (OFL-1.1) | Copyright © IBM Corp. — Permissive font license. *(Privacy Note: See `docs/policies/PRIVACY_POLICY.md` regarding remote Google Fonts IP transmission; self-hosting `.woff2` font files is recommended prior to EU commercial release.)* |
| **JetBrains Mono** | External stylesheet (`fonts.googleapis.com`) | SIL Open Font License 1.1 (OFL-1.1) | Copyright © JetBrains s.r.o. — Permissive font license. |

---

## 4. Standard Permissive License Texts (Summary Reference)

### MIT License (Applies to FastAPI, Pydantic, pydantic-core, annotated-types, AnyIO, h11, sniffio)
> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

### BSD 3-Clause License (Applies to Starlette, Uvicorn, Click, idna, pywebview)
> Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met: (1) Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer. (2) Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution. (3) Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED.

### PSF License Version 2 (Applies to CPython Runtime & typing-extensions)
> Licensed under the Python Software Foundation License Version 2. Full text: https://docs.python.org/3/license.html
