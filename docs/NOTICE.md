# Third-Party Notices and Attributions

This project incorporates third-party models and reference assets:

## Frame and Key-top for M5Stack CardKB (CKB_119)

- **Creator**: n602 ([@n602](https://www.thingiverse.com/n602), [@n602_NA](https://x.com/n602_NA))
- **Source**: [Thingiverse Thing 3359571 - Frame and Key-top for M5Stack CardKB](https://www.thingiverse.com/thing:3359571) *(Unverifiable via automated bot check due to HTTP 403 / Cloudflare challenge; confirmed by upstream creator n602 via tweet; operator confirmation requested in browser)*
- **License**: Creative Commons Attribution-ShareAlike 4.0 International ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/))
- **Tracked Asset**: `./3D Models/CardKB Case/CKB_119/CKB_119_.stp` (original upstream STEP CAD model; SHA-256: `bb4c78bdfa2a926b1718452057bd2b1cdfdcbfef358dd7172a11c553d0fb3b04`)
- **Untracked Reference Files (not distributed)**: `./3D Models/CardKB Case/CKB_119/CKB_119b.stl` (not distributed), `./3D Models/CardKB Case/CKB_119t/CKB_119t_.stl` (not distributed)
- **Description**: 3D-printable bottom frame tray (`CKB_119b`) and integral flexible key-top layer (`CKB_119t`) for M5Stack CardKB. Upstream reference and base geometry.

## M5Stack CardKB ATMega8A STEP Model

- **Creator**: Jason Febbraro
- **Source**: [GrabCAD Library - M5Stack CardKB ATMega8A](https://grabcad.com/library/m5stack-cardkb-atmega8a-1) *(Unverifiable via automated bot check due to HTTP 403 / CloudFront)*
- **Status in Repository**: Used privately as a dimensional reference; not distributed. The STEP file has never been committed to git history, is not listed as an asset of this repository, and is excluded from all public distribution packages and releases.
- **Redistribution & Usage Terms**: Under GrabCAD Terms of Use ([grabcad.com/terms](https://grabcad.com/terms) - unverifiable via bot due to HTTP 403), GrabCAD Library submissions are licensed to users for personal, internal, and non-commercial reference use only. Public redistribution is not permitted, and commercial exploitation requires explicit permission from the original creator.
- **Reference Options**:
    1. Obtain explicit redistribution permission from creator Jason Febbraro.
    2. Create an original CAD reference model from physical caliper measurements and M5Stack's published technical dimensional drawings.

## THQWGD001C 1U Wheel Encoder with Tactile Button

- **Creator**: Taro Hayashi ([@w_vwbw](https://x.com/w_vwbw))
- **Source**: [GitHub - Taro-Hayashi/THQWGD001](https://github.com/Taro-Hayashi/THQWGD001) *(Verified HTTP 200)*
- **License**: Creative Commons Attribution 4.0 International ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))
- **Description**: 3D CAD STEP models for 1U wheel encoder with tactile button. Unmodified upstream CAD files verified against upstream repository.
- **Assets & Checksums (SHA-256)**:
    - `3D Models/THQWGD001C/THQWGD001C_base.stp`: `34c58c9a389e56c37e1da7c8182b0b8326ea9cad4e0017efd1d296f1b5b720a0`
    - `3D Models/THQWGD001C/THQWGD001C_board.stp`: `b2f132c87adc5cab469dfaf42013af18f02e5907ed4e9b745970d63868d9a971`
    - `3D Models/THQWGD001C/THQWGD001C_cover.stp`: `3009540326bd74ccbdc18f392067760ca0e064b4af8581b8a684c7750caf7ac3`
    - `3D Models/THQWGD001C/THQWGD001C_full.stp`: `882bcd4918997e4743d465d213afe8541ff951f9614c7be7e2c42704217356b2`
    - `3D Models/THQWGD001C/THQWGD001C_shaft.stp`: `b745ee160b9b973b74e46a10e7c6ef4be157733ef3693b264e0224a76c0d9d44`
    - `3D Models/THQWGD001C/THQWGD001C_spacer.stp`: `073ade93a64968ab0540abadf5aeb03d52dbae1cb21376692f6a8c0e9aab7672`
    - `3D Models/THQWGD001C/THQWGD001C_wheel_curve.stp`: `5d02d2a5db3c206fdda918ce2d01030252fcbe9e611120d227de8d93bdd40eca`
    - `3D Models/THQWGD001C/THQWGD001C_wheel_flat.stp`: `44587d294f069344e64ab126522de84fe2eb003cbae540fba3a1df6fa36cc118`

## Derived Works

The following models and distributions are derived from upstream Creative Commons works and licensed under the inherited terms of CC BY-SA 4.0:

### Enclosure Lineage (CKB_119)

Older exploratory revisions (`CKB_119-lyra-rev0.FCStd` through `rev4.FCStd`) are intermediate work files and are not distributed in repository releases.

*Verification Note*: CAD source files (`.FCStd` and `.step`) embed generation timestamps upon export and are verified by exact analytical geometry metrics (volume, bounding box, center of mass, face/edge/vertex counts) rather than file hashes. Only exported STL mesh files are hash-reproducible across replay runs.

| Derivative File | Derived From | License | Modification Summary (Details: [`docs/dev/ai/reproducibility/3d-models.md`](dev/ai/reproducibility/3d-models.md)) |
| --- | --- | --- | --- |
| `3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev2.FCStd` *(not distributed)* | `CKB_119_.stp` (n602) | CC BY-SA 4.0 | Clover modifier keys (4.0mm), shaved modifier corridors (X=41.40mm), widened perimeter wall (+2.00mm). |
| `3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev3.FCStd` *(not distributed)* | `CKB_119_.stp` (n602) | CC BY-SA 4.0 | Reverted modifiers, flush Grove connector opening, excised inter-key teeth. |
| `3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4.FCStd` *(not distributed)* | `CKB_119_.stp` (n602) | CC BY-SA 4.0 | Corrected mating orientation, zero clash (0.0000 mm³ interference volume) between key-top and tray. |
| `3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_b.FCStd`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_b.step`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_b.stl`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_b_print.stl` | `CKB_119_.stp` (n602) | CC BY-SA 4.0 | Bottom enclosure tray: geometry is UNCHANGED from n602's bottom frame (`Part__Feature`), only translated/rotated into assembly coordinates (`_print.stl` pre-oriented rim-down on build plate at ZMin=0, matching n602 `CKB_119b.stl`). |
| `3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_t.FCStd`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_t.step`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_t.stl`<br>`3D Models/CardKB Case/CKB_119/CKB_119-lyra-rev4_t_print.stl` | `CKB_119_.stp` (n602) | CC BY-SA 4.0 | Flexible living-hinge key-top plate: jailbar removal across Rows 0–3, key window-corner squaring, Row 0 ceiling flattened (Y=24.80mm), inter-key teeth excised (`_print.stl` pre-oriented flat back on build plate at ZMin=0, keys face-up, matching n602 `CKB_119t_.stl`). |

### Thingiverse Remix Publication

- **Title**: `M5Stack CardKB Frame and Key-Top: Remix by Lyra Phasma`
- **URL**: [Thingiverse Thing 7380607](https://www.thingiverse.com/thing:7380607) *(Unverifiable via automated bot check due to HTTP 403 / Cloudflare challenge)*
- **License**: Creative Commons Attribution-ShareAlike 4.0 International ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/))
- **Relationship to Rev 4**: Public Thingiverse release page hosting the 3D-printable mesh exports (STL) of the CardKB enclosure remix derived from n602's Thing 3359571.

## Correspondence

### Correspondence with upstream creators

This correspondence documents good-faith compliance with CC BY-SA 4.0 and is not itself a license grant; the upstream license terms govern.

#### Tweets to n602

I ([@whi_nyaan](https://x.com/whi_nyaan)) replied to [n602](https://x.com/n602_NA)'s [prior tweet](https://x.com/n602_NA/status/1809207988001104124).

|                           Link                           |                 From                  |                                                                                Original Text                                                                                 |                                                                                                                                                                                                 Machine Translation                                                                                                                                                                                                 |
| :------------------------------------------------------: | :-----------------------------------: | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------: | :-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------: |
| [#1](https://x.com/whi_nyaan/status/2078424069561790503) | [@whi_nyaan](https://x.com/whi_nyaan) | @n602_NA 初めまして！CardKBのデザインがとても素敵で、リミックス版を制作しました。ライセンスやキット販売の件でご相談があり、DMをお送りしたいのですが、DMを開放していただくか、DMをいただけないでしょうか？よろしくお願いいたします！🙇‍♀️<br><br>敬意を込めて。<br>少女猫ハッカー、Lyra Phasmaより 🐱 |                                                  @n602_NA Nice to meet you! I really love the CardKB design, so I created a remix version. I'd like to discuss licensing and kit sales, and I'd like to send you a DM. Could you please open your DMs or send me a DM? Thank you very much! 🙇‍♀️<br><br>With respect,<br>Lyra Phasma, the girl cat hacker 🐱                                                  |
| [#2](https://x.com/whi_nyaan/status/2078426341943435675) | [@whi_nyaan](https://x.com/whi_nyaan) |                                                  参考までに、リミックス・改変したデータはこちらで公開しています： https://www.thingiverse.com/thing:7380607                                                  |                                                                                                                                                 For reference, the remixed and modified data is publicly available here: https://www.thingiverse.com/thing:7380607                                                                                                                                                  |
| [#3](https://x.com/n602_NA/status/2078440058525499715)  |    [n602](https://x.com/n602_NA)     |              初めまして そのthingに興味を持って頂き、有難うございます。 それには CC BY-SA 4.0 ライセンス が設定されていますので、BY/SAの義務を負えば、改編も商業利用も可能です。 そういった理由から、私は、ライセンス変更については不要なのではないか、と考えています。 (続く)               | Nice to meet you. Thank you for your interest in that thing. It is governed by the CC BY-SA 4.0 license, so as long as you fulfill the BY/SA obligations, modifications and commercial use are permitted. For that reason, I think a license change is probably unnecessary. (continued) |
| [#4](https://x.com/n602_NA/status/2078440061327315187)  |    [n602](https://x.com/n602_NA)     |                             DMについてですが、私が普段Xをあまり使っておらず、また、個別のやり取りをするのが苦手なため、今回はご遠慮させて下さい。 ご期待に沿えず、申し訳ありません。 では、リミックスを楽しんで下さい！                              |                         As for DMs, I don't use X very much on a regular basis, and I'm not good at one-on-one exchanges, so I'll pass on that this time. I'm sorry I can't meet your expectations. Well then, please enjoy remixing!                          |

## Artwork by Cess (historical)

Artwork by Cess_.2 (https://www.facebook.com/Cesstwo44) was published in an earlier commit; permission status unverified; removed from HEAD in 8afee37; history retains it. Earlier versions that contain it remain the artist's work and are not covered by this repository's license.

---

## License Boundary

- **Boundary Commit**: `82ebe23098aca6d0066bdba1f676ed112b250518`
- **Terms Prior to Boundary**: All commits up to and including `82ebe23098aca6d0066bdba1f676ed112b250518` were released under the [MIT License](licenses/MIT.txt).
- **Terms After Boundary**: All subsequent source code, scripts, and documentation changes are released under the GNU Affero General Public License v3.0 or later ([AGPL-3.0-or-later](../LICENSE)).
- **Irrevocability**: Under copyright law, licenses granted for existing distributions and historical commits cannot be retroactively revoked. Downstream users who obtain historical snapshots of the codebase up to commit `82ebe23098aca6d0066bdba1f676ed112b250518` retain rights granted under MIT. All subsequent developments, improvements, and network deployments incorporating post-boundary revisions are subject to the terms of the AGPL-3.0. This split is permanent.
- **Audit Verification Command**:

  ```bash
  git rev-list --reverse 82ebe23098aca6d0066bdba1f676ed112b250518..HEAD
  ```
