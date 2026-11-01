# Third-Party Notices and Attributions

This project incorporates third-party models and reference assets:

## Frame and Key-top for M5Stack CardKB (CKB_119)
- **Creator**: n602 ([@n602](https://www.thingiverse.com/n602))
- **Source**: [Thingiverse Thing 3359571 - Frame and Key-top for M5Stack CardKB](https://www.thingiverse.com/thing:3359571)
- **License**: Creative Commons Attribution-ShareAlike 4.0 International ([CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/))
- **Assets**: `./3D Models/CardKB Case/CKB_119/CKB_119b.stl`, `./3D Models/CardKB Case/CKB_119/CKB_119_.stp`, `./3D Models/CardKB Case/CKB_119t/CKB_119t_.stl`
- **Description**: 3D-printable bottom frame tray (`CKB_119b`) and integral flexible key-top layer (`CKB_119t`) for M5Stack CardKB.

## M5Stack CardKB ATMega8A STEP Model
- **Creator**: Jason Febbraro
- **Source**: [GrabCAD Library - M5Stack CardKB ATMega8A](https://grabcad.com/library/m5stack-cardkb-atmega8a-1)
- **Asset**: `./3D Models/CardKB Case/Model/M5Stack CardKB ATMega8A.step`
- **Description**: Detailed 3D CAD STEP model of the M5Stack CardKB ATMega8A unit.

## THQWGD001C 1U Wheel Encoder with Tactile Button
- **Creator**: Taro Hayashi ([@w_vwbw](https://x.com/w_vwbw))
- **Source**: [GitHub - Taro-Hayashi/THQWGD001](https://github.com/Taro-Hayashi/THQWGD001)
- **License**: Creative Commons Attribution 4.0 International ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))
- **Assets**: `./3D Models/THQWGD001C/THQWGD001C_base.stp`, `./3D Models/THQWGD001C/THQWGD001C_board.stp`, `./3D Models/THQWGD001C/THQWGD001C_cover.stp`, `./3D Models/THQWGD001C/THQWGD001C_full.stp`, `./3D Models/THQWGD001C/THQWGD001C_shaft.stp`, `./3D Models/THQWGD001C/THQWGD001C_spacer.stp`, `./3D Models/THQWGD001C/THQWGD001C_wheel_curve.stp`, `./3D Models/THQWGD001C/THQWGD001C_wheel_flat.stp`
- **Description**: 3D CAD STEP models for 1U wheel encoder with tactile button. Unmodified upstream CAD files.

---

## License Boundary

- **Boundary Commit**: `82ebe23098aca6d0066bdba1f676ed112b250518`
- **Terms Prior to Boundary**: All commits up to and including `82ebe23098aca6d0066bdba1f676ed112b250518` were released under the [MIT License](licenses/MIT.txt).
- **Terms After Boundary**: All subsequent source code, scripts, and documentation changes are released under the GNU Affero General Public License v3.0 or later ([AGPL-3.0-or-later](../LICENSE)).
- **Irrevocability**: Under copyright law, licenses granted for existing distributions and historical commits cannot be retroactively revoked. Downstream users who obtain historical snapshots of the codebase up to commit `82ebe23098aca6d0066bdba1f676ed112b250518` retain rights granted under MIT. All subsequent developments, improvements, and network deployments incorporating post-boundary revisions are subject to the terms of the AGPL-3.0.
- **Audit Verification Command**:
  ```bash
  git rev-list --reverse 82ebe23098aca6d0066bdba1f676ed112b250518..HEAD
  ```
