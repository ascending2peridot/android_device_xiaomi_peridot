# Provenance of Peridot Optical / ALS Model Data

These compact binary files contain board-specific optical sensor calibration
and panel model parameters for POCO F6 (`peridot`, SM8635). They are kept
strictly separate from the clean-room source code in `hardware/xiaomi/citsensor/`
and installed to `/odm/etc/sensors/config/`.

| File | Size (B) | Format | Payload CRC-32 | SHA-256 | Source |
| :--- | ---: | :--- | :--- | :--- | :--- |
| `citsensor_white_model.bin` | 393648 | `CITWMDL1` v1 (LE `f64`) | `0x78221d7c` | `1f9fb123747edc33973e586a8a5d75bcfa7e23c42f62d43347e971722e9d80d7` | `docs/citsensor/evidencias-runtime/109-white-weights.json` + `MAXS_Sec = 342801.2643` (Panel B `n16t_42_02_0a` & Panel A `n16t_36_0f_0b`) |
| `citsensor_rgb_geom.bin` | 2648 | `CITRGEOM` v1 (LE `f64`) | `0x3204720e` | `3b7e74e3a91ab62ea295a63f6ad96c9c7bfc85ca3bfa2a96a1b6d81fdb34346e` | Panel B & Panel A static outer(14)/middle(84)/inner(64) ring weight tables (`docs/citsensor/evidencias-runtime/110-parseRgb-init-weights.txt`, verified 0 ULP against `47-frida-weights.json`) |
