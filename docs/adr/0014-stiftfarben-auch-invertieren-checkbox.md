# ADR 0014: „Stiftfarben auch invertieren"-Checkbox (Grundfarben standardmäßig behalten)

*Status:* accepted (2026-12-02, User-Anfrage auf `feature/gui-qol-standalone`:
eine Checkbox „Stiftfarben invertieren" innerhalb der Inverter-Optionen;
User-Entscheidung = (B) „invertieren" mit Default „standardmäßig **nicht**
invertiert" — „die, die es doch auch invertieren wollen, können eine Checkbox
anhaken; alle, die es ganz genau wollen, setzen die Palette-Checkboxen manuell")
*Entscheider:* Supervisor
*Branch:* `feature/gui-qol-standalone` (post-v0.10.0; Version → `0.11.0-dev`)

## Kontext

`KEEPABLE_COLORS = frozenset({"red", "green", "blue", "yellow"})` sind die vier
„Grundfarben"/Markerfarben, die über die **Kanaldominanz-Heuristik**
(`processing.color_mask`, ADR 0002 D2) erkannt werden. Im CLI steuert
`--keep-colors` (Default `red,green`; `none` = alles invertieren), welche davon
**behalten** (nicht invertiert) werden.

Die GUI hat seit Phase 11 (ADR 0012) die namengebenden Grundfarben-Checkboxen
durch die konkrete Whiteboard-Palette ersetzt und schickt seither
`keep_colors = frozenset()` → die Grundfarben-Heuristik ist in der GUI
**inaktiv**; die GUI behält nur die konkreten Palette-Farben über
`keep_segments` (`hex_keep_mask`).

Der User möchte in der GUI wieder eine Steuerung über die vier Grundfarben:
standardmäßig sollen sie **nicht** invertiert werden (bleiben erhalten — das
sinnvolle Whiteboard-Default), und wer sie doch invertieren will, hakt eine
Checkbox an. Die Feinkontrolle bleibt über die Palette-Checkboxen.

## Entscheidung

### D1: Neue Checkbox „Stiftfarben auch invertieren" in den Inverter-Optionen

* `self.invert_marker_colours_var = IntVar(value=0)` — **Default 0 (unchecked)**
  in `advanced_frame`, direkt unter „Invert colours" (Row 1). Dadurch rücken
  `colour_toggle_btn` (Row 1 → 2) und `colour_frame` (Row 2 → 3) nach unten.
* **unchecked (Default)** → die vier Grundfarben werden **behalten** (nicht
  invertiert); **checked** → sie werden **invertiert** (aus dem Keep-Set
  entfernt). Der Label „… auch invertieren" drückt aus, dass dies die Board-
  Inversion ergänzt.

### D2: Wiring über `keep_colors` in `_transform_options()`

* unchecked → `keep_colors = KEEPABLE_COLORS` (alle vier behalten).
* checked → `keep_colors = frozenset()` (keine Grundfarben behalten → sie
  werden invertiert).
* Die Palette-/Hex-Mechanik (`keep_segments`) bleibt **unberührt** und wirkt
  unabhängig weiter (in der Keep-Maske per OR kombiniert). „Stiftfarben auch
  invertieren" steuert also **nur** die namengebende Grundfarben-Heuristik,
  nicht die konkrete Palette.

### D3: **Default-Verhaltensänderung (bewusst, dokumentiert)**

* **Vorher:** GUI schickte `keep_colors = frozenset()` → die Grundfarben
  (Kanaldominanz) wurden **invertiert**; nur die konkreten Palette-Farben
  (Default `F75858` + `33A34D`) blieben erhalten.
* **Nachher:** GUI schickt standardmäßig `keep_colors = KEEPABLE_COLORS` → die
  vier Grundfarben **bleiben erhalten**. Das ist eine bewusste
  Default-Änderung („Markerfarben standardmäßig erhalten"), die der User
  explizit will („standardmäßig nicht invertiert"). Das CLI-`--keep-colors`
  (Default `red,green`) bleibt unverändert.

## Konsequenzen

* `smartboard_invert/gui.py`: Import von `KEEPABLE_COLORS`; neue
  `invert_marker_colours_var` + Checkbox „Stiftfarben auch invertieren"
  (Row 1); `_transform_options()` liefert je nach Checkbox
  `KEEPABLE_COLORS` / `frozenset()`; Row-Shift `colour_toggle_btn` → Row 2,
  `colour_frame` → Row 3 (in `_toggle_colour_section` + `_on_invert_changed`);
  Modul-Docstring ergänzt.
* Bestehender Test `test_colour_widgets_live_in_colour_frame_not_advanced_frame`:
  `advanced_frame` hat jetzt **4** direkte Kinder (Invert-Checkbox,
  Stiftfarben-Checkbox, `colour_frame`, `colour_toggle_btn`) statt 3.
* Neue GUI-Tests: Checkbox existiert + Default unchecked; unchecked →
  `keep_colors == KEEPABLE_COLORS` und checked → `keep_colors = frozenset()`
  — jeweils e2e über `start_processing` → `process_pdf`; `keep_segments`
  (Palette/Hex) von der Checkbox **unverändert**. (Der `preview()`-Pfad hat
  keinen eigenen GUI-Test — die GUI-Suite testet `preview()` historisch gar
  nicht; er konsumt denselben `_transform_options()`-Dict, Risiko niedrig.)
* Version: `0.10.0-dev` → `0.11.0-dev` (neues Minor-Feature nach Released
  v0.10.0 auf dem selben Standalone-Branch).

## Bekannte Einschränkungen

1. Auch mit „Stiftfarben auch invertieren" **checked** bleiben die konkreten
   **Palette**-Farben (Default `F75858` Rot + `33A34D` Grün) erhalten — sie
   wirken über `keep_segments`, nicht über `keep_colors`. Wer auch die
   konkreten Marker invertieren will, hakt die Palette-Checkboxen ab.
2. „Beibehalten" der Grundfarben ist die **breite** Kanaldominanz-Heuristik
   (alle rot-/grün-/blau-/gelb-dominierten Pixel), nicht die exakten
   Palette-Farben — beide Mechaniken können gleichzeitig aktiv sein.
3. Die Checkbox bleibt auch bei **„Invert colours" AUS** sichtbar (sie sitzt
   direkt in `advanced_frame`, nicht im invert-gateden Farb-Unterbereich).
   In diesem Zustand ist sie **wirkungslos** — bei `invert=False` ruft die
   Pipeline `invert_or_remap` nicht auf, `keep_colors` hat also keinen Effekt
   (verifiziert: `processing.py` `enhance_image_ex` + `pdfpipeline.py`
   `_process_page`). Bewusst einfach gehalten (Power-User-Bereich, Standard =
   IN); ein Hide-Verhalten wie beim Farb-Unterbereich wäre nur kosmetisch.
