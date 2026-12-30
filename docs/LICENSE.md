# Project Licensing

This repository uses a multi-license structure based on asset type and path. WhiskerFrame custom code (the repository's Stack A) is licensed under MPL-2.0, while third-party hardware assets and separate upstream system packages retain their own licenses.

## Code, Scripts, and Technical Documentation

- **Current custom code, scripts, firmware, and technical documentation:** Mozilla Public License 2.0 ([MPL-2.0](../LICENSE)).
- **Historical boundary:** commits up to and including `82ebe23098aca6d0066bdba1f676ed112b250518` were released under the [MIT License](licenses/MIT.txt) and remain available under those terms.
- **Historical AGPL snapshots:** snapshots published between the MIT boundary and this licensing transition were made available under AGPL-3.0-or-later; those historical snapshots remain available under their original terms. Going forward, current and future WhiskerFrame custom code is distributed under MPL-2.0.
- **Copyright:** Lyra Solutions and WhiskerFrame contributors, 2026.

## 3D Models and CAD

### M5Stack CardKB Enclosure (`3D Models/CardKB Case/`)

- Licensed under the Creative Commons Attribution-ShareAlike 4.0 International License ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)).
- Upstream `CKB_119_.stp` and derivative works in this directory are based on the upstream CC BY-SA 4.0 design by n602 (Thingiverse Thing 3359571) and are **not** covered by MPL-2.0. Attribution details are in [`docs/NOTICE.md`](NOTICE.md).
- The excluded upstream reference mesh `CKB_119t_.stl` has been removed from the repository and is not distributed.

### THQWGD001C 1U Wheel Encoder with Tactile Button (`3D Models/THQWGD001C/`)

- Licensed under CC BY 4.0, copyright Taro Hayashi, source `github.com/Taro-Hayashi/THQWGD001`; attribution details are in [`docs/NOTICE.md`](NOTICE.md). These files are not MPL-2.0 and not CC BY-SA.

## Artistic Assets (`assets/`)

- **Artwork by Cess (historical):** artwork formerly located under `assets/images/cess/` was removed from the tree at HEAD. Earlier versions containing it remain the artist's work and are excluded from the project software license. See [`docs/NOTICE.md`](NOTICE.md#artwork-by-cess-historical) for historical attribution.
- **Original placeholder icon (`assets/images/lyra/lyra-icon-32.png`):** original asset created for WhiskerFrame and licensed under MPL-2.0 with the project code.

## Separate Upstream System Packages

Upstream PiKVM components, including `kvmd` and `uStreamer`, are licensed under GPL-3.0-or-later. They are not vendored into this repository and are not combined with WhiskerFrame's MPL-2.0 code. When deployed on the same host, they remain separate system packages installed and updated independently under their own licenses. WhiskerFrame's MPL-2.0 license does not alter or supersede the GPLv3 terms of those upstream packages.

## Third-Party Notices and Attribution

For full attribution of upstream models, authors, sources, and detailed license notices, see [`docs/NOTICE.md`](NOTICE.md).
