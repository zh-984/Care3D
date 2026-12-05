# Liquid Glass Theme

The presentation is still native PyQt6. No web view or external UI runtime is
required. All existing control text, six panels, layout margins, configuration
fields and business signal connections are retained.

## Implementation

- `ui/liquid_glass.py`: palette tokens, static ambient canvas, separately cached
  blurred backdrop, smoked glass surfaces, directional optical edges, tactile
  button painting and animated segmented/tab indicators.
- `ui/theme.py`: native QSS metrics, glass sliders, linked value badges, toggles,
  status capsule and public theme imports.
- `ui/settings_window.py`: imports the presentation subclasses and attaches the
  segmented indicator. Existing setting handlers and signal wiring are unchanged.

The palette uses cyan, violet, champagne, jade and rose accents over dark glass.
Colors identify feature groups, never parameter values: visual intensity is cyan,
response controls are violet, thresholds are champagne. The other tabs retain
their own feature accent. Sliders and badges share a tone, and selected profiles
and tabs tint their animated indicator. Pointer highlights stay local to buttons.
Material roles distinguish broad panels, dark inset value fields, quiet control
surfaces and the two navigation levels; no tiled grain or repeated inner bevels.

The blur applies to the application's ambient background, not to desktop or game
pixels. Foreground labels and controls are never passed through the blur effect.
Backdrop rendering is cached by window size; animation repaints only the affected
control. Press feedback transforms the painter without moving widget geometry.

The two selection indicators use `QPropertyAnimation` with a spring-like OutBack
curve. The hovered and pressed states interpolate independently. Sliders retain
their original click, drag and keyboard behavior. Wheel gestures scroll the
page and never edit sliders, number badges, spin boxes or dropdown selections,
including native numeric dialogs. Key headings, control labels and values are
one pixel larger. Their badges light
up from `sliderPressed` and clear from `sliderReleased`, without emitting extra
value changes. Animations stop or settle when their controls become hidden.

## Checks

```powershell
python -m unittest discover -s tests -v
python tools/render_theme_review.py current
python build.py
python tools/smoke_test_exe.py dist/Care3D_v2.exe
python tools/smoke_test_exe.py dist/Care3D_v2.exe --optional-features
```

`tests/test_liquid_glass.py` pins the original UI text, signal bindings and main
business handlers, checks the unchanged layout, and verifies indicator motion,
single-click behavior, badge linking and animation lifecycle.

Snapshots are written to `build/theme-review/current` for all six tabs at normal,
compact and 150% font settings. Both EXE smoke checks use isolated settings.
