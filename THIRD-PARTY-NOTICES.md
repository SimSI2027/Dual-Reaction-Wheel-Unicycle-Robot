# Third-party notices

Balance Control (`app/`) is MIT-licensed. The published app bundles the components below.
Each keeps its own licence. The Python toolkit (`toolkit/src/stm32bc`) bundles nothing; what `pip` installs for it is
listed [below](#python-toolkit).

| Component | Version | Licence | Copyright | Project |
|---|---|---|---|---|
| .NET runtime and WPF | 10.0 | MIT; parts by others, see `THIRD-PARTY-NOTICES-dotnet.txt` | .NET Foundation and Contributors | https://github.com/dotnet |
| Microsoft.Extensions.* (Hosting, DI, Logging, Options, Configuration) | 10.0.16 | MIT | .NET Foundation and Contributors | https://github.com/dotnet/runtime |
| CommunityToolkit.Mvvm | 8.4.2 | MIT | .NET Foundation and Contributors | https://github.com/CommunityToolkit/dotnet |
| System.Speech (speech in and out, with the engine that is part of Windows) | 10.0.16 | MIT | .NET Foundation and Contributors | https://github.com/dotnet/runtime |
| WPF UI (Wpf.Ui, Wpf.Ui.Abstractions) | 4.3.0 | MIT | Leszek Pomianowski and WPF UI Contributors | https://github.com/lepoco/wpfui |
| ScottPlot, ScottPlot.WPF | 5.1.59 | MIT | Scott Harden / Harden Technologies, LLC | https://scottplot.net |
| SkiaSharp, SkiaSharp.Views, SkiaSharp.HarfBuzz | 3.119.0 | MIT | Microsoft Corporation | https://github.com/mono/SkiaSharp |
| HarfBuzzSharp | 8.3.1.1 | MIT | Microsoft Corporation | https://github.com/mono/SkiaSharp |
| Skia, HarfBuzz and their dependencies (native, inside SkiaSharp) | | BSD-3-Clause, Old MIT and others | Google LLC and others | see `THIRD-PARTY-NOTICES-SkiaSharp.txt` |
| OpenTK (pulled in by ScottPlot.WPF; not used by the app) | 4.9.4 | MIT | Team OpenTK | https://github.com/opentk/opentk |
| GLWpfControl (pulled in by ScottPlot.WPF; not used by the app) | 4.3.3 | MIT | Team OpenTK | https://github.com/opentk/GLWpfControl |
| GLFW (native, pulled in by OpenTK; not used by the app) | 3.4 | zlib | Marcus Geelnard, Camilla Löwy | https://www.glfw.org |
| C#/WinRT runtime (WinRT.Runtime) | | MIT | Microsoft Corporation | https://github.com/microsoft/CsWinRT |
| Windows SDK .NET projection (Microsoft.Windows.SDK.NET) | 10.0.19041.57 | Microsoft Windows SDK licence terms | Microsoft Corporation | https://aka.ms/WinSDKLicenseURL |

Icons are drawn with the Segoe Fluent Icons font that ships with Windows; the font is not
bundled. The app icon is original to this project (`app/src/BalanceControl.App/Assets/make-icon.ps1`).

`THIRD-PARTY-NOTICES-SkiaSharp.txt` and `THIRD-PARTY-NOTICES-dotnet.txt` (copied next to the exe on
publish) are the notice files that SkiaSharp and the .NET runtime ship for the parts they include.

## Python toolkit

Installed by `pip` from PyPI, not part of this repository or its releases.

| Package | Version | Licence | For |
|---|---|---|---|
| bleak | 3.1.0 | MIT | Bluetooth LE |
| winrt-* (PyWinRT, through bleak) | 4.2 | MIT | Windows Bluetooth API |
| typing_extensions (through PyWinRT) | 4.16 | PSF-2.0 | |
| pyserial | 3.5 | BSD-3-Clause | serial ports |
| rich | 15.0.0 | MIT | terminal output |
| markdown-it-py, mdurl (through rich) | 4.3, 0.1 | MIT | |
| Pygments (through rich) | 2.21 | BSD-2-Clause | |
| PyYAML | 6.0.5 | MIT | whitelist files |

For development only: pytest (MIT), ruff (MIT) and, for the app's tests, xunit.v3 (Apache-2.0) and
Microsoft.Extensions.TimeProvider.Testing (MIT).

## Demo page

The page made from `web/` carries three.js and serves its licence beside it (`three/LICENSE`). It is fetched by `npm` when the page is built and is not in this repository.

| Package | Version | Licence | Copyright | Project |
|---|---|---|---|---|
| three.js | 0.188.0 | MIT | three.js authors | https://github.com/mrdoob/three.js |

Its WebAssembly is made with zig (ziglang 0.17.1, MIT) from this repository's own C files.

## Referred to, not included

The documents describe the behaviour of vendor firmware and apps in our own words and compare it with two open
projects, pxmkv/Balance-Tech (BSD-2-Clause) and remrc/Self-Balancing-Bike (no licence). None of their code, and no
vendor code, app, firmware or document, is in this repository. Tools used, not included: Ghidra and jadx (both
Apache-2.0).

## MIT License

Applies to every component marked MIT above, with that component's copyright line.

```text
Permission is hereby granted, free of charge, to any person obtaining a copy of this software
and associated documentation files (the "Software"), to deal in the Software without
restriction, including without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## GLFW (zlib License)

```text
Copyright (c) 2002-2006 Marcus Geelnard

Copyright (c) 2006-2019 Camilla Löwy

This software is provided 'as-is', without any express or implied
warranty. In no event will the authors be held liable for any damages
arising from the use of this software.

Permission is granted to anyone to use this software for any purpose,
including commercial applications, and to alter it and redistribute it
freely, subject to the following restrictions:

1. The origin of this software must not be misrepresented; you must not
   claim that you wrote the original software. If you use this software
   in a product, an acknowledgment in the product documentation would
   be appreciated but is not required.

2. Altered source versions must be plainly marked as such, and must not
   be misrepresented as being the original software.

3. This notice may not be removed or altered from any source
   distribution.
```

## Camera tool

`camera/` bundles nothing either; `pip` installs for it (`camera/requirements.txt`):

| Package | Version | Licence | For |
|---|---|---|---|
| opencv-python-headless (OpenCV) | 5.1.0.95 | Apache-2.0 | the webcam, finding the tag, its place from four corners |
| numpy | 2.5.5 | BSD-3-Clause | |

The printed tag is number 0 of the family 25h9 of the AprilTag project (University of Michigan, BSD-2-Clause), drawn from OpenCV's table of that family.
