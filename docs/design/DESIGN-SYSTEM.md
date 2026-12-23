# Design system

2026-12-19, review F1. How the app is built from the [brand](BRAND.md): tokens, components, motion, the three themes and accessibility. The app is WPF with WPF UI (Fluent). The
[screens](SCREENS.md) use only what is here.

**In the app now** means the resource exists and a test holds it. **To do** means it is specified here and listed in the [work plan](WORKPLAN.md).

## Principles

1. **The robot is the one loud thing.** One picture or one number leads each screen. Everything else is quiet: cards without shadows, one weight of border, no decoration.
2. **Colour always means something.** Blue, violet and teal are the three axes. Green, yellow, red and purple are states. Red, filled, is STOP. Nothing else has colour.
3. **Never by colour alone.** Every state has an icon and words; every axis has its name, its place and its motors' letters.
4. **A number says what it is, its unit and where it comes from.** A value that is worked out (the push) says so. A value that is not known is a dash, never a zero.
5. **True to the robot.** What is drawn larger than it is says so. What is assumed says so. Nothing glides that the robot did not do.
6. **Reachable with the keyboard, readable by Narrator, usable from two metres.** The person using it often has both hands on a robot.
7. **Stop is always in the same place**, bottom right, and Space and Esc work on every screen.

## Tokens

All in `app/src/BalanceControl.App/Resources/`. Views use keys only: `DesignSystemTests.Views_use_tokens_not_numbers` fails on a literal size, margin or radius outside `Resources/`.

| File | Holds | Rule |
|---|---|---|
| `Tokens.xaml` | space, padding, gaps, radii, strokes, sizes, elevation, motion | 4 px grid. A new size gets a name that says what it is for (`Size.Scene`), not how large it is |
| `Typography.xaml` | faces, the type ramp, text styles | no `FontSize` in a view; pick a `Text.*` style |
| `Colors.Light.xaml`, `Colors.Dark.xaml`, `Colors.HighContrast.xaml` | every brush with a meaning | the three files define the same keys (tested); a view uses `DynamicResource` |
| `Styles.xaml` | components built from the tokens | a component that appears on two screens lives here |
| `Icons.xaml` | glyph names | every glyph must exist in Segoe Fluent Icons (tested) |

### Colour

| Group | Keys | In the app |
|---|---|---|
| Axes | `Brush.Axis.Roll`, `.Pitch`, `.Yaw`; as a tint `Brush.Axis.RollSoft`, `.PitchSoft`, `.YawSoft` | now. Each is at least 4.5 : 1 on card and page, and none is a warm colour (tested) |
| The picture | `Brush.Scene.Body`, `.BodyEdge`, `.Wheel`, `.WheelSide`, `.Floor`, `.FloorLine`, `.Plumb`, `.Shadow` | now. The robot has no colour of its own |
| State | `Brush.Safe`, `.Caution`, `.Critical`, `.Demo`, `.Neutral`, each with `…Background` and, for text on a card, `…OnSurface` | unchanged, 4.5 : 1 as text (tested) |
| Stop | `Brush.Stop`, `.StopHover`, `.StopPressed`, `.StopForeground`, `.StopBorder`, `.StopDisabled` | unchanged |
| Brand | `Brush.Ink`, `Brush.OnInk`, `Brush.Brand.Ground`, `Brush.Brand.OnGround` | now. `InkAccent` puts the ink into the control library in light and dark: buttons, toggles, the selected page, pressed keys. A contrast theme keeps the colours Windows gives its controls |
| Charts and gauges | `Brush.Chart.*`, `Brush.Gauge.*` | a trace takes the colour of the axis it shows (styles `Trend.*`, `TelemetryPage.RateColour`); `Brush.Chart.Gyro` and `Brush.Chart.Wheel` are left for a robot with one balancing axis. Two traces of one axis: the second is dashed |
| Surfaces and text | WPF UI's own (`CardBackgroundFillColorDefaultBrush`, `TextFillColorPrimaryBrush`, …) | unchanged |

