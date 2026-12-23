# Brand

2026-12-19, review F1. What the project and its app are called, how they speak and how they look. The [design system](DESIGN-SYSTEM.md) turns this into tokens and components; the
[screens](SCREENS.md) use them. Decisions marked **owner** are proposals until the owner agrees.

## The idea

**One wheel on the floor, upright in two directions at once.** Front to back the drive wheel rolls under the body. Sideways nothing can roll, so two reaction wheels push against their own spin. Turning is
the same two wheels, together. Three things to control, three motors, one point of contact.

Everything the brand does serves that picture: the robot is the only loud thing on the screen, each of its three axes has one colour everywhere, and every word says what is true.

## Names

| | Decision | Why |
|---|---|---|
| Project | **Dual-Reaction-Wheel Unicycle Robot** (confirmed). Short: *the unicycle*. In file names: `drw-unicycle` | It is the plain description, it is what people search for, and the repository, the releases and every link already carry it since 2026-12-16. A second rename would break them for no gain |
| App | **Balance Control** (kept) | Below |
| Toolkit | `stm32bc` (kept) | A command, not a brand |
| Firmware | *the open firmware*, with its version: "open firmware 2.0.0" | It has no name of its own, and should not get one before it has stood on the robot |

**Why "Balance Control" stays.** It says what the app does, for both robots it serves (the bicycle balances too). The project's voice is plain, and a clever name would be the one thing in it that is not. The robot is the
hero; the app is its instrument, and instruments are named for what they do. A new name would also cost: the download link, the exe, the settings and recordings folder on every user's PC, thirty documents, and the safety
rules, which name the app.

What the name lacked was not a better word but a face: a mark of its own, one tagline, and a screen that shows the robot. Those are below and in the next two documents.

*If the owner wants a name that can be found by itself* (for a web page or a video series), the best candidate is **Plumb**: the line that shows true vertical, which is what the robot looks for, and a verb for
getting to the bottom of something. It would be the name of the showcase, with "Balance Control" staying the app's. Not proposed now; a name check is owed before any such use.

## Tagline

> **See what it takes to stand on one wheel.**

For the app's first screen, the README's first line under the title and the release notes. It promises the three things the app gives: watching, driving, understanding.

Short form, where there is no room: **Stand on one wheel.** Never as an order to the reader: only beside the robot's picture.

The sentence that describes the project stays as it is in the README: *A robot that stands on one wheel and keeps itself upright with two reaction wheels, and everything needed to watch, drive and understand it.*

## Voice

The documentation already has it. Written down so that the app and every new page keep it:

1. **Say what is true, and what is not known.** "Tried in the simulator only, not on a robot yet." "The power switch is the only sure stop."
2. **Plain words, short sentences.** Wheel, not actuator. Lean, not attitude error. Front to back, sideways, turning; the axis names (pitch, roll, yaw) once beside them, for those who look for them.
3. **Numbers with their unit and their source.** "49 in 19 of 20 starts (simulation)." Never "about fine".
4. **The robot first, then the screen.** Instructions name what the hands do: "Open both hands and step back."
5. **Safety without drama.** State the danger once, in the place where it applies, with what to do. No exclamation marks except on a stop.
6. **No praise for itself.** Not "powerful", "smart", "seamless". If it is good, the number says so.
7. **One name for one thing.** Reaction wheel A and B, drive wheel, balance point, run, start, stop. A button is called what it does, and the message after it uses the same word.

| Instead of | Write |
|---|---|
| Initializing attitude estimator… | Finding upright. Hold it still |
| Error: threshold exceeded (SF-3) | Stopped: a reaction wheel ran too fast (60 for 1 s) |
| Awesome! Your robot is balancing! | Balancing. It stops by itself in 26 s |
| Firmware update pending verification | New firmware on trial. Leave it lying for one minute |

## Colour

**Colour always means something.** There are three families, and nothing else on the screen is coloured.

| Family | Colours | Rule |
|---|---|---|
| **The three axes** | sideways (roll) **blue**, front to back (pitch) **violet**, turning (yaw) **teal** | one colour for one axis in every picture, chart, gauge and arrow, in the app, the documentation's figures and the renders |
| **State** | safe green, caution yellow, critical red, demo purple | only in the status bar, pills, banners and the health line, always with an icon and words |
| **Stop** | red, filled | the STOP button and nothing else |

Everything else is ink on paper: text, buttons, toggles, the selected page. **The app does not borrow the Windows accent colour.** A red or green accent would look like a state, and a blue one like an axis.

