# ADR 0013: „Alle auswählen/abwählen"-Button + Invert-gated Farbauswahl-Dropdown

*Status:* accepted (2026-12-02, User-Anfrage auf `feature/gui-qol-standalone`:
„zusätzlichen Button bei der Farbauswahl mit 'markiere/demarkiere alle' (gern
mit switchendem Label je nach Zustand, aber nicht sehr notwendig)" + „wenn man
die Checkbox 'Invert colours' nicht angehakt hat, ist die Farbauswahl ziemlich
unnötig — das alles in ein Dropdown machen, das nur ausklappt wenn 'Invert
colours' checked ist")
*Entscheider:* Supervisor
*Branch:* `feature/gui-qol-standalone` (= GUI-QoL + Whiteboard-Palette,
v0.10.0-Kandidat)

## Kontext

Phase 11 (ADR 0012) hat die GUI-Farbauswahl zu **15 Checkboxen mit
Farb-Swatches** ausgebaut (eine pro Markerfarbe des Boards) + das
„Zusätzliche Hex-Farben"-Feld. Beide Aufgaben betreffen dieselbe
Farbauswahl-Fläche im einklappbaren „Erweiterte Optionen"-Bereich
(ADR 0011, D1) und sind kleine GUI-QoL-Verfeinerungen des v0.10.0-Kandidaten.

Zwei Schmerzpunkte:
1. **15 Checkboxen einzeln zu setzen ist umständlich** — ein
   „alle ankreuzen bzw. alle abwählen"-Button wäre sinnvoll.
2. **Die Farbauswahl ist nur dann relevant, wenn auch invertiert wird.**
   „Invert colours" aus → es gibt nichts zu invertieren → „Markerfarben
   erhalten" / „Hex-Farben" sind bedeutungslos (die Farben würden ohnehin
   unverändert bleiben). Heute bleiben die 15 Checkboxen + Hex-Feld aber
   trotzdem sichtbar/anklickbar → irrelevante Bedienelemente.

## Entscheidung

### D1: „Alle auswählen / Alle abwählen"-Button (ein Button, switchendes Label)

* Ein Button `self.palette_select_all_btn` in der Farbauswahl-Fläche
  (`colour_frame`), rechts neben dem „Markerfarben erhalten"-Label.
* **Ein Button, zwei Zustände** („markiere/demarkiere alle"):
  - sind **nicht alle** Palette-Checkboxen angekreuzt → Button-Text =
    **„Alle auswählen"**, Klick setzt **alle** 15 Checkboxen auf 1.
  - sind **alle** angekreuzt → Button-Text = **„Alle abwählen"**, Klick setzt
    **alle** 15 Checkboxen auf 0.
  - Das Label zeigt also immer, was der Klick **als Nächstes tut**.
* **Scope:** nur die 15 Palette-Checkboxen (`self._palette_vars`). Das
  Hex-Feld wird **nicht** berührt (es ist eine Texteingabe, keine Auswahl).
* **Label-Sync:** jede Palette-`Checkbutton` bekommt
  `command=self._sync_select_all_label`; die Methode berechnet
  `all_checked = all(var.get() for var in self._palette_vars.values())` und
  setzt den Button-Text entsprechend. Da ein programmatisches
  `var.set(…)` vom Button die `command`-Callbacks NICHT feuert, ruft der
  Button-Handler nach dem Setzen alle Variablen **manuell**
  `_sync_select_all_label()` auf.
* Beim Erzeugen wird das Label einmalig initialisiert (Default = Rot+Grün
  angekreuzt → nicht alle → „Alle auswählen").

### D2: Farbauswahl wird ein eigenes, einklappbares Dropdown (`colour_frame`)

* Alle farbspezifischen Widgets wandern in ein neues Frame
  `self.colour_frame` (Kind von `advanced_frame`, grid-managed):
  „Markerfarben erhalten"-Label + „Alle auswählen/abwählen"-Button + die 15
  Palette-Units (Swatch + Checkbox) + „Zusätzliche Hex-Farben"-Label +
  Hex-`Entry` + Hinweis-Label.
* Ein neuer **innerer** Toggle-Button
  `self.colour_toggle_btn` („▸ Markerfarben & Hex-Farben") schaltet das
  `colour_frame` per `grid()`/`grid_forget()` um — analog zum bestehenden
  äußeren `advanced_btn` (ADR 0011, D1). **Collapsed by default.**
  Beim Ausklappen wechselt das Präfix „▸" → „▾".
* **State bleibt erhalten:** wie beim äußeren Toggle wird nur
  map/unmap (grid/grid_forget) gemacht, nie destroy — beim Zuklappen geht
  keine Checkbox-/Hex-Eingabe verloren.

### D3: Gating der Farbauswahl an „Invert colours"

* Die „Invert colours"-`Checkbutton` bekommt
  `command=self._on_invert_changed`.
* **„Invert colours" AUS (value=0)** → die Farbauswahl ist irrelevant:
  - `self.colour_toggle_btn.grid_forget()` (Button wird **versteckt**, nicht
    nur deaktiviert — weniger Clutter, entspricht „ist ja unnötig").
  - `self.colour_frame.grid_forget()` (wenn aufgeklappt → **forced-collapsed**).
  - `self.colour_toggle_btn.configure(text="▸ …")` — das Toggle-Präfix wird
    auf „▸" zurückgesetzt, damit ein Toggle, der nach invert ON wieder sichtbar
    wird, konsistent „geschlossen" liest (statt „▾" bei einer zugeklappten Section).
  - `_adjust_window_height()`.
* **„Invert colours" AN (value=1)** → Farbauswahl verfügbar:
  - `self.colour_toggle_btn.grid(row=1, column=0, sticky="w")` (wieder
    sichtbar, direkt unter der Invert-Checkbox).
  - Das `colour_frame` bleibt **zugeklappt** (der User klappt es per innerem
    Toggle auf); `_adjust_window_height()`.
* **Startzustand:** `invert_var` default = 1 (ON) → beim Erzeugen ist
  `colour_toggle_btn` bereits ge-griddet (Row 1), `colour_frame` noch nicht
  (collapsed). advanced_frame selbst bleibt collapsed by default (ADR 0011).

### D4: Neues Layout in `advanced_frame` (grid)

```
advanced_frame (pack-managed im master, collapsed by default):
  Row 0: [x] Invert colours                         (command=_on_invert_changed)
  Row 1: [▸ Markerfarben & Hex-Farben]              <- colour_toggle_btn
         (nur sichtbar wenn invert ON, s. D3)
  Row 2: colour_frame  (col 0, span 2; nur ge-griddet wenn inneres Toggle AN)
          ┌ Row 0: Markerfarben erhalten … (col 0, span 2) + [Alle auswählen] (col 2)
          ┌ Rows 1..8: 15 Palette-Units (2/Zeile)
          ┌ Row 9: Zusätzliche Hex-Farben:
          ┌ Row 10: [Hex-Entry]
          └ Row 11: (Hinweis-Label)
```

## Konsequenzen

* `smartboard_invert/gui.py`:
  - neue Widgets `self.colour_frame`, `self.colour_toggle_btn`,
    `self.palette_select_all_btn`;
  - neue Methoden `_on_invert_changed()`, `_toggle_colour_section()`,
    `_select_all_palette(select)`, `_toggle_select_all_palette()`,
    `_sync_select_all_label()`;
  - die 15 Palette-Units + Hex-Widgets werden von `advanced_frame` nach
    `colour_frame` verschoben (gleiche Widgets, anderes Parent-Frame);
  - `command=`-Callbacks auf Invert-Checkbox + jeder Palette-Checkbox;
  - `_set_controls_state()`/`_reset_ui()` bleiben unverändert (der Button-
    Walk deckt die neuen Controls automatisch ab; grid_forget-ete (unmapped) Widgets
    werden weiterhin korrekt re-aktiviert).
* Tests (`tests/test_gui.py`): neue Fälle — Button existiert + setzt alle
  Checkboxen; Label wechselt „Alle auswählen"↔„Alle abwählen" je nach Zustand;
  invert AUS → colour_frame + Toggle nicht sichtbar/aufgeklappt; invert AN →
  Toggle sichtbar; Auswahl-State überliefert (Zu-/Aufklappen + invert
  On/Off/On).
* Doku: spec.md Phase 12; README (GUI-Abschnitt) ggf. um „Alle
  auswählen/abwählen" + invert-gated Farbauswahl ergänzen.
* Version: bleibt `0.10.0-dev` (gleiche noch unreleased Dev-Version;
  keine Bump nötig).

## Bekannte Einschränkungen

1. Der „Alle auswählen/abwählen"-Button betrifft **nur** die Palette-
   Checkboxen, nicht das Hex-Feld (bewusste Scope-Entscheidung, s. D1).
2. „Invert colours" AUS **versteckt** den inneren Toggle (statt ihn nur zu
   deaktivieren). Konsequenz: ein User, der invert ausmacht und sich dann
   wundert, warum die Farbauswahl weg ist, muss invert wieder anhaken, um sie
   zurückzubekommen — das ist genau das beabsichtigte Signal („ohne Invert
   ist Farbauswahl wirkungslos").
3. Beim Umschalten invert AUS→AN ist das `colour_frame` wieder zugeklappt
   (früherer Aufklapp-Zustand wird nicht restauriert); die **Auswahl** der
   Checkboxen + Hex-Inhalt bleibt aber erhalten (nur map/unmap).
