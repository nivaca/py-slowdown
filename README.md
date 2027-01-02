py-slowdown
===========

py-slowdown plays audio slower or faster without changing its pitch. It is
made for music: for practising a piece and learning it by ear, hearing a
passage again and again at a speed one can follow. The file is shown as a
waveform, the usual player controls move through it, and bookmarks keep the
places one wants to come back to.

It is an app for music, not for transcribing speech (lectures, interviews,
dictations): what it does besides playing, such as the count-in, the tempo
or the pitch in semitones, is meant for musicians.

*Leer en español: [README_es.md](README_es.md).*

![py-slowdown, a recording at 0.75× with two bookmarks](docs/img/main_en.png)

What it does
------------

- Opens audio files and the sound of video files: MP3, M4A/AAC, MP4,
  FLAC, WAV, AIFF, Ogg, Opus, WMA and whatever else FFmpeg reads. Files
  with more than two channels are mixed down to stereo.
- Opens the audio of a video on YouTube or YouTube Music from its link
  (File > Open from YouTube, Ctrl+Shift+O; or Ctrl+V with the link copied,
  or the link dropped from the browser on the window). The audio is
  downloaded with [yt-dlp](https://github.com/yt-dlp/yt-dlp), which has
  to be installed apart, into `~/Music/py-slowdown` (or another folder),
  as YouTube sends it (Opus or AAC), and named after the video's title; a
  link that was already downloaded opens at once. A link of a list opens
  only its video. Download only what you may.
- Settings > YouTube… holds where the downloads go and the account: a
  browser where you are signed in to YouTube, Firefox or Google Chrome,
  whose cookies yt-dlp reads (where the browser keeps them, or a folder
  chosen: a profile, or the folder of the profiles). With YouTube Premium
  the audio is better, up to Opus at about 300 kbps against about 160
  without it, and videos that ask for an account open too. The program
  never asks for a password. Downloading a great deal with an account may
  get it limited. The Open from YouTube dialog says in one line where and
  how it downloads, with a button to these settings.
- From Firefox, with the extension "Open in py-slowdown": a right click on a
  link to a YouTube video (also youtu.be and YouTube Music), or on the page
  of a video, gives *Open in py-slowdown*, and its button opens the video
  shown in the tab. The window already open downloads it and opens it, or a
  new one does (see [Opening from Firefox](#opening-from-firefox)).
- Shows the audio as a waveform, with a time ruler. A click moves the
  position there; Ctrl+wheel zooms around the pointer, the wheel scrolls.
  A long file can be played while it is still being read.
- Play, pause, stop, go to the start or to the end, back and forward (by a
  skip length chosen in Settings, 1 to 60 seconds; hold the button to keep
  going), and one second back or forward. A pause takes the position back
  to where playing started, so that Space plays the same passage again;
  Shift+Space continues from the pause instead (or Space itself, with
  Playback > Play from the last pause).
- Speed from 0.25× to 3× (25% to 300%, on a knob), changed while it plays,
  with the pitch kept. The stretching is done by the [Rubber Band
  Library](https://breakfastquay.com/rubberband/), with its R3 ("finer")
  engine, its highest quality, called through a small binding of
  py-slowdown's own. At 1× the file is played as it is, sample for sample,
  without going through Rubber Band. The button with a speedometer has a
  list of speeds of one's own (50%, 75%, 100%, 125%…). A lighter quality
  (half the processor) or the older R2 engine (crisp attacks) can be chosen
  (Settings > Playback quality).
- Bookmarks at the playing position (B), or anywhere with a right click on
  the waveform; each can have a label. They are listed in a side panel,
  drawn on the waveform, and can be exported as a text file. Ctrl+← and
  Ctrl+→ go to the previous and next bookmark.
- Moves the pitch up or down, in semitones (from −12 to +12) and cents
  (hundredths of a semitone, from −50 to +50, to tune a recording to an
  instrument), each with a knob, without changing the speed, also while it
  plays; with Playback > Keep the formants, a voice or an instrument keeps
  its timbre.
- A five-band equalizer, with knobs (the button with three faders, or Hear >
  Equalizer), presets for music, and presets of your own, saved, renamed
  and removed under Presets.
- Hears one part of the mix (Hear): one channel, the two in one, the mix
  without its centre (where the voice and the solo usually are), only the
  bass, or everything but the bass.
- Repeats a selection without end and without a gap (drag on the waveform,
  or I and O, then L): the end of the passage runs into its start through a
  short fade, at any speed; with nothing selected, the whole file is
  repeated. Selections can be kept as loops with a name (Shift+L), to repeat
  them again with a double click.
- Finds the note of a passage (Notes > Find the note, K): the main note of
  the selection, as C4 with the cents it is off (−12 ¢) and its frequency,
  written on the selection, with the other notes that stand out (those of
  a chord). If the pitch of playback is moved, it says how it is heard.
  The note is measured on its harmonics, to hundredths of a cent, and the
  panel Notes shows the spectrum of the selection with its clearest peaks
  named.
- Follows the pitch of a passage (Notes > Track the pitch, P): the pitch of
  the selection, moment by moment, drawn as a curve over the waveform on a
  scale of notes, with each note it finds named and the cents it is off
  (G3 +8 ¢). Slides, bends and vibrato show in the curve. It follows one
  line, the strongest: in a mix, where nothing is clearly periodic, the
  curve leaves a gap. The curve is kept in the file's .slx.
- The pitch analysis comes from
  [py-tuner](https://github.com/nivaca/py-tuner), a tuner by the same
  author, whose detector py-slowdown copies: the period by McLeod's method,
  the octave chosen from the harmonics, and each harmonic measured exactly
  to fit the fundamental.
- A reference tone (Notes > Reference tone, R), which sounds with the
  recording or alone, to find a note on the instrument, tune it to the
  recording, or hold a drone under a passage. In the panel Notes: a knob
  for its note (C1 to C7; [ and ] move it a semitone), one for its cents and
  one for its volume; the note alone or with its fifth, its octave, a major
  or a minor chord; a pure, soft or bright sound. Tone on the note found
  puts it on the note just found, as it is heard. The tuning (A4 = 440 Hz,
  or 415 to 446) serves both.
- Counts in before playing, as a metronome (C): the number of clicks and
  the tempo are chosen, and the tempo can follow the speed; the tempo can
  be measured by tapping with the beat (T). With the recording's first
  beat marked (Count-in > The first beat is here, Shift+C), a bookmark of
  its own that is kept with the others, the recording comes in on the
  nearest beat wherever playing starts.
- Exports the recording, or the selection, as it sounds (at the speed and
  pitch chosen, and as it is heard, if asked): WAV, FLAC, MP3 or Opus
  (File > Export the audio, Ctrl+E).
- Remembers, for each file, its bookmarks, its loops, the point where it was
  left and how it was played (speed, pitch, way of hearing, selection,
  count-in), and goes on from there the next time, with its whole waveform
  at once. All that is also written in a file with the recording's name and
  the extension `.slx` (`song.slx` for `song.mp3`), beside it or in a folder
  chosen, so that it travels with the recording; opening the `.slx` opens
  the recording (if it is not where the `.slx` says, the program says so and
  lets you find it), and a `.slx` of another name, once opened, is the one
  written, with no copy made. File > Save the .slx (Ctrl+S) writes it at
  once. File > Open also opens a file of Transcribe! (`.xsc`): its recording
  comes with its markers (the sections, the measures with a name, the first
  beat and the tempo), its loops, its selection, its speed and its tuning,
  kept from then on in its `.slx`. To convert many at once,
  `tools/xsc2slx.py` (in the source, not installed with the program)
  converts every `.xsc` of a folder and its subfolders to `.slx`. It can
  also reopen the last file when it starts (Settings > Reopen the last file
  when starting).
- The keyboard shortcuts can be changed (Settings > Keyboard shortcuts),
  also for a foot pedal that sends keys.
- Interface in English and in Spanish (Settings > Language).
- The knobs and the buttons under the waveform in three sizes (Settings >
  Size of the controls): Normal, Large and Larger.

Keyboard
--------

| Action                         | Keys                             |
|--------------------------------|----------------------------------|
| Play / pause (and go back)     | Space                            |
| Continue from the pause        | Shift+Space                      |
| Stop and go back to the start  | S                                |
| Go to the start / end          | Home / End                       |
| Back / forward (skip length)   | ← / →                            |
| One second back / forward      | Shift+← / Shift+→                |
| Slower / faster (0.05×)        | ↓ / ↑, or − / +                  |
| Normal speed                   | N                                |
| Add a bookmark                 | B                                |
| Previous / next bookmark       | Ctrl+← / Ctrl+→, PgUp / PgDn     |
| Zoom in / out / whole file     | Ctrl++ / Ctrl+− / Ctrl+0         |
| Zoom to the selection          | Z                                |
| A semitone higher / lower      | Ctrl+↑ / Ctrl+↓                  |
| Original pitch                 | Shift+N                          |
| Reset the sound                | Ctrl+Shift+N                     |
| Repeat the selection           | L                                |
| Select                         | Drag, or I and O                 |
| Clear the selection            | Esc                              |
| Select the whole file          | Ctrl+A                           |
| Save the selection as a loop   | Shift+L                          |
| Count in before playing        | C                                |
| Tap the tempo (with the beat)  | T                                |
| The first beat is here         | Shift+C                          |
| Find the note of the selection | K                                |
| Track the pitch                | P                                |
| Reference tone on / off        | R                                |
| Tone a semitone lower / higher | [ / ]                            |
| Open a file                    | Ctrl+O                           |
| Open from YouTube              | Ctrl+Shift+O                     |
| Open the YouTube link copied   | Ctrl+V                           |
| Close the file (stay open)     | Ctrl+W                           |
| Quit                           | Alt+F4, Ctrl+Q                   |
| Save the .slx                  | Ctrl+S                           |
| Export the audio               | Ctrl+E                           |

These are the keys of always; Settings > Keyboard shortcuts changes them.

Installing
----------

The releases are on [GitHub](https://github.com/nivaca/py-slowdown/releases).
They carry the packages for Linux, the wheel and the source. The installers for
Windows and macOS are not published there: whoever needs one makes it from
the source, on that system (see [Windows and macOS](#windows-and-macos)
below). Each installer carries all the program needs (its own Python, Qt,
FFmpeg and Rubber Band), so nothing else has to be installed.

- **Linux**: an RPM for Fedora (also in Copr:
  `sudo dnf copr enable nivaca/py-slowdown` and
  `sudo dnf install py-slowdown`), which uses Fedora's Rubber Band,
  PortAudio and ffmpeg; a Debian package for Debian 12, Ubuntu 22.04 and
  later (also in the APT repository of my programs,
  [github.com/nivaca/apt](https://github.com/nivaca/apt), so that
  `apt upgrade` brings each new version); and, for any Linux with glibc 2.34
  or later, an installer (`sh py-slowdown-VERSION-linux-x86_64.run`, for you
  alone, or with sudo for everyone, with a menu entry and an uninstaller)
  and an AppImage, which needs no installing.
- The wheel and the source, for installing with pip.

Every file is signed with the key in `packaging/RPM-GPG-KEY-py-slowdown`
(`FILE.asc`, and `SHA256SUMS` with its signature):
`gpg --import RPM-GPG-KEY-py-slowdown`, then `gpg --verify FILE.asc FILE`.

### Windows and macOS

The installer is made with `tools/bundle-installer.py`, from the source (a
clone, or the ZIP of a release unpacked), on the system it is for, with
[uv](https://docs.astral.sh/uv/) and an internet connection (it downloads
its Python, the packages and the source of Rubber Band):

    uv run python tools/bundle-installer.py --system windows
    uv run python tools/bundle-installer.py --system macos [--arch arm64|x86_64]

On Windows it needs [Inno Setup](https://jrsoftware.org/isinfo.php) 6
(`--iscc` gives its `ISCC.exe` if it is not found); on macOS, the command
line tools of Xcode (`xcode-select --install`), for clang, `hdiutil` and
`codesign`. The installer is written in `build/installers/`:

- **Windows** 10 or later: `py-slowdown-VERSION-windows-x64-setup.exe`. It
  installs for you alone, without administrator's rights (or for everyone,
  if you choose so), with a Start-menu entry and "Open with" for audio
  files; it opens the `.slx` files too. It is not signed by Microsoft: if
  SmartScreen stops it, choose *More info > Run anyway*.
- **macOS** 13 or later: `py-slowdown-VERSION-macos-arm64.dmg` (Apple
  Silicon) or `-macos-x86_64.dmg` (Intel; by default, the kind of the Mac
  that makes it). Drag py-slowdown to Applications. It is not notarized by
  Apple: the first time, choose *Open Anyway* in System Settings > Privacy
  & Security.

An installer made this way carries no signature of mine; it is what the
source gives.

From the source, with Python 3.14 or later, `install/install.sh` installs it
for one user on Linux or macOS, in an environment of its own, with a menu
entry (`--uninstall` removes it). The script only looks for that Python (or
takes the one given with `--python`) and runs `install/install.py` with it,
which does the rest. It needs the Rubber Band Library (version 3 or later)
and, on Linux, PortAudio from the system:
`sudo dnf install rubberband-libs portaudio` on Fedora,
`sudo apt install librubberband3 libportaudio2` on Debian and Ubuntu
(`librubberband2` on older releases), `brew install rubberband` on macOS.

To open from YouTube, py-slowdown needs the program
[yt-dlp](https://github.com/yt-dlp/yt-dlp), on any system:
`sudo dnf install yt-dlp`, `sudo apt install yt-dlp`, or
`pip install --user yt-dlp`. YouTube changes often and an old yt-dlp stops
working, so it is better kept up to date (`pip install --user -U yt-dlp`, or
`yt-dlp -U`). The RPM and the Debian package recommend it. With an account,
YouTube asks yt-dlp to solve a challenge in JavaScript: that needs a
JavaScript runtime (Deno, or Node.js, which py-slowdown passes to yt-dlp
when there is no Deno) and yt-dlp's solver, which comes with
`pip install --user -U "yt-dlp[default]"` (see the [yt-dlp
wiki](https://github.com/yt-dlp/yt-dlp/wiki/EJS)).

### Opening from Firefox

The extension "Open in py-slowdown" adds to Firefox an item for the links to
YouTube videos (youtube.com, youtu.be, music.youtube.com), *Open in
py-slowdown*, also on the page of a video outside its links (the song
playing in YouTube Music), and a button that opens the video shown in the
tab. YouTube Music shows a menu of its own on its songs: Shift+right click
shows Firefox's, with the item. The link goes to the window already open,
which downloads the audio and opens it, as with Ctrl+V; if none is open, a
new one starts. The extension, `py-slowdown-firefox-VERSION.xpi`, comes with
each release from 2.3.0 on: open it in Firefox to install it. It needs the
bridge, the small program Firefox gives the links to: the RPM and the .deb
install it for everyone; with the AppImage, pip or the source, run once

    $ py-slowdown firefox-bridge install

(`py-slowdown.AppImage firefox-bridge install` with the AppImage, and
`firefox-bridge status` to see whether Firefox finds it). The bridge takes
only the link of a YouTube video, from which it keeps only the video.
Firefox installed as a Snap or a Flatpak cannot start programs outside its
box, so the bridge works only with Firefox from the distribution's packages
or from Mozilla. The extension installs on Firefox for Android too, but
there is no py-slowdown there to give the videos to: its button only says
so.

To run it from the source, with [uv](https://docs.astral.sh/uv/):

    uv run py-slowdown [FILE]

The tests: `uv run python tools/test.py` (each file in a process of its
own, at once), or `uv run pytest`. How a release is made is told in
[packaging/RELEASING.md](packaging/RELEASING.md).

Documentation
-------------

- The user manual: [docs/MANUAL_en.pdf](docs/MANUAL_en.pdf) (in Spanish,
  [docs/MANUAL_es.pdf](docs/MANUAL_es.pdf)); `man py-slowdown` once the
  RPM or the Debian package is installed.
- How it was made: [docs/DESCRIPTION.md](docs/DESCRIPTION.md).
- The open-source software it uses, with its licences:
  [docs/THIRD-PARTY.md](docs/THIRD-PARTY.md).
- The changes of each version: [CHANGELOG.md](CHANGELOG.md).

Where things are kept
---------------------

- How each recording was played, with its bookmarks and loops, in a file
  of its name (`song.slx`, in XML), beside it, or in the folder chosen in
  Settings > Settings files of each recording (or not at all). Those of
  version 1.2.0 (`song.xml`) are still read, and replaced.
- The audio opened from YouTube: in `py-slowdown` in the Music folder
  (`~/Music/py-slowdown`; `~/Music` if the system names the home folder as
  the Music folder), or in the folder chosen in Settings > YouTube…, as
  `Title [id].webm` (or `.m4a`).
- Bookmarks, loops, positions and how each file was played:
  `bookmarks.json`, by the full path of each audio
  file, in `~/.local/share/py-slowdown/` on Linux (`$XDG_DATA_HOME`),
  `%APPDATA%\py-slowdown` on Windows and `~/Library/Application
  Support/py-slowdown/` on macOS. A file that is moved or renamed loses
  them.
- Settings (window, volume, skip length, language, recent files, keyboard
  shortcuts, way of hearing, the last export):
  `~/.config/py-slowdown/py-slowdown.conf` on Linux, the registry
  (`HKEY_CURRENT_USER\Software\py-slowdown`) on Windows, and
  `~/Library/Preferences/com.py-slowdown.py-slowdown.plist` on macOS.
- While a file is open, its decoded samples are kept in an unnamed
  temporary file in the cache folder (`~/.cache/py-slowdown/`,
  `%LOCALAPPDATA%\py-slowdown\cache`, `~/Library/Caches/py-slowdown/`),
  which disappears when the file is closed (two hours of stereo take about
  1.3 GB there, but only what is read stays in memory). While a long file
  is read in parts, each part has one more there, until it is added
  (on Windows they are named `part-…`).
- The waveforms of the last 200 files read, in the folder `peaks` of that
  cache folder (about 4 MB for an hour and a half), so that the whole
  waveform is there as soon as a file is opened again. They can be deleted
  at any time.

Uninstalling the program never removes them.

Code signing policy
-------------------

No installer for Windows or macOS is published, so none is signed with
Authenticode or by Apple. The GPG signatures of every release, the team
roles and the privacy policy (the program never connects to the internet)
are in [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

License
-------

py-slowdown is free software, under the GNU General Public License, version
3 or later (see [LICENSE](LICENSE)). It uses the Rubber Band Library (GPL 2
or later), PortAudio (MIT), PyAV (BSD) with FFmpeg (LGPL 2.1 or later),
PySide6 (LGPL 3), sounddevice (MIT) and NumPy (BSD), all of them compatible
with that licence. The AppImage and the Debian package carry a Rubber Band
compiled from its source, which is published with each release. How the
markers are written in the files of Transcribe! was learnt from Rory
O’Kane's
[Transcribe-xsc-file-converter](https://github.com/roryokane/Transcribe-xsc-file-converter)
(BlueOak-1.0.0); none of its code is used.

Nicolas Vaughan &lt;nicolasvaughan@proton.me&gt;