Surfaces have three levels and no more: page, card, and the subtle card for explanations. A dialog is the only raised surface.

### Type

| Style | Face, size / line | For |
|---|---|---|
| `Text.Display` | Segoe UI Variable Display 68 / 92, semibold | the countdown's word. **To do**: Bahnschrift |
| `Text.AtRobot` | Display 56 / 72 | the test conductor's instruction, read from where the robot is held |
| `Text.TitleLarge`, `Text.Title` | Display 40 / 52, 28 / 36, semibold | page titles |
| `Text.Subtitle`, `Text.BodyLarge` | Display 20 / 28, 18 / 24 | section titles, lead sentences |
| `Text.Body`, `Text.BodyStrong`, `Text.Secondary` | Text 14 / 20 | everything that is read |
| `Text.Caption`, `Text.CaptionStrong` | Small 12 / 16 | labels, notes, units |
| `Text.Readout` | **Bahnschrift** 40 / 52, semibold, tabular | the one number a card is about |
| `Text.Metric`, `Text.MetricLarge`, `Text.MetricSmall` | **Bahnschrift** 28, 40, 20, semibold, tabular | live numbers. In the app now: every live number changed face with this |
| `Text.Mono`, `Text.MonoLarge` | Cascadia Mono 13, 20 | frames, checksums, file names only |

Bahnschrift's figures differ in width unless tabular figures are on, so every read-out style sets `Typography.NumeralAlignment="Tabular"`. A number drawn in code (`FormattedText`) does the same.
Text sizes follow the user's "Text size" setting (`TextSize.cs`); nothing is set in pixels in a view.

A signed number always shows its sign, with a true minus (`−`, not a hyphen): `+1.4°`, `−0.5°`, `0.0°`.

### Space, shape, elevation

- Space: 4, 8, 12, 16, 24, 32 (`Space.XS` to `Space.XXL`). Page padding 32, card padding 16, cards 16 apart.
- Radius: 4 controls, 8 cards and STOP, 12 pills, 3 bars. Nothing else is rounded.
- Stroke: 1 hairline, 2 strong, 1.5 for drawn lines.
- Elevation: borders first. A shadow only under a dialog and under STOP.

### Motion

| Token | Value | For |
|---|---|---|
| `Motion.Fast` | 83 ms | a control answering a press |
| `Motion.Normal` | 167 ms | a card or banner appearing |
| `Motion.Slow` | 333 ms | a page's entrance |
| `Motion.Follow` | 0.15 s | a live value gliding to a new reading (the same constant as `WheelSpin.Ease`) |
| `Motion.Offset` | 8 px | how far an entrance slides |

Rules:

1. **Motion answers something**: a press, a page change, or the robot. Nothing moves to decorate.
2. **Live values glide, states cut.** A lean, a wheel, a bar follows its reading in 0.15 s. A state (armed, stopped, on trial) changes at once: a fade there would hide the moment it happened.
3. **The one cue that pulses** is "let go now" in the start guide, and the countdown's word. No other element pulses or blinks, ever. A warning does not blink.
4. **Reduced motion** (Windows "Animation effects" off) and screenshot runs: nothing glides, turns or slides. The picture shows the last reading; the numbers say the same (`Motion.Enabled`, tested).
5. A clock that animates runs only while its element is visible and something moves (`RobotScene`, `WheelSchematic`).

## Components

In `Styles.xaml` unless a file is named.