| | Dark | Light | Use |
|---|---|---|---|
| Sideways (roll) | `#7CCBFF` | `#0B6BD3` | reaction wheels A − B, roll angle and rate |
| Front to back (pitch) | `#9B7CFF` | `#4A1FA8` | drive wheel, pitch angle and rate |
| Turning (yaw) | `#2FD5C0` | `#00766C` | reaction wheels A + B, heading |
| Ink (accent) | `#F2F2F2` | `#1B1B1B` | primary buttons, toggles, the selected page, focus |
| Graphite (brand ground) | `#1D2026` | `#1D2026` | the icon's tile, the render's backdrop, the first screen |
| Safe, caution, critical, demo, stop | as in `Colors.*.xaml` | | unchanged |

- Each axis colour has at least 4.5 : 1 against its card and page in both themes (measured: 4.5 to 9.2), so it may carry text.
- **No warm colour is ever data.** Orange and yellow are near "caution"; a wheel drawn in them would read as a warning.
- Blue and violet are close for people who do not see red and green apart; they are kept apart by lightness (violet is the darker one on dark, the darker one on light), and **an axis is never told by colour alone**: its place
  in the picture, its label and its shape say it too.
- High contrast: the system's own colours, as today. The three axes are then told by label and shape only.

## Type

| Role | Face | Where |
|---|---|---|
| **Readouts and the wordmark** | **Bahnschrift** (SemiBold; SemiCondensed for long numbers) | live numbers, the countdown, gauge figures, page titles on the first screen, the wordmark |
| **Text** | **Segoe UI Variable** (Text, Small, Display by size) | everything that is read: labels, sentences, buttons |
| **Bytes** | Cascadia Mono, else Consolas | frames, checksums, file names. Nothing else |

Bahnschrift is the DIN lettering of dials, type plates and road signs: figures built to be read at a glance, from an angle, by someone whose hands are busy. It ships with Windows 10 and 11, so the single exe needs no
font file. With tabular figures switched on, as every read-out style does, its figures all have the same width, so a changing number does not shake. Where it is missing (another system rendering a figure), DIN Alternate or Segoe UI stands in.

Sentence case everywhere. No capitals for labels, no letter-spacing tricks, no italics for emphasis; bold only for the one thing that must be seen.

## The mark

The robot's own outline, which no other machine has: **one ring standing on a point, two smaller rings above it, leaning together like a roof, and the plumb line through the point.**

So stands the robot itself: the tops of its reaction wheels are closer together than the bottoms (the owner's look at it, bench day 6, 2026-12-21). For one day the renders and the app's pictures had a V; they are right again, and the mark never changed.

- Ground: graphite tile with a hairline edge (it must not vanish on a dark taskbar), corners as Windows 11 rounds them. Rings: white. Plumb line and contact point: the sideways blue.
- At 16 and 24 px: the large ring, the point under it, two dots above. No line.
- Clear space: half the large ring's radius on all sides. Never on a photograph without its tile, never tilted, never in a state colour.
- Drawn from numbers; no bitmap is edited by hand. [`mark/make-mark.ps1`](mark/make-mark.ps1) draws [every size on one sheet](mark/mark-sheet.png), and the app's icon
  (`Assets/make-icon.ps1`) draws with the same functions (D3, done 2026-12-19).

![The mark at 256, 64, 32, 24 and 16 pixels, on a light and on a dark page](mark/mark-sheet.png)

The wordmark is "Balance Control" in Bahnschrift SemiBold, sentence case, ink, to the right of the mark, its x-height the large ring's radius.

## Pictures

- **Our own artwork only.** The robot is drawn and rendered from our own numbers ([`model/`](../../model/README.md)). The vendor's manual and photographs are never copied or traced.
- The render's look: the robot on a graphite ground, lit from the upper left, the three axes drawn as thin arcs in their colours where a picture explains. No lens flares, no glow for its own sake.
- Screenshots are made by the app itself (`--screenshots`), in demo mode, at 100 %.
- What is assumed in a picture is said under it: only the drive wheel's size and the sensor's height are measured; the two side plates, the clear reaction wheels and their roof are by the pictures: photographs of the robot were looked at for shape and proportion, nothing was traced or copied (S27).

![The robot on its one wheel: two upright plates with the drive wheel between them at the bottom, two clear reaction wheels through the plates, leaning together like a roof, the control board on top at the back](../../model/renders/robot-hero-dark.png)

*Rendered from [`model/dimensions.json`](../../model/dimensions.json), without the shrouds of the reaction wheels. The drive wheel (66 mm across) and the sensor's height are measured; the rest is estimated from photographs of the robot, looked at for shape and proportion (nothing traced or copied), or assumed. Also: [with the three axes](../../model/renders/robot-axes-dark.png),
[on a light ground](../../model/renders/robot-hero-light.png), [once round](../../model/renders/robot-turntable.webp).*

## Answered (CoS decision, 2026-12-19)

| # | Question | Answer |
|---|---|---|
| D1 | The app keeps its name | yes |
| D2 | The app stops using the Windows accent colour and uses ink for controls | yes: colour then always means an axis or a state |
| D3 | The new mark replaces the wheel on its mast | yes, with 0.7.0 |
