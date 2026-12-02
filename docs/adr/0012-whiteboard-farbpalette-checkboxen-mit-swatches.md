# ADR 0012: Whiteboard-Farbpalette — eine Checkbox (mit Farb-Swatch) pro Markerfarbe

*Status:* accepted (2026-12-02, User-Anfrage: „in der collapsible
Erweiterte-Optionen-Fläche eine Checkbox für jede Farbe (mit kleinem
Farb-Swatch daneben), ausgehend von den Farben in wb.pdf; angekreuzt = diese
Farbe wird nicht invertiert" — dann „mach mal die 15")
*Entscheider:* Supervisor
*Branch:* `feature/whiteboard-palette` (von `main` @ v0.9.0)

## Kontext

Der Whiteboard-Export des Users (`wb.pdf`) nutzt einen bestimmten Satz an
Markerfarben. Die GUI hat heute **vier generische** „Markerfarben
erhalten"-Checkboxen (Rot/Grün/Blau/Gelb, `MARKER_COLOUR_VARS`), die auf die
**Namens-Farben-Heuristik** `keep_colors={red,green,blue,yellow}` →
`processing.color_mask` (Kanaldominanz Δ=40, min. 80) mappen. Das ist eine
grobe Näherung: „irgendein Rot" (`R > G+40 ∧ R > B+40`) ≠ die **konkrete**
Markerfarbe `#F75858` des Boards. Für ein Board mit 15+ spezifischen
Markerfarben ist diese Granularität zu grob und nicht ausreichend
kontrollierbar.

**Analyse `wb.pdf`** (PyMuPDF `page.get_drawings()`, Vektorebene — kein
Anti-Aliasing-Rauschen wie bei der Raster-Ebene): 1 Seite (A4 595×842 pt),
437 Zeichen-Items, **alle Typ `f` (Fill)** — das Whiteboard exportiert
Markerstriche als **gefüllte Formen** (keine Stroke-Operatoren), daher liegen
alle Farben im `fill`-Feld. 20 eindeutige Fill-Farben → **15 farbig**
(Chroma = `max(Kanal) − min(Kanal)` ≥ `HEX_MIN_CHROMA` = 24) + **5 neutral**
(`#D7D7D7`×86 = vermutlich die Board-Fläche selbst, `#FFFFFF`, `#999999`,
`#616061`, `#131519`) — die Neutrals sind keine Markerfarben und werden
herausgefiltert. Die 15 farbigen Farben bilden die Palette. **User-Notiz
(2026-12-02):** „eigentlich sinds 16 farben … und noch eine Handvoll im
Raster … aber egal, mach mal die 15" — eine 16. Farbe (und Raster-/
Anti-Aliasing-Farben) wird später manuell untersucht; die 15 Vektor-Farben
sind die reale Palette.

## Entscheidung

### D1: Palette als statische Konstante (neues Modul `smartboard_invert/palette.py`)

* `WHITEBOARD_PALETTE`: geordnetes Tuple aus `(hex_label, (r, g, b),
  german_name)` für die 15 Farben in Anzeige-Reihenfolge. `hex_label` =
  Großschreibungs-6-Std-Hex (RGB); `(r, g, b)` = exakte Integer-Kanäle (0–255);
  `german_name` = approximativer, menschenlesbarer Label zur Wiedererkennung
  (Swatch + Hex sind die **maßgeblichen** Identifikatoren).
* `DEFAULT_KEEP_HEXES = frozenset({"F75858", "33A34D"})`: standardmäßig
  angekreuzte Farben = der **rote + grüne Marker des Users** — reproduziert
  das historische Default-Verhalten (`keep_colors={red, green}`) für dieses
  Board, ausgedrückt als konkrete Board-Farben.
* **Statische Konstante** (nicht aus Datei geladen): die Board-Farben des
  Users sind ein fester Satz für diese Installation. Das
  „Zusätzliche Hex-Farben"-Feld ist die **Escape-Hatch** für jede Farbe, die
  NICHT in der Palette ist (z. B. die mögliche 16. Markerfarbe, die der User
  manuell identifiziert) — dieselbe Mechanik, **ohne Code-Änderung**.
* Alle 15 Farben haben Chroma ≥ 24 (`HEX_MIN_CHROMA`) → alle sind per
  `hex_keep_mask` exkludierbar (eine neutrale Farbe würde vom Chroma-Guard
  herausgefiltert und wäre wirkungslos).

### D2: Die 4 generischen Checkboxen werden durch 15 Palette-Checkboxen **ersetzt** (GUI)

* `MARKER_COLOUR_VARS` + `keep_red_var`/`keep_green_var`/`keep_blue_var`/
  `keep_yellow_var` werden entfernt.
* Pro Palette-Farbe: ein **Farb-Swatch** (kleines `Label` mit
  `bg="#<hex>"`, `relief="solid", bd=1` — dünner Rahmen, damit helle Farben
  wie Gelb/Hellrosa auf dem hellen Fenster sichtbar bleiben) + eine
  `Checkbutton` (Text = „HEX Name", z. B. „F75858 Rot").
