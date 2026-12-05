# Theme And Display Maintenance

## Files

- `ui/theme.py`: palette, QSS, native control painting and visual animations.
- `ui/settings_window.py`: original six panels, layout, signals and settings binding.
- `ui/display_metrics.py`: uniform overlay reference size and scale calculation.
- `ui/overlay_painter.py`: existing visual layers, now normalized together.
- `core/factory_defaults.json`: portable release snapshot, with the existing configuration schema.
- `core/config.py`: existing validation, per-user persistence and profile selection.

Change the tokens at the top of `theme.py` for primary colors. Secondary state
colors and borders are grouped in the QSS below. Dynamic color swatches use
`swatch_style`. Native Windows title-bar colors also read the theme tokens.
Animation only affects painting. The status pulse stops when the window hides.

## Defaults

The snapshot was captured from the current user's saved configuration on
2026-12-06 and refreshed after the user's latest parameter changes. It includes
all four profiles and the enabled master state.
An existing per-user config or an adjacent legacy config still takes precedence.
Only a fresh installation or an explicit reset uses the bundled defaults.
No new keys were added to the user's configuration schema.

Update the tracked snapshot deliberately to change defaults for future builds;
the build never silently copies the developer machine's live settings.
PyInstaller includes the snapshot as a `core` data file. `AppConfig` remains the
validation baseline for older or incomplete configuration files.

## Resolution And DPI

The reference surface is 1707 x 1067 logical pixels, matching the original
2560 x 1600 screen at 150% Windows scaling. Every overlay layer shares the
uniform scale `min(width / 1707, height / 1067)`. Markers retain their shape,
while positions and safe areas retain their original normalized coordinates.
Qt applies the actual monitor's device pixel ratio once after painting.

This also means small game windows and static previews show proportionally
smaller markers. Numeric settings retain their original names and values.
Resolution and DPI change signals refresh the overlay. Window binding first
matches the screen name, then checks physical monitor bounds when Qt returns
an EDID model name instead of the Win32 display name.

## Verification And Build

```powershell
python -m unittest discover -s tests -v
python tools/render_theme_review.py current
python build.py
python tools/smoke_test_exe.py dist/Care3D_v2.exe
python tools/smoke_test_exe.py dist/Care3D_v2.exe --optional-features
```

The original regression suites use explicit baseline preferences and unscaled
geometry fixtures. `test_fluent.py` tests the actual bundled defaults, the actual
resolution transform, physical output at multiple DPIs, mixed-monitor binding,
wheel blocking and page-scroll forwarding, large fonts and animation lifetime.

Screenshots are generated under `build/theme-review/current`. They cover all six
tabs at compact, standard and large-font sizes. Packaging smoke checks use an
isolated per-user directory and leave the running installation untouched.
