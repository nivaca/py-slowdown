# py-slowdown, which plays audio slower or faster without changing its pitch.
# Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
#
# This program is free software: you can redistribute it and/or modify it
# under the terms of the GNU General Public License as published by the
# Free Software Foundation, either version 3 of the License, or (at your
# option) any later version. This program is distributed WITHOUT ANY
# WARRANTY; see the LICENSE file, or <https://www.gnu.org/licenses/>.
#
# Build with packaging/build-rpm.sh, which makes the source tarball.

Name:           py-slowdown
Version:        2.4.4
Release:        1%{?dist}
Summary:        Play audio slower or faster without changing its pitch

License:        GPL-3.0-or-later
URL:            https://github.com/nivaca/py-slowdown
Source0:        %{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  desktop-file-utils
BuildRequires:  /usr/bin/appstreamcli
# For %%check: the tests run the window (headless), stretch with Rubber Band,
# and make and read audio files with ffmpeg (Fedora has no PyAV).
BuildRequires:  python3-pytest
BuildRequires:  python3-pyside6
BuildRequires:  rubberband-libs >= 3
BuildRequires:  /usr/bin/ffmpeg
BuildRequires:  /usr/bin/ffprobe

# numpy and sounddevice come from the package's metadata (pyproject.toml).
# The window: Fedora's PySide6 (pyproject.toml names the PyPI wheel, pyside6-essentials).
Requires:       python3-pyside6
# The stretching (loaded with ctypes, so rpm cannot find this dependency itself)
Requires:       rubberband-libs >= 3
# The files are read by the ffmpeg program where PyAV is not installed, as here
# (ffmpeg-free, or the ffmpeg of RPM Fusion).
Requires:       /usr/bin/ffmpeg
Requires:       /usr/bin/ffprobe
Requires:       hicolor-icon-theme
# File > Open from YouTube runs it, if it is there (a program apart, kept up to date by the user)
Recommends:     yt-dlp

%description
py-slowdown plays a recording slower or faster without changing its pitch,
for practising music and learning it by ear; it is made for music, not for
transcribing speech. The speed goes from 0.25x to 3x, changed while it plays, with the R3
engine of the Rubber Band Library; at 1x the file is played as it is. The
file is shown as a waveform, with the usual controls, and bookmarks with
labels keep the places to come back to, for each file, with the point where
it was left.

The window is in English or Spanish.

%prep
%autosetup -n %{name}-%{version}
# (Fedora's PySide6 is python3-pyside6, which doesn't provide pyside6-essentials;
# and Fedora has no PyAV: the ffmpeg program reads the files instead)
sed -i -e '/"pyside6-essentials/d' -e '/"av>=/d' pyproject.toml

%generate_buildrequires
%pyproject_buildrequires

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files -l py_slowdown
desktop-file-install --dir=%{buildroot}%{_datadir}/applications packaging/py-slowdown.desktop
install -d %{buildroot}%{_datadir}/icons
cp -pr src/py_slowdown/icons/linux/hicolor %{buildroot}%{_datadir}/icons/
install -Dpm 0644 packaging/py-slowdown-mime.xml %{buildroot}%{_datadir}/mime/packages/py-slowdown.xml
install -Dpm 0644 packaging/io.github.nivaca.py-slowdown.metainfo.xml \
    %{buildroot}%{_metainfodir}/io.github.nivaca.py-slowdown.metainfo.xml
install -Dpm 0644 packaging/man/py-slowdown.1 %{buildroot}%{_mandir}/man1/py-slowdown.1
install -Dpm 0644 packaging/man/es/py-slowdown.1 %{buildroot}%{_mandir}/es/man1/py-slowdown.1
# The host Firefox runs for the extension 'Open in py-slowdown' (bridge.py), for every user: /usr/lib,
# not lib64, as the package is noarch (Firefox reads both)
install -d %{buildroot}%{_libexecdir}/py-slowdown %{buildroot}%{_prefix}/lib/mozilla/native-messaging-hosts
printf '#!/bin/sh\nexec %{python3} -sP -m py_slowdown.bridge "$@"\n' \
    > %{buildroot}%{_libexecdir}/py-slowdown/firefox-host
chmod 0755 %{buildroot}%{_libexecdir}/py-slowdown/firefox-host
sed 's|@HOST@|%{_libexecdir}/py-slowdown/firefox-host|' packaging/firefox/py_slowdown.json.in \
    > %{buildroot}%{_prefix}/lib/mozilla/native-messaging-hosts/py_slowdown.json

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/py-slowdown.desktop
appstreamcli validate --no-net %{buildroot}%{_metainfodir}/io.github.nivaca.py-slowdown.metainfo.xml
export QT_QPA_PLATFORM=offscreen
%pyproject_check_import
# The whole test suite, on the installed package, with no settings of the
# builder's and the window drawn offscreen: each test file in a pytest of its
# own, as many at once as the build may use (tools/test.py), and not all of
# them one after the other in a single pytest.
export HOME="$PWD/check-home"
%{py3_test_envvars} %{python3} tools/test.py -j %{_smp_build_ncpus}
%{py3_test_envvars} %{buildroot}%{_bindir}/py-slowdown --version | grep -q '%{version}'

%files -f %{pyproject_files}
%doc README.md README_es.md docs/DESCRIPTION.md docs/DESCRIPCIÓN_es.md
%{_bindir}/py-slowdown
%{_datadir}/applications/py-slowdown.desktop
%{_datadir}/icons/hicolor/*/apps/py-slowdown.*
%{_datadir}/mime/packages/py-slowdown.xml
%{_metainfodir}/io.github.nivaca.py-slowdown.metainfo.xml
%{_libexecdir}/py-slowdown/
%{_prefix}/lib/mozilla/native-messaging-hosts/py_slowdown.json
%{_mandir}/man1/py-slowdown.1*
%lang(es) %{_mandir}/es/man1/py-slowdown.1*

%changelog
* Fri Jan 01 2027 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.4.4-1
- Documentation revised in English and Spanish

* Mon Dec 28 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.4.3-1
- A .slx whose recording is lost offers to find it; a .slx of another name is
  written again, not copied

* Thu Dec 17 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.4.2-1
- The AppImage, the .run and the .deb carry the X11 libraries that Qt needs and
  many systems lack

* Tue Dec 15 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.4.1-1
- Downloads go to ~/Music/py-slowdown when the system's Music folder is the home
  folder

* Sun Dec 13 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.4.0-1
- Equalizer: rename a preset of one's own

* Wed Dec 09 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.3.1-1
- Version 2.3.1: the installer for Linux and macOS in Python
  (install/install.py); the tag made with the address of the signing key

* Mon Dec 07 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.3.0-1
- Firefox extension 'Open in py-slowdown' for YouTube links, with its bridge
  (native messaging), installed for every user

* Mon Dec 07 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.2.0-1
- Open from YouTube: the audio of a video from its link, with yt-dlp, also with
  a browser's account (Settings > YouTube)

* Wed Dec 02 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.1.2-1
- Spanish: línea de comandos, not línea de órdenes; Copr first in the release

* Sun Nov 29 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.1.1-1
- The button of the speeds: a new speedometer

* Sun Nov 29 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.1.0-1
- Settings > Size of the controls: the knobs and the buttons under the waveform
  1.15 or 1.3 times as large

* Fri Nov 27 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 2.0.0-1
- Notes > Track the pitch (P), with the pitch detector of py-tuner: its curve
  and its notes over the waveform; Find the note measured on its harmonics; the
  spectrum of the selection in the panel Notes

* Thu Nov 26 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.9.0-1
- Dragging on the waveform selects; Notes > Find the note (K) and a reference
  tone (R), with the tuning of A4

* Thu Nov 26 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.8.0-1
- File > Import .xsc taken out of the menu; a .xsc is still opened with File >
  Open, the command line or a drop

* Thu Nov 26 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.7.0-1
- Playback > Play from the last pause: Play/Pause goes on from the dotted line;
  a .slx whose recording is both beside it and where it says asks which one to
  open

* Thu Nov 26 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.6.1-1
- tools/xsc2slx.py, to convert every .xsc of a folder and its subfolders to .slx

* Wed Nov 25 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.6.0-1
- Files of Transcribe! (.xsc) are opened, also with File > Import .xsc; the Tap
  button shows the tempo tapped

* Wed Nov 25 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.5.0-1
- Select the whole file (Ctrl+A); a Zenodo deposit for each release

* Wed Nov 25 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.4.0-1
- The knobs for speed and volume, with menus, keys and detents; a five-band
  equalizer with its curve and presets, in a panel Sound with Hear; volume
  boost; repeat of the whole file; the arrow of Save; the program's own icons;
  reset the sound; the loops on the waveform; an overview strip; a clock of bars
  and beats; compact mode; a start screen; zoom to the selection and pinch

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.3.1-1
- The ticks of the pitch knobs show on dark themes (drawn in the text colour,
  not the theme's Mid, which in many dark themes is that of the background)

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.3.0-1
- Settings files end in .slx, a type of their own that opens the recording; the
  first beat a bookmark of its own, the count-in coming in on its beats; a pause
  goes back to where playing started (Shift+Space continues); ask to save before
  closing a file; the pitch in semitones and cents with two knobs; the volume up
  to 150%; each file starts from the usual settings; Count-in > Clicks; Go to
  the start goes to the first beat with the count-in on; Ctrl+W closes the file,
  Alt+F4 quits

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.2.0-1
- The settings of each recording in an XML file of its name, beside it or in a
  folder chosen; speeds chosen beforehand in a button Speeds; a choice of
  playback quality (R3, R3 lighter, R2); Hear and Count-in with menus of their
  own, without their buttons; Formants only with the pitch moved; buttons that
  are on clearly on; no two entries of a menu with the same letter

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.1.0-1
- Export the audio as it sounds (WAV, FLAC, MP3, Opus); hear one part of the mix
  (a channel, the mix without its centre, only the bass, or all but the bass);
  keep the formants; loops, selections kept with a name; each file as it was
  played; keyboard shortcuts of one's own; the whole waveform at once the second
  time; long files read in four parts at once, files read faster and kept in
  half the space; the waveform fills the window when a file is opened

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 1.0.0-1
- Version 1.0.0, the first stable version: the pitch in semitones; tap the
  tempo; the count-in's offset, also set on the waveform, and heard on
  Bluetooth earphones; the count-in's settings easy to reach; reopen the last
  file when starting; the controls in two rows

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 0.2.0-1
- Version 0.2.0: a selection repeated without a gap; a count-in before
  playing; installers for Windows (Inno Setup) and macOS (a .dmg, Apple
  Silicon and Intel), and a .run for any Linux; files opened from the Finder;
  the bookmarks and the cache in the folders of each system

* Tue Nov 24 2026 Nicolas Vaughan <nicolasvaughan@proton.me> - 0.1.0-1
- First package: the speed from 0.25x to 3x with Rubber Band's R3 engine,
  a waveform, the usual controls, bookmarks kept for each file, in English
  and Spanish
