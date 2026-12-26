# Ledge

A light, single-bar replacement for the Windows 11 taskbar. The middle of the bar shows what is happening now, such as a song, a timer or a render, and opens up when you click it.

![Calendar and timers growing out of the bar](docs/b-month.png)

> **Early version.** It has been tested on one PC with one monitor. "Ledge" is a working name.

## What it does

- **One bar, top or bottom**, in three shapes: Swell, Islands and Flat.
- **Search** with the Windows key: apps, files, settings pages, sums (`1200 + 18%`) and timers (`timer 10 min`).
- **Alt+Tab** with live previews. Type to filter, in any alphabet.
- **Now playing**, with cover art and controls.
- **Tray icons** from your other apps, in their own panel.
- **Quick controls** for Wi-Fi, Bluetooth, volume and monitor brightness.
- **Memory and graphics readings** on NVIDIA, AMD and Intel, read from Windows itself.
- **Colours from your wallpaper**, or one of three palettes, and four lettering styles.
- **Twelve 4K wallpapers**: six scenes, each by day and by night. They can swap by the clock.
- **Folder looks**: twenty folder icons you can put on any folder in File Explorer, and take off again.
- **Gets out of the way** in full-screen games and videos, and removes its keyboard shortcuts while hidden.

![A song in the Islands shape](docs/f-song.png)

## Wallpapers

![Six wallpapers, each half day and half night](docs/wallpapers.jpg)

Ridge walk, Sea cliff, Red lacquer, Felt edge, Clay dune and Torn paper. Each scene is built in code and rendered in Blender, once in daylight and once at night. There are no photos in them and no image generator was used. The code is in `wallpapers/scenes`, and `wallpapers/draw.py` renders a picture again at any size.

## Folder icons

![Twenty folder icons](docs/icons.png)

Twelve with a symbol and eight plain colours. They are rendered in Blender too, and the sizes from 16 to 48 pixels are drawn for that size instead of shrunk. `icons/draw.py` makes them again.

Ledge sets these through the folder setting Windows already has for custom icons. It remembers what was there before, and leaves Windows and program folders alone.

## How light is it?

Sitting idle, next to [YASB](https://github.com/amnweb/yasb) 2.1.0, a well-known bar for Windows:

| | Ledge | YASB |
|---|---|---|
| Memory in Task Manager | 32 MB | 86 MB |
| Private memory in total | 61 MB | 94 MB |
| Memory with shared Windows files | 167 MB | 148 MB |
| Processor | 0.2% of one core | 0.7% of one core |

YASB is lower in the third row. Ledge runs as two programs, the bar and its safety helper, and files they share are counted twice there.

**How it was measured.** Three rounds on 26 December 2026 on one Windows 11 desktop at 2560x1440, in a different order each time, 90 seconds after starting, with 54 samples for each app. Memory is the middle value and processor use is the average. Ledge had its factory settings. YASB showed the same things: open apps, song, clock, memory, graphics and volume. Neither used graphics memory, and Windows' own drawing was about as busy as with no bar at all. The samples are in `docs/idle.csv`, and `ledge-tests/measure.ps1` takes the same measurements on your PC.

**What it doesn't say.** This is idle use on one PC. Opening settings and trying wallpapers takes Ledge's main program to about 72 MB of private memory. YASB has many more widgets and can be restyled completely, and other bars have not been measured.

What made the difference: drawing without the graphics driver, keeping the file list as one compact block, reading graphics figures from Windows instead of a driver library, and rebuilding the app list when Windows reports a change instead of every second. The first version of Ledge used 163 MB of private memory and 3.9% of one core, in a single short sample.

## Safety

- Nothing is injected into Explorer or any other program, and no system file is changed.
- A small helper, `LedgeGuard.exe`, brings the Windows taskbar back if Ledge crashes or is ended in Task Manager, and Ledge replaces the helper if it goes missing.
- Your own taskbar setting is written down before Ledge hides anything, so a crash doesn't lose it. That note is in `.ledge` in your user folder and is removed when Ledge closes.
- If the taskbar ever stays hidden, run `Ledge.exe restore`. It also ends a copy of Ledge that is stuck.
- Ledge expects its edge of the screen to itself. Another dock on the same edge will clash with it.
- Ledge uses a keyboard hook for the Windows key and Alt+Tab. It is removed while a full-screen app is in front, but no promise can be made about any game's anti-cheat.
- Settings and the log stay beside the app, or in `%LOCALAPPDATA%\Ledge` when that folder can't be written to. Reading sign-in codes from notifications is off until you turn it on.

## Build and run

Needs Windows 11 and the [.NET 10 SDK](https://dotnet.microsoft.com/download).

```powershell
cd ledge
dotnet build -c Release -o bin/app
.\bin\app\Ledge.exe
```

Right-click the bar for settings, or to quit. These commands reach the running copy:

```
Ledge.exe search | settings | controls | tray | close | quit
Ledge.exe restore          # brings the Windows taskbar back, whatever state Ledge is in
Ledge.exe edge top|bottom
Ledge.exe shape swell|islands|flat
```

## Tests

```powershell
cd ledge-tests
dotnet build -c Release -o out
.\out\t.exe          # sums, keys, sign-in codes, file list, readings, a pretend render server
.\out\t.exe shots    # draws each state to a picture, into .\shots
.\out\t.exe wall     # sets and puts back the real wallpaper, for a few seconds
.\out\t.exe over out picture.jpg    # draws the bar over a picture, in the colours it takes from it
```

## Not tested yet

More than one monitor, display scaling other than 100%, sleep and resume, running as administrator, and games with anti-cheat.

## Layout

| Path | What it is |
|---|---|
| `ledge/` | The app: C# and WPF |
| `ledge-tests/` | Automatic checks and state pictures |
| `wallpapers/`, `icons/` | The pictures and the programs that draw them |
| `docs/design.html` | The original clickable design |