* Grid-Layout im Advanced-Frame: **2 Farb-Units pro Zeile** (15 → 8 Zeilen);
  das Fenster wächst über den bestehenden `_adjust_window_height` (Fixed
  Geometry `660x…`).
* Jede Checkbox-`IntVar` in `self._palette_vars: dict[hex_label, IntVar]`.
* **Ersetzen, nicht ergänzen** (dokumentierte Annahme): die Palette sind
  die konkreten Board-Farben; die 4 generischen Namens-Farben waren die
  grobe Näherung; 19 Checkboxen (erweitern) wären überladen. Die
  Namens-Farben-Heuristik bleibt **CLI-only** (`--keep-colors`).

### D3: Angekreuzte Palette-Farben → Single-Color-Keep-Segmente → `keep_segments`

* Neue Methode `SmartboardGUI._palette_keep_segments()`: pro angekreuzter
  Palette-Farbe ein **Punkt-Segment** `((r, g, b), (r, g, b))` in
  User-facing RGB — exakt dieselbe Form, die `parse_keep_hex` für ein
  einzelnes `RRGGBB`-Token erzeugt. Damit fließen Palette und Hex-Feld
  identisch in `hex_keep_mask` (Abstand ≤ `HEX_TOL`=50 + Chroma-Guard ≥ 24).
* In `start_processing()` **und** `preview()`:
  `keep_segments = self._palette_keep_segments() + self._parse_keep_hex()`
  (Palette + manuelles Hex-Feld, per `hex_keep_mask` verORt).
* Die GUI übergibt jetzt `keep_colors=frozenset()` (die Namens-Farben-
  Heuristik ist im GUI nicht mehr ansprechbar).
* **Verhaltensänderung vs. P10-FR-2 (dokumentiert):** Der Default-GUI-Run
  behält jetzt Pixel bei, die den **zwei konkreten Default-Markern**
  (`#F75858`, `#33A34D`) per `hex_keep_mask` entsprechen (Abstand ≤ 50 +
  Chroma ≥ 24) — statt der Namens-Farben-Dominanz-Heuristik
  `keep_colors={red, green}`. Für die konkreten Marker des Users ist das
  **präziser** (exakte Markerfarbe, nicht „irgendein Rot/Grün").
  CLI-Default (`--keep-colors red,green`) bleibt unverändert.

### D4: Swatch-Rendering (Tkinter)

* `Label` mit `bg="#<hex>"`, kleiner fester Größe, `relief="solid", bd=1`
  (dünner Rahmen für helle Farben). **Keine Bilder** nötig → robust,
  plattformunabhängig, theme-unabhängig.

## Konsequenzen

* `smartboard_invert/palette.py` (neu): `WHITEBOARD_PALETTE` (15 Einträge)
  + `DEFAULT_KEEP_HEXES`.
* `smartboard_invert/gui.py`: Palette-Import; `MARKER_COLOUR_VARS` + die 4
  `keep_*_var` entfernt; Palette-Widget-Loop (Swatch + Checkbox);
  `_transform_options()` liefert `keep_colors=frozenset()`; neue Methode
  `_palette_keep_segments()`; `start_processing()` + `preview()` mergen die
  Palette-Segmente in `keep_segments`; Modul-Docstring aktualisiert.
* Tests: `tests/test_palette.py` (neu: wohlgeformt, eindeutige Hex,
  Hex↔RGB-Konsistenz, Chroma ≥ 24, Defaults = Rot+Grün + ⊆ Palette);
  `tests/test_gui.py` (die 4 Namens-Farben-Tests durch Palette-Tests ersetzt
  + neue Palette-Zähler/Defaults/Merge-Tests); `tests/test_processing.py`
  (Integration: die Default-Palette-Farben werden von `invert_or_remap`
  tatsächlich behalten).
* Doku: README (GUI-Abschnitt), INSTALL.md §3, spec.md Phase 11.
* Version: `0.9.0` → `0.10.0-dev` auf dem Feature-Branch (neues User-Feature;
  finale Versionsnummer beim Release entschieden).

## Bekannte Einschränkungen

1. Die Palette ist **statisch** (hard-codiert für die Installation dieses
   Whiteboards). Ein anderes Board mit anderen Markerfarben bräuchte eine
   Palette-Edit — out of scope (das Board des Users ist fix).
2. Eine Palette-Farbe mit Chroma < 24 (hypothetische künftige Edit) wäre
   **still wirkungslos** (`hex_keep_mask` Chroma-Guard filtert sie) —
   abgesichert durch `test_palette.py::test_all_palette_colours_are_chromatic`.
3. Das Checkbox-Label zeigt einen **approximativen** deutschen Namen (Swatch +
   Hex sind maßgeblich); die Namen sind eine Supervisor-Näherung, ausstehend
   auf der manuellen Verifizierung des Users.
4. Eine Farbe kann sowohl angekreuzte Palette-Eintrag **als** im Hex-Feld
   eingegeben sein → das identische Punkt-Segment steht zweimal in
   `keep_segments` (harmlos: dieselbe Maske wird verORt).
5. Die mögliche **„16. Markerfarbe"** (User-Notiz) ist NICHT in der Palette;
   der User fügt sie per Hex-Feld hinzu, sobald er sie identifiziert
   (keine Code-Änderung nötig).