| Component | What it is | Use |
|---|---|---|
| `Card`, `Card.Large`, `Card.Subtle` | the three surfaces | `Card.Subtle` for explanations and empty states only |
| `Card.Accent` + `AccentBar` | a card with a 4 px bar on its left | the bar's colour is a tone or an axis, never decoration |
| **`AxisCard`** (data template for an `AxisReading`) | one axis: colour key, plain name, technical name, lean with its bar, the motors with speed and push and its bar | now, on the Robot page. Wherever an axis is shown in numbers |
| **`AxisBar`** (`Controls/AxisBar.cs`) | a bar that starts in the middle, with a tick at nothing | a signed value against a full scale. Never for a value that cannot be negative |
| **`Axis.Swatch`** | a 12 px square of an axis colour | beside a sentence about that axis |
| **`RobotScene`** (`Controls/RobotScene.cs`) | the robot drawn in three dimensions with its three axes | now, on the Robot page. See [Screens, Robot](SCREENS.md#robot) |
| **`RobotPicture`** (`Controls/RobotPicture.xaml`) | the same drawing, small and without names, with an `AxisTile` for each axis under it | where a run is watched: Drive. It only shows |
| **`AxisTile`** (data template for an `AxisReading`) | an axis in a third of a card: colour key, name, one number, push bar | under the small picture |
| `WheelSchematic` (`Controls/WheelSchematic.cs`) | a side view to scale that moves as the data says, with a dial for each reaction wheel, a scale for the drive wheel and their limits ([decision 54](../development/decisions.md)) | where the limits matter: the wheels card on Dashboard and Drive |
| `AttitudeIndicator` | the roll gauge of a robot with one balancing axis | the bicycle |
| `Pill`, `PillButton` | a state in a few words, with icon and tone | status bar, card headers. A pill that leads somewhere is a `PillButton` (tested) |
| `Banner`, WPF UI `InfoBar` | one sentence that must be read now | at most one on a screen; critical before caution |
| `Cue` | the large instruction of the start guide | one at a time |
| `StopButton`, `StopButton.Large` | STOP | the status bar, and large on the at-the-robot view. Nowhere else, and nothing else is red and filled |
| `KeyCap`, `KeyCapButton` | a key of the keyboard, drawn | wherever a key does something |
| `PadCell` | a cell of the direction pad | Drive |
| `Meter` | a thin bar from nothing to full | battery, a run's time |
| `StepDot`, `Check.Icon` | a step of a guide, a point of a checklist | guide, arm dialog |
| `Sparkline` (`Controls/Sparkline.cs`) | the last seconds of one value | beside a number, never by itself |
| `Text.Toned*`, `Icon.Toned` | text or an icon in a state's colour on a card | with `c:Semantic.Tone`; uses the `…OnSurface` colour so that it stays visible in high contrast (tested) |
| `TrialBanner` (`Controls/TrialBanner.xaml`) | a firmware on trial, or confirmed | Dashboard and firmware page; a card on trial, one line once confirmed |
| `SlotCard` (`Controls/SlotCard.xaml`) | one place for a program in the robot: name, slot, checksum | Firmware. What is not reported is said in words |
| `FlagList` (`Controls/FlagList.xaml`) | rules as sentences, each with a mark and a word | Firmware. A tick only for what is known |
| `ConnectPanel` (`Controls/ConnectPanel.xaml`) | the first screen | Dashboard, while there is no robot. `Size.Mark`, `Size.RobotPicture`, `Brush.RobotPicture` |
| `ConnectStepList` (`Controls/ConnectStepList.xaml`) | the steps of connecting, each with a mark and its name; one sentence, spoken once a step | Dashboard |
| `CountdownWord` (`Controls/CountdownWord.xaml`) | the word said now in Bahnschrift, with the bar that runs down to "Go!" | Countdown start. Set by the words, not by a clock |
| `Room` (`Controls/Room.cs`) | whether a view has room for a picture beside its words (`Size.Roomy.*`) | the views read from the robot: in a small window the words win |
| style `Scene` | the colours of `RobotScene`, the same wherever it stands; `Still="True"` for one kept moment | Robot, Drive, the last run |
| `RunTimeline` (`Controls/RunTimeline.cs`) | a recording over its time: three traces in axis colours, marks with words, a handle | Recordings. It only asks for a moment; `Size.Timeline` |
| `LevelView` (`Controls/LevelView.xaml`) | how far the robot is held from its balance point | only while hands hold it: the countdown and the start guide. `AxisBar.Mark` draws the limits |

Buttons: one primary button on a screen, the thing most people came to do. Everything else is a standard button. A button says what it does ("Find robots", "Set"), and the message after it uses the same word.

## Themes

| | Light | Dark | High contrast |
|---|---|---|---|
| File | `Colors.Light.xaml` | `Colors.Dark.xaml` | `Colors.HighContrast.xaml` |
| Page / card | `#F3F3F3` / `#FFFFFF` | `#202020` / `#2B2B2B` | the system's window colour |
| Chosen by | Settings: System, Light, Dark | | Windows, whenever a contrast theme is on |
| Backdrop | Mica | Mica | none |

- **Dark is the one to design first**: the app is used beside a robot, often in a workshop, and the screenshots in the documentation are dark and light in equal number.
- High contrast takes every colour from the system palette. Axis lines keep three different system colours where the palette has them; the tints become the grey-text colour so that a track still reads as a track. A real
  contrast theme switched on while the app is open is read again once Windows has settled (tested).
- A new brush goes into all three files in the same commit, or the test fails.

## Accessibility

| | Rule | Held by |
|---|---|---|
| Contrast | text and icons 4.5 : 1 on their surface; state and axis colours as text too; the STOP label on STOP | `DesignSystemTests` |
| Colour | no meaning by colour alone: states have icon and words, axes have names and places, wheel bands differ by dash and width | review; `UxTests` for toned text |
| Keyboard | every action has a key or is reached with Tab in reading order; focus is always visible (`FocusVisual.Fluent`, 2 px + 1 px); Space and Esc stop from every screen; nothing needs a pointer | `UxTests`, `SafetyWiringTests` |
| Narrator | every button has text or a name; a drawing is an image with a name and, as help text, its content in words (`RobotScene`, `WheelSchematic`); page and card titles are headings (level 1, 2) | `UxTests.Every_button_has_text_or_a_name`, `RobotSceneTests` |
| Live regions | a state change is announced once (`LiveSetting`); numbers that move all the time are **not** announced: a change of band is, and the picture's words are read on request | `WheelMonitor`, `RobotScene` |
| Text size | follows Windows and the app's own setting up to 200 %; a screen scrolls before it clips; the status bar never wraps STOP away | screenshot run at 100, 150, 200 % |
| Motion | reduced motion honoured everywhere | `UxTests.Motion_honours_the_reduce_motion_setting` |
| Sound | every spoken or sounded cue is also on the screen; the screen never depends on sound | conductor and countdown specs |
| Audit | `--screenshots` runs the app's accessibility audit over every state | `AccessibilityAudit.cs` |

For a new screen: Tab through it once with the screen off (Narrator on), once at 200 % in the minimum window (960 × 640), once in a contrast theme. Each takes two minutes and finds what tests cannot.

## Writing in the interface

The [voice](BRAND.md#voice) applies. In addition:

- Sentence case. No full stop after a label or a button; a full stop after a sentence.
- A title names the thing ("Drive belt"), a button the action ("Set"), a pill the state ("On trial").
- An empty screen says what it is for and what to do: "This robot has no picture here. Connect one, or choose it on the Simulator page."
- An error says what happened and what to do, never "something went wrong", never an apology.
- No device is named in a view (`UxTests.No_view_or_view_model_names_a_device_profile`): words come from the profile.

## Adding to the system

1. Is there a token or component already? Use it.
2. If not: name it for its purpose, add it to `Resources/`, to this page, and to all three colour files if it is a colour.
3. A component that draws (`FrameworkElement`): brushes as properties bound with `DynamicResource`, an automation peer with a name, the clock rule above, and a test that it stands still with reduced motion.
4. Run `.\scripts\build.ps1 -Test`, then `BalanceControl.exe --screenshots <folder>` and look at light, dark and contrast.
