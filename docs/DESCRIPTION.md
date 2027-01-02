How py-slowdown was made
========================

py-slowdown is an audio player that plays a recording slower or faster
without changing its pitch, shows it as a waveform and keeps bookmarks in
it. Nicolas Vaughan made it in November 2026, for music: for practising a
piece and learning it by ear, where one needs to hear a passage again and
again at a speed one can follow. It is an app for music, not for
transcribing speech. It follows the shape of his other desktop
programs, such as py-pdftools (a Qt window, an interface in English and
Spanish, settings kept between sessions). Here I explain how it was made,
in forty-two stages.

py-slowdown is free software, under the GNU General Public License,
version 3 or later. The stretching is done by the Rubber Band Library, by
Breakfast Quay (GPL 2 or later), through a binding of its own; the files
are read with PyAV (BSD), which brings FFmpeg (LGPL 2.1 or later), or with
the ffmpeg program; the sound reaches the sound card through sounddevice
(MIT) and PortAudio (MIT); the window uses PySide6 (LGPL 3), and the
numbers NumPy (BSD). How the files of Transcribe! keep their markers I
learnt from Rory O'Kane's Transcribe-xsc-file-converter (BlueOak 1.0.0),
without taking its code. The pitch detector comes from py-tuner, my own
tuner (GPL 3 or later, https://github.com/nivaca/py-tuner), whose code it
copies; py-tuner, in its turn, owes some of its ideas to Strobie, by
Davorin Šego, and to Entropy Piano Tuner, by Haye Hinrichsen and Christoph
Wick (both GPL 3), and to Tuneo, by Braulio Ríos (MIT with a restriction),
whose sources were read, not copied. To open the audio of a YouTube video
it runs yt-dlp (Unlicense), a separate program, which it does not carry.

Nicolas Vaughan is Associate Professor of Literature at the School of Arts
and Humanities of the Universidad de los Andes, Bogotá, Colombia.

1. A first version
------------------

The requirements were few and clear: open the usual audio files (MP3,
MP4, FLAC and the rest), show the waveform, have the controls of any
player, put bookmarks at the playing position, and change the speed while
the audio plays, with very high quality. The last one decided almost
everything else.

There are several ways to change the tempo of audio without changing the
pitch. The simple ones (overlap-add methods such as WSOLA, or a plain phase
vocoder) are easy to write in NumPy, but they sound metallic or blurred as
soon as the speed is far from 1. The Rubber Band Library is the reference
in this field, and its newer engine, R3 (called "finer"), is clearly better
than the older one with speech and with music. pylibrb gives Python a
direct binding to it, with both the offline and the real-time modes, and
its wheels for Python 3.14 already include the library. I chose the
real-time mode, because the speed must change while the audio plays,
without preparing the whole file again. A first measure showed that R3,
called from Python by blocks of 1,024 frames, runs between 15 and 24 times
faster than real time on this computer, so there was room enough.

For reading the files I chose PyAV, which includes FFmpeg in its wheels and
so reads practically every format, also the sound of video files. Each
file is converted by FFmpeg's resampler to 32-bit floats, mono or stereo
(more channels are mixed down). For the sound card I chose sounddevice
rather than QtMultimedia: its callback runs in a thread of PortAudio,
outside Qt's event loop, so the drawing of the window cannot delay it.

2. Playing at another speed
---------------------------

The engine has two parts. `Renderer` makes the output audio, block by
block, from the decoded samples and a speed; `Player` takes these blocks to
the sound card. A thread of its own (the producer) keeps a short queue
filled, about 0.15 seconds, and PortAudio's callback only copies from this
queue, which costs it less than five milliseconds. A first version used a
quarter of a second; but a change of speed is heard only after the queue
already made at the old speed is played, and at 3× that delay was audible,
so I made it shorter.

The position shown must be the one that is heard, also at another speed.
Each block therefore carries the frame of the file where it starts and how
many frames of the file each output frame is worth. To make the output of
Rubber Band correspond exactly to a point of the file, the stretcher
receives before that point the audio that precedes it (the padding that
Rubber Band asks for at the start), and the first output frames, as many as
its announced delay, are discarded. A test with a file of clicks, one per
second, confirms it: at every speed from 0.25× to 3× each click is heard
within 20 milliseconds of the time the position says, and within about
3 milliseconds between 0.5× and 2×.

At speed 1, R3 is not transparent: with a noisy sound the difference
between its output and the original was about −40 dB. So at 1× the file is
copied as it is, sample by sample, and Rubber Band is used only at other
speeds. Each cut (a pause, a seek, the change between the copy and Rubber
Band) is smoothed with a ramp of a few milliseconds, going down before the
cut and up after it, so it does not click. One problem appeared here: on
a seek, the few frames kept to go down to zero were sometimes played before
the producer put the next block in the queue, and so they were not faded.
Now they are faded at the moment of the seek.

3. Long files
-------------

A recording of two hours, in stereo and in 32-bit floats, takes
about 2.5 GB. To keep it all in memory was not reasonable, and to decode it
on the fly, with seeking, would complicate every jump. The decoded samples
go instead to an unnamed temporary file in the user's cache folder (not
`/tmp`, which on Fedora lives in memory), mapped in memory with NumPy, so
the system keeps in memory only what is read. When the file is closed, or
the program ends in any way, the temporary file disappears with it.

The decoding runs in its own thread. While it goes on, the window draws and
plays what is already there, and the status bar shows the percentage.
Since the size of the temporary file is computed from the duration that the
file announces, a file longer than announced makes it grow, without losing
what was written. The waveform is drawn from peaks (the minimum and the
maximum of each group of 256 frames), computed during the decoding; when
the view is closer than one group per pixel, the samples themselves are
used.

4. The window
-------------

The window has the waveform on top, with a time ruler, the part already
played in another colour, the position as a red line and the bookmarks with
their labels; under it, the controls (to the start, back, play or pause,
stop, forward, to the end), the time, the speed (a slider and a number box,
from 0.25× to 3×, and a button for 1×) and the volume; on the right, the
panel of bookmarks, where a label is edited in place and a double click on
the time goes there. The waveform is scaled to the loudest point of the
file, because a quiet recording looked almost flat. All the actions have
keyboard shortcuts, and the back and forward buttons keep jumping while they
are held down.

The bookmarks and the point where each file was left are kept in a JSON
file in the user's data folder, by the full path of the audio file, which
is not touched. The interface is written in English, and its Spanish
translation is an XML file of texts, as in py-pdftools; the language
follows the system's unless one is chosen in Settings.

5. The licence, and the packages
--------------------------------

When the first version was done, a question was left about its licence.
pylibrb declares "GPLv2" and ships the bare text of version 2, with no "or
later" anywhere, not even in its source files. If it is GPL 2 only, it
cannot be combined with a program under GPL 3 or later, and not with PySide6
either (LGPL 3, or as Fedora packages it, LGPL 3 or GPL 3). The Rubber Band
Library itself has no such problem: its headers say "version 2 of the
License, or (at your option) any later version". So I kept the licence of
all my programs, GPL 3 or later, and replaced pylibrb by a small binding of
my own (`rubberband.py`), with ctypes, to the C interface of Rubber Band,
which has all that the engine uses. It loads the library of the system
(rubberband-libs in Fedora, librubberband3, or librubberband2, in Debian and
Ubuntu, rubberband in Homebrew), or a copy inside the package. The tests
passed as they were, with the new binding.

The release tooling is the same as py-pdftools': a signed RPM (also built
on Copr), an AppImage, a Debian package made from it, the wheel, the
source and a ZIP, every file signed with the project's key, with
`SHA256SUMS`, a signed tag, and every signature checked with only the
published key before anything is published. Two things were new. First,
Fedora has no package of PyAV, so the files can also be read by the
`ffmpeg` program (ffmpeg-free), through a pipe, with `ffprobe` for the
duration; the RPM uses it, and the tests run with both. Second, the
AppImage must run on systems older than the one where it is made, and
Fedora's Rubber Band and PortAudio need glibc 2.43 and 2.38 (PortAudio
also JACK and PipeWire). `tools/build-libs.py` compiles both from their
sources, which it checks by their SHA-256, with zig's compiler for glibc
2.28 and with the C++ library inside: Rubber Band from its single-file
build, with its own FFT (it runs 12 to 19 times faster than real time,
somewhat slower than with FFTW), and PortAudio with only ALSA, which it
loads when it runs, and which PipeWire and PulseAudio serve. Since that
Rubber Band is distributed in binary form, its source is published with
each release, as the GPL asks.

A test of the installer, run in a temporary home, went into my real data
folder, because the shell had `XDG_DATA_HOME` set; the installer only
removes what it made, so nothing was lost. The installer's own test, in
`tests/`, gives it a home of its own and no `XDG_DATA_HOME`.

6. The documentation
--------------------

The documentation follows that of py-pdftools, in English and Spanish: the
READMEs, the changelogs, these two descriptions, a list of the open-source
software the program uses, with its versions and licences
(`docs/THIRD-PARTY.md`, `docs/TERCEROS_es.md`), the manual pages, and a user
manual in each language (`docs/MANUAL_en.tex`, `docs/MANUAL_es.tex`, made
into PDFs with LuaLaTeX, with an index). The manual tells how to install
the program and check the signatures of a release, the window, opening a
file, the controls, the speed, the waveform, the bookmarks, the settings,
the files it keeps, the keys, and what to do when something goes wrong. Its
pictures, ten in each language, are made by `tools/manual_images.py`: the
window, drawn offscreen with a sample recording made by ffmpeg, with a
configuration of its own, so that the user's settings are never read nor
written.

The Spanish pictures showed two things that the window had wrong. Qt's own
words (OK, Cancel, and the names of the keys in the menus: Space, Left)
were in English, because Qt's translations were not loaded; now they are,
in the language of the interface, and the speed is written as 0,75× in
Spanish. And the list of keys of Help named them in English; now it names
them in the language of the interface too. The manuals also showed that
the monospaced font joined two hyphens into a dash (`--help` came out as
`–help`), so TeX's ligatures are turned off in it.

7. Installers for Windows, macOS and Linux
-----------------------------------------

The packages so far served Linux, and macOS only from the source. For the
installers of the other two systems I followed py-words, which already has
them: each carries its own Python, a pinned build of python-build-standalone
checked by its SHA-256, with the program and its wheels installed into it
and Qt trimmed as in the AppImage, and each is made on its own system, by
GitHub, which installs it, tries it with `packaging/installer/check.py` (a
file read and stretched, PortAudio found, the window made), removes it,
and adds it to the release; `tools/release.py --installers` then signs them
here and copies them to Codeberg. For Windows it is a setup made with Inno
Setup, for one user without administrator's rights or for everyone, with
an entry in the Start menu and py-slowdown in "Open with" for audio files,
under a file type of its own, so no other program loses the files it
opens. For macOS it is a disk image with `py-slowdown.app`, one for Apple
Silicon and one for Intel, rather than py-words' package: py-slowdown is
only a window, and dragging it to Applications is what a Mac user
expects.

Rubber Band had to be compiled for each. For Windows, zig makes the DLL
from Linux as well, and it needs only what Windows 10 already has; for
macOS it is compiled on the Mac, with Apple's clang, because there Rubber
Band uses Apple's own FFT, in a framework that zig does not bring.
PortAudio comes with sounddevice's own wheels for both. Laying out the
installers here, with the packages for Windows and macOS (`--stage-only`),
showed two things: PySide6 and PyAV need macOS 13, not 11, and the
bookmarks and the decoded sound went to `~/.local/share` and `~/.cache` on
every system. They now go where each system keeps such things
(`%APPDATA%` and `%LOCALAPPDATA%` on Windows, `~/Library` on macOS). And
files opened from the Finder reach a program as an event, not as an
argument, so the window now takes them.

For Linux, the RPM, the Debian package and the AppImage were already
there; but the AppImage puts nothing in the menu, and many distributions
use neither of the two packages. So there is also an installer, a `.run`
made from the AppImage, as the Debian package is: a shell script followed
by its contents, checked by their SHA-256, which installs for the user or,
with sudo, for everyone, with the command, the menu entry, the icons, the
manual pages and an uninstaller that removes only what it put. Its test
builds it from a stand-in AppImage and installs it in a home of its own,
with its own data folder too (the lesson of stage 5).

None of the installers is signed by Microsoft or Apple, which needs
certificates that cost money every year; so SmartScreen and Gatekeeper
warn the first time, and the manuals say what to do. The signature of
each file, with the project's key, is what proves that it is the one
published.

8. Repeating a selection, and counting in
----------------------------------------

Two things that musicians, above all, ask of such a program came next: to
repeat a passage again and again, and to be counted in before the
recording starts.

The repeating had to be without a gap, which ruled out the simple way, a
seek back to the start each time the end is reached: that leaves a small
silence and a click, and with the stretcher it would restart Rubber Band at
every turn. Instead, the selection is repeated where the file is read, so
that the renderer, and through it Rubber Band, receives one continuous
stream: the selection, then the selection again. At the joint, the last
hundredth of a second of the selection fades out while what precedes its
start fades in (an equal-power crossfade), and the stream goes on from the
start, so the end runs into the start with neither a gap nor a click. Each
block of output stops at the end of the selection, so that the position
shown jumps back to its start exactly when the start is heard. The tests
check that at normal speed the output is the selection itself, sample for
sample, turn after turn, with no jump at the joints; that while stretching,
the click of the test file in the selection is heard once per turn, in its
place, and each turn lasts what it should; and that the position never
leaves the selection. A first version of the test counted the clicks by
their place in the file, so the same click, heard in every turn, was
counted once; they are now counted by when they are heard.

The count-in is a few clicks made by the program (short tones, the first
higher and louder), put at the front of the queue of sound, before the
recording: so it is exact to the sample, and the recording comes in on the
next beat. Its tempo can follow the speed, so that a song at 120 BPM played
at half speed is counted at 60, as it will sound. The waveform shows the
beat in large figures while it counts.

Three things went wrong on the way. Clicking the new buttons checked the
menu item but did nothing: the window connected its actions by `triggered`,
which a change made by a button does not emit; actions that are switched on
and off are now connected by `toggled`, which a test now checks. The
selection was drawn under the waveform, where only its gaps showed it; it
is now drawn over it, transparent. And the two new buttons squeezed the
volume slider to nothing, so the speed slider is now narrower. In the
dialog of the count-in, the numbers are written as the language of the
interface writes them (0,75× in Spanish).

9. A sound that broke off
-------------------------

After 0.1.0 was published, the sound broke off about once a second while
it played. My checks on the real sound card had driven the player without
the window, so they had not seen it. Run with the window, a long file and
the sound card, and with each part timed, the cause was plain: the
callback that feeds the sound card took less than two milliseconds, but it
ran late. It is Python code, and must wait for Python's lock; and each time
the red line of the position moved a pixel (every 1.3 seconds in a file of
twenty minutes), the window drew the waveform again, as a polygon of
thousands of peaks that Qt filled in 110 to 265 milliseconds, with the lock
held. The sound card's buffer held 35 milliseconds.

The waveform is now drawn once, with NumPy, into two images, the played
part and the rest, and when the position moves they are only copied; a
drawing takes two to five milliseconds, and a move of the position less.
The buffer of the sound card is also 0.1 seconds now, for room. With a
large window, while the file is still read, and zoomed in to the samples,
there were no breaks in the sound, even with the old buffer. A test keeps
the waveform from being drawn again when the position moves.

10. The pitch
------------

Rubber Band moves the pitch as well as the tempo, in the same pass, so the
pitch in semitones needed little in the engine: the plain copy of the file
is now used only at 1× and at the recording's own pitch, and the
stretcher, given the factor of the frequencies (2 to the power of the
semitones over twelve), does the rest. Changing it while the recording
plays is what Rubber Band's option for pitch that changes as it plays is
for, so the stretcher is made with it. The measurements were the test: a
tone of 220 Hz, moved by each pitch at several speeds, lands within a
cent of the frequency asked for, an octave down at 0.25× and an octave up
at 3× included, and the clicks of the test file stay in their place.

Two measurements misled me first. The FFT of the test, at its length,
cannot tell frequencies closer than 2.7 Hz apart, which an octave down is
more than a quarter of a semitone; the peak is now found between its bins.
And at 1.5× a click of the file fell inside the stretch measured, and
spread over the whole spectrum; the stretch is now taken between two
clicks. A test of a change of pitch in the middle of the sound found a jump
too, but it was my test's own seek, which, without the player, fades the
new sound in and not the old one out.

The pitch box made the row of controls too wide: the window could not be
narrower than 1350 pixels, more than a common laptop screen. The speed,
the pitch and the volume are now in a second row, and the window can be
800 pixels wide.

11. A count-in that was not heard
---------------------------------

The count-in did not work for me: I heard no clicks. Recorded in the
callback, with the real window and sound card, the four clicks were there,
at the tempo set, before the music. So the sound was followed further, into
a silent virtual output of PipeWire made for the test, with the program
playing into it: there too the clicks arrived whole. So they were lost after
PipeWire; and the output was a pair of Bluetooth earphones, which, like
many, may mute themselves while they receive silence and take a moment to
wake, so that a click of 35 milliseconds after silence would not wake them,
and the music, which goes on, would. The count now begins with a very faint
hiss (about −58 dB), four tenths of a second before the first click, and
keeps it, fainter, between the clicks, so that the output is never exact
silence while it counts; the clicks are fuller, a tone and its octave for 60
milliseconds. Through the virtual output, the hiss and the clicks arrive as
they should.

12. Tapping the tempo
--------------------

To set the tempo of the count-in, the simplest is to tap it: a button, Tap,
beside Count-in, and the key T, pressed with the beat while the music
plays. The tempo is the middle value (the median) of the intervals between
the last eight taps, not their mean, so that one tap early or late does not
move it; a pause of more than two seconds begins a new measure. What is
tapped is the tempo heard, so at another speed, when the count-in follows
the speed, the recording's own is kept (the tempo tapped divided by the
speed): a beat tapped at 60 at half speed is 120 in the recording, and the
count-in is right at every speed. The tests tap with times given, not with
the clock, uneven by a few hundredths and with one tap late. In the dialog,
the box of the tempo and its Tap button side by side left the label without
the box its key leads to, so it showed its ampersand ("&Tempo"); the label
now names its box.

13. The recording off the beat
------------------------------

After the count, the recording comes in on the next beat only if its own
first beat is exactly at the position, and often it is not: a bookmark a
little before the first beat makes the music come in late. So the
count-in has an offset, in seconds of the recording, from 2 earlier to 2
later. Later is simple: the count is longer, by a faint hiss. Earlier
means that the end of the count, the silence after its last click, is
shortened, so the recording comes in sooner; it can go no further than the
last click, which is never cut, and the dialog says so when more is asked
for. Being in seconds of the recording, the offset is divided by the speed
before it is heard: a first beat 0.2 seconds after the position, at half
speed, comes 0.4 seconds later, and an offset of −0.2 is right at both.

A number of seconds is not how one thinks of the place of a beat, so it
can also be set on the waveform, where the beat is seen: a right click on
the recording's first beat sets the offset from the position to that
point, and a green line marked 1 shows where the count-in expects it, to
check it by eye.

Since the program already remembered where each file was left, one more
setting made it pick up a session where it stopped: Settings > Reopen the
last file when starting, off at first, opens the last file again, at its
place, unless another is named on the command line, or the last one is
gone.

14. A waveform that stayed half drawn
-------------------------------------

After 1.0.0, a file just opened sometimes showed a waveform that did not
fill the window. It was drawn while the file was still being read, and
nothing asked it to be drawn again: neither the reading, as it went on,
nor its end, when the real length took the place of the announced one. It
stayed so until a click or a resize redrew it. Now the waveform follows the
reading.

That fix had a cost that I measured before going on. Each drawing during
the reading makes the two images of the waveform again, and on a screen
of 3800 pixels that took 18 ms, up to thirty times a second, with the GIL
held: the same kind of load that broke the sound after 0.1.0. Three
changes followed. While a file is read, the waveform is drawn at most five
times a second, and once more at the end. The images are kept while only
the position moves, even during the reading: they are made again only when
the column where the reading ends, within the view, or the loudest peak
read so far (the scale) changes. And instead of filling two 32-bit images
with NumPy, the program makes one map of bytes and lets Qt colour it twice,
from a table of two colours. At 3800 pixels the images take 2.7 ms instead
of 12, and reading a file of 30 minutes makes them 13 times, not about 75.

The decoded samples went from 32-bit floats to 16-bit integers in the
temporary file, which is half the size: 1.3 GB for two hours of stereo. A
16-bit file, by far the most common, is kept exactly, sample for sample;
other files lose what is below about -96 dB, less than the noise of any
recording. What goes past full scale, as some decoded MP3s do, is clipped,
as the sound card would clip it anyway.

Opening a file was still slow, and when I measured it, the decoding itself
was less than half of the time. An MP3 comes from FFmpeg in pieces of 1152
frames or fewer, about 69,000 for 30 minutes, and each piece was converted
to an array, turned into 16 bits by NumPy, written to the temporary file
and added to the peaks, one by one, in Python. Now FFmpeg's resampler gives
16-bit samples itself (it rounds and clips as the program did: not one
sample differed in 30 minutes of MP3), the readers gather the pieces in
blocks of 32,768 frames before handing them over, the peaks are found in
the integers, and PyAV decodes in several threads where the codec allows
it. A file of 30 minutes is read in 1.3 seconds instead of 2.2 as MP3, and
in 0.3 instead of 1.2 as FLAC; with the ffmpeg program, as in the RPM, the
MP3 takes 1.1 seconds instead of 2.0.

15. Reading in parts
--------------------

To go further I measured on a real recording, an MP3 of an hour and
38 minutes (48 kHz, 230 kbps): 7.5 seconds to read it whole, of
which FFmpeg's own decoding is between 3.4 and 4.3. More threads did not
help: PyAV makes a call of Python for each of the 244,000 pieces of the
MP3, and threads take turns with the GIL, so that four were slower than
one. Processes did help: four decoded it in 2.9 seconds.

So a long file (four minutes or more) is read in four parts at once. The
program reads the first one itself, as before, so that it can be played
and drawn at once; each of the others is read by a process of its own,
the program itself with PyAV (`python -m py_slowdown.parts`) or the ffmpeg
program, which writes 16-bit samples into a temporary file. The first
version had a thread copying each pipe into its file, and those threads
took the GIL from the reading of the first part, which became 60 % slower;
now each process writes into its file directly, as its standard output,
and the program reads it with another descriptor.

What had to be sure is that the parts join where they should, sample for
sample. I measured it first. After a seek, the timestamps give the exact
place (in an MP3, counted from the start of the stream, about 25 ms after
zero), and every decoder, started elsewhere, gives the same samples as a
straight reading after a while: 50 ms for MP3, half a second for Opus, at
once for FLAC and Vorbis. So each part starts three seconds before its
place, and the second before its place must be identical to what was read
before; if it is not, or a process fails, the program reads on straight
from where it was, and the result is always that of a straight reading,
at most slower. AAC was the exception. FFmpeg's encoder uses noise
substitution, and the decoder makes that noise with a random generator
that runs from the start of the file, so a part begun elsewhere has other
noise in those bands, which cannot be heard but is not the same. AAC is
read straight on, and so is a file played at another rate than its own,
since the resampler has a memory too.

On the recording, the reading went from 7.5 seconds to 3.1 with PyAV, and
from 6.8 to 4.6 with the ffmpeg program, identical to the straight reading
in every sample and every peak. On Windows the program runs in
`pythonw.exe`, which may have no standard output, so the parts run in the
`python.exe` beside it.

16. Hearing one part, and keeping the formants
-----------------------------------------------

The next things were for working out a part of a mix by ear. The menu Hear
chooses the channels (both, one side only, the two in one, or the mix
without its centre, the difference of the channels, which cancels the voice
and the solo when they are in the middle) and a filter: only the bass,
below 250 Hz, or everything but the bass. NumPy has no recursive filters,
and one written in Python would be too slow, so the filters are linear-phase
FIR filters of 40 ms, applied with the FFT on each block with the memory of
the frames before it. A test checks, block by block, that the result is
the convolution done at once. They delay the sound by 20 ms, which is not
heard, and a change while it plays goes from one way to the other in a fade
over a block, so it makes no click. They run in the thread that prepares
the sound, about 120 µs a block, not in the callback of the sound card.

Rubber Band also keeps the formants when the pitch moves, if asked: a voice
moved up keeps its size instead of sounding smaller. The binding only had to
call one more function of the library, and it can be changed while it plays.
To test it I made a vowel, harmonics of 150 Hz shaped by a resonance at
800 Hz, and moved it 7 semitones up: without the option the strongest
partial went to 1122 Hz, with it it stayed at 450.

17. Exporting, loops, and what is kept
--------------------------------------

Export saves the recording, or the selection, as it sounds. It uses a
renderer of its own, so the playing goes on meanwhile, and writes WAV with
Python, and FLAC, MP3 and Opus with PyAV or, in the RPM, with the ffmpeg
program, through a pipe. Two details had to be right. Rubber Band, in real
time, gives a little more than it was given at the end of a file, about
0.1 seconds at 0.75×, so the output is cut where its place in the file
reaches the end; and the delay of a filter is taken away at the start and
pushed out with silence at the end, so that the export has the same length
and its notes at the same places as without the filter. The whole file at
1× is the file itself. It runs about thirteen times faster than real time.

The rest was about keeping things. A selection can be saved as a loop with
a name, in a second tab of the panel. When a file is closed, the program
keeps with its bookmarks how it was played: the speed, the pitch, the way
of hearing, the selection, and the count-in's tempo, only what is not the
usual. The keyboard shortcuts can be changed in a dialog that refuses keys
given to two actions and saves only the changed ones, so that a foot pedal
that sends keys can be used. And the peaks of each file read are kept in
the cache folder, about 4 MB for an hour and a half, so that the next time
the whole waveform and the length are there at once.

The program is for music, not for transcribing speech, and the
documentation now says so; its examples, and the pictures of the manual,
are of songs.

18. A choice of quality
-----------------------

The R3 engine is the best Rubber Band has, and also the one that needs the
most processor. Measured on a recording at 48 kHz, stretched to 0.75×, it
runs about 14 times faster than real time; with its short window, about 31;
and the older engine, R2, about 27. Settings > Playback quality offers the
three: Highest, R3 as before; Lighter, R3 with the short window, for an
older or busy computer, with less delay and a little less detail in the low
notes; and the Older engine, R2, whose crisp attacks some prefer for drums.
The options of a stretcher are fixed when it is made, so a change makes a
new one, from where the output has got to, as a change of speed from 1×
does. Exports always use the highest, since they have no real time to keep.

The menu Playback had grown long, so Hear and the count-in moved to menus of
their own in the menu bar; the count-in's settings, which had been in three
places, are now in its menu and under the arrow of its button.

19. A file of settings beside each recording
--------------------------------------------

What the program kept of each file lived in its own `bookmarks.json`, by
the full path of the recording, so that a recording moved or copied to
another computer lost its bookmarks and its settings. So, when a file is
closed, everything is also written in an XML file of the same name,
`song.xml` for `song.mp3`, beside the recording or in a folder chosen in
the settings: the position, the speed, the pitch, the way of hearing, the
selection, the count-in, the bookmarks and the loops, with the full path,
size and date of the recording. When a file is opened its XML comes first,
found by its path or, if the recording was moved with it, by its name.
Two recordings of the same name in one folder (`song.mp3` and `song.flac`)
would want the same XML, so the second takes `song.flac.xml`; an XML of
that name that is not the program's, or is damaged, is left alone. It is
written whole or not at all, through a temporary file, and where it cannot
be written the status bar says so and `bookmarks.json` keeps it anyway.

With their menus in the menu bar, the buttons Count-in and Hear were no
longer needed, and they went; what the count-in does now, which the button
said, is now in the status bar over the items of its menu.

20. Speeds of one's own
-----------------------

A musician practising a passage goes through a few speeds again and again,
50%, 75%, 100%, so a button Speeds, beside 1×, lists them, with the one
playing ticked; the list is the user's, written as numbers separated by
commas, from 25 to 300, and the slider stays for any other. Adding it to the
menu Playback showed that two of its entries shared the letter of Alt, and
so did three in Spanish; a test now goes through every menu in both
languages.

Two small things followed. The button Formants changes nothing while the
pitch is that of the recording, so it is greyed out then, keeping its
state. And a button that is on was hard to tell from one that is off: the
style of the desktop only sinks it a little. A short style sheet for the
controls fills it with the theme's selection colour, and with grey when it
is on but greyed out.

21. A type of its own, and a first beat that stays
--------------------------------------------------

A file called `song.xml` says nothing of what it is, and a file manager
offers to open it with an editor of text. So the settings files took an
extension of their own, `.slx` (`song.slx`), still XML inside, and the
program became their program: opening one opens its recording, found by the
path it names or, if the two were moved together, beside it. On Linux this
is a type of shared-mime-info, `application/x-py-slowdown`, recognised by
the extension and by the root element of the XML, which the desktop file,
the RPM, the Debian package, the installer of the AppImage and `install.sh`
all install; on macOS the application declares the type in its `Info.plist`;
on Windows the installer writes it in the registry. There I found that
Simulink, of MATLAB, uses `.slx` for its models, so on Windows py-slowdown
becomes the program of `.slx` only where no other program had it, and the
uninstaller gives it back only if it is still py-slowdown's. The `song.xml`
files of 1.2.0 are read as before, and each one is removed when the `.slx`
that replaces it has been written, but only if it names that same recording.
Since the `.slx` was written only when a file was closed, each change to the
bookmarks or the loops now writes it at once, as it writes `bookmarks.json`,
and File > Save the .slx (Ctrl+S) writes it at any moment, and also when the
settings say Not saved, beside the recording, because it was asked for.

The first beat of the count-in was the other problem. It was kept as an
offset from the position, so that moving the position moved it too: after
one seek, the green line no longer was on the beat, and there was no way
back to where it had been. Now the first beat is a bookmark of its own,
with a green flag marked 1, kept with the others in `bookmarks.json` and
in the `.slx`, one in each file; Count-in > The first beat is here
(Shift+C) puts it at the position, also while the music plays. A fixed
beat raised the question of what to do far from it, and the answer was
the grid that the first beat and the tempo make: the program takes the
nearest beat of that grid, before or after the position, and the recording
comes in on it after the count, wherever playing starts. When the nearest
beat asks the recording to come in earlier than the last click allows,
which happens at slow speeds, the beat before is taken. In recordings
whose tempo moves the grid is less exact far from the first beat, but it
never misses by more than half a beat. With a first beat the offset of the
dialog is not needed, so the dialog greys it out.

22. Back to where it started
----------------------------

Space paused and left the position where the music stopped, as every player
does. But a musician who pauses usually wants to hear the same passage
again, and had to find its start each time. So a pause now takes the
position back to where playing started, and Space plays the passage again
from there. The place to go back to is taken when playing starts, and again
when the position is moved while it plays, since a click on the waveform
during the music means "from here"; with a selection repeated it is kept
inside the selection, and at the end of the file the position goes back too.
The old way stays, as Playback > Continue from the pause (Shift+Space),
which goes on from the last pause but keeps the first place to go back to.
The place of the last pause could not be seen, so while the music does not
play the waveform marks it with a red dotted line and a pause sign at its
foot, apart from the position, a solid line. In Spanish, every letter of the
natural names for it was already taken in that menu, so it has no letter of
Alt there, only its key.

The volume, which until then could only lower the sound, now goes up to
150%, for recordings made quietly. Above the recording's level a sample
can pass full scale, so the output is clipped there, and the slider and a
number beside it turn red, as a warning that the sound may distort. The
slider keeps its square curve, so that 150% is a gain of 2.25, about 7 dB.
And the number of clicks of the count-in, which was only in its dialog,
got a submenu of its own, Count-in > Clicks, following the habit of the
program of having its options in the menu bar.

The pitch was a single box of semitones that also took tenths, written in
it, which is not how a musician tunes. It became two sliders, at first each
with a box beside it; then, at the user's wish, without the boxes, and at
last two knobs, as on a mixer, with their values written next to them, 0 at
the top, one step for each notch of the mouse wheel (Qt's dials move three)
and a double click back to 0: semitones, from −12 to +12, and cents,
hundredths of a semitone, from −50 to +50, which add up. The engine already
kept the pitch to the hundredth, so only the window changed. The care was in
showing a pitch as the two numbers: 2.5 semitones is both 2 and +50 and 3
and −50, and a naive rounding made the semitone control jump while the cents
moved. So the two keep what they say while it is still true, a semitone up
or down keeps the cents of a tuning, and only a pitch from elsewhere (a
file, the reset) is shown with the nearest semitone. To make room, the
volume went to the first row. The values, first beside the knobs, ended
inside them: Qt's dial draws its pointer as a dot well inside the knob,
where it covered the text, so the knobs are drawn by the program, as on an
amplifier, with a short pointer at the edge of the face and the value in the
middle, at the same angles as Qt's dial so that the pointer follows the
mouse. The button of the original pitch became ø. The two knobs were then
put closer together, each against its value, and the button Formants went:
keeping the formants is chosen seldom, and Playback > Keep the formants is
enough for it.

One more thing showed up in use: a file with nothing kept opened with the
speed and the pitch of the file before, since the window only changed what
the new file had kept. Now each file first goes back to the usual (speed,
pitch, formants, way of hearing, the tempo and offset of the count-in), and
then gets what was kept of it; the volume and the switches of the count-in
are the user's, not the file's, and stay.

With a first beat, the start of the music is no longer the start of the
file, so Go to the start (Home) now goes to the first beat while the
count-in is on, and to the beginning of the file otherwise; its tooltip
says which, since the same key does two things.

Starting the program with the count-in left on then failed with an error
that the tests had not seen: ticking the count-in while the menus were
being made reached for a menu item not made yet. PySide only prints an
error raised in a slot, and the test goes on, so every test now fails if
one is printed.

Saving everything at once, silently, has a cost: a bookmark put by mistake,
or a speed tried for a moment, is kept. So Settings > Ask to save before
closing a file, on at first, keeps the changes of a file (its bookmarks,
loops and how it is played, but not the position, which moves all the
time) until they are saved, with Ctrl+S or when the file is closed, and
then asks: Save, Discard or Cancel. To know whether there are changes, the
window compares what would be saved with what was saved when the file was
opened or last saved, instead of following every action; the title shows
a dot while they differ. Turned off, it saves as before, as things are
done. Along with it, the keys of Close and Quit became fixed, Ctrl+W to
close the file and leave the program open, Alt+F4 or Ctrl+Q to quit,
since Qt's standard keys change with the desktop and gave Close only
Ctrl+F4 here. And the count-in and the volume became part of what each
file starts from: a new file opens with the count-in off and the volume
at 100%, and the volume is kept with each file, in its `.slx` too.

Version 1.3.0 had a small fault, found at once on my own desktop: the ticks
of the knobs did not show. They were drawn in the theme's Mid colour, which
in my dark KDE theme is that of the background, while the screenshots of the
tests use a light palette. They are drawn now in the text colour, partly
transparent, and a test draws a knob with such a dark palette and checks the
tick at the top. That was 1.3.1.

23. Knobs for the speed and the volume, and the arrow of Save
-------------------------------------------------------------

After the pitch, the speed and the volume became knobs too, so that the
three settings one turns while practising look and work the same: the
value written inside, the wheel by steps, a double click back to the usual
value. The knob of the pitch was made a general one. The speed had a
problem the pitch did not have: 100% is not in the middle of 25% to 300%,
and a knob with 100% at the bottom right of its travel would hide the
setting used most. So the knob puts a value straight up and spreads the
values below it over the left half and those above it over the right half;
dragging, which Qt's dial maps evenly, had to be done by the knob itself so
that the pointer follows the mouse on that uneven scale.

The volume, which went to 150%, now stops at 100%. Boost first let the knob
go on to 150%; it now multiplies the sound and leaves the knob's number as
it is, by a factor chosen in Settings > Volume boost, 1.8 at first. The
knob turns red where the boosted sound passes that of the recording (from
75% with 1.8), and a recording kept by 1.3 with a volume
above 100% opens boosted, at about the same loudness.

Repeat, with nothing selected, did nothing but show a hint; it now repeats
the whole file. Its end is known only once the file is read, so the loop is
set then, if Repeat was turned on before.

The question before closing a file got an arrow on Save, with three
answers kept for the next time: always save this recording's changes,
always save every recording's (which is Ask to save turned off), or never
save this recording's. The choice of a recording is kept in
`bookmarks.json`, and Settings > Changes of this recording shows it and
takes it back; a recording that never saves says so in the title. Qt's
message box cannot have a button with an arrow, so the question became a
small dialog of its own.

While testing this I found that `uv run pytest` had been running the tests
against the program installed on the system, not the source: the virtual
environment had moved with the folder, and its `pytest` still pointed to
the old place. `tools/test.py`, which runs `python -m pytest`, was not
affected.

24. A five-band equalizer
-------------------------

The equalizer has five bands, at 60 Hz, 250 Hz, 1 kHz, 4 kHz and 12 kHz,
each from −12 to +12 dB, on knobs like the others, in a small window that
the button EQ opens and that can stay open while the recording plays. The
filter had the same constraint as those of Hear: NumPy has no recursive
filters, and five of them written in Python would not keep up with the
sound. So the five gains are points of a curve, straight between two
bands on the scale of decibels and of the logarithm of the frequency, flat
beyond the ends; that curve is turned into a linear-phase FIR filter of
80 ms, from the FFT back to time and smoothed with a window, and applied
with the FFT block after block. Measured, each band gives its gain within
0.2 dB, and a block costs about 150 µs. It delays the sound by 40 ms,
which is not heard and which the export takes away, together with the
delay of the filters of Hear, so that an exported recording keeps its
length and its notes in their place. A knob turned while it plays goes
from the old curve to the new one in a fade over a block. The bands are
kept with each file, as the way of hearing is.

Then the three buttons that still had words, Bookmark, Speeds and EQ, got
icons: a ribbon with a +, a speedometer and three faders. The icon themes
exist only on Linux, and each desktop's has another style, so they are
the program's own, small SVGs written in the code and drawn in the colour
of the theme's button text; for a button that is on, in the colour of the
text on the selection, since such a button is filled with it. They are
drawn again when the theme changes, from each button's own colours.
The buttons of playing, repeat and the speaker of the volume, which had
Qt's standard icons, of another style and, with some styles, dark on a
dark theme, were then drawn in the same way, so that the whole row is of
one hand.

25. Thirteen small things
-------------------------

After the icons I listed thirteen improvements of the window, small ones,
and made them one by one, each tested and published on its own. Playback >
Reset the sound puts speed, pitch, the way of hearing and the equalizer
back as in the recording at once, leaving the volume. A speed or a pitch
changed from the keyboard is shown large on the waveform for a moment,
then fades. The saved loops are drawn at the foot of the waveform, each a
band of its own colour (from Okabe and Ito's palette, which those who see
colours badly can tell apart too), and a click on one repeats it. The speed
knob, dragged, stops at the speeds of the list when it passes within four
degrees of one; degrees and not percent, so that it feels the same on both
halves of its uneven scale. A right click on any knob offers its usual
values, the musical intervals for the semitones. The knobs show that they
can be turned, a hand over them and their rim lit, and are reached with
Tab; with the focus, the arrows are theirs and not the window's shortcuts.
The equalizer draws its curve and has presets, its own for music and the
user's. Zoomed in, a strip above the waveform shows the whole file. A click
on the time shows the time left and, with a first beat, the bar and the
beat, counted from it at the count-in's tempo. Hear and the equalizer
became a panel Sound at the side, the equalizer no longer a window of its
own. A compact mode leaves only the controls and a short waveform, always
on top, to keep beside a score. Without a file, the waveform lists the
recordings opened last, each with a small picture of its waveform, kept
with its peaks. And a pinch on a touchpad zooms, as Z zooms to the
selection.

Two lessons came with them. A test that patched `QMenu.exec` hung the whole
suite: PySide does not let a patch on the class reach a menu made inside a
widget, so the menu of a knob is now made by a method of its own, which a
test can read without opening it. And a Spanish letter of Alt, chosen
without looking, fell twice on one already taken; the test of every menu's
letters found both.

26. The whole file, selected or repeated
----------------------------------------

Version 1.5.0 adds Ctrl+A (Playback > Select the whole file), which makes
the whole file the selection. Repeat without a selection already repeated
the whole file since 1.4.0, but once it seemed not to. It could not be made
to fail: the window's tests passed, and the real sound card, recorded
through a null sink of PipeWire, went from the end to the start without a
gap. The only failure was in the tests themselves: on one of the two
machines where I work, `uv run pytest` took the system's pytest, which
imported the installed RPM, then still 1.3.1, without that repeating. A
test now plays past the end of a file with Repeat on and no selection, and
checks that the playing goes on from its start.

27. Files of Transcribe!
------------------------

Version 1.6.0 opens the files of Transcribe! (`.xsc`), with File > Import
.xsc, File > Open, the command line or a drop on the window, so that what
was done in that program is not lost. Seventh String Software does not
publish the format. It is text, in lines of fields separated by commas,
grouped in sections; how the markers are written I learnt from Rory
O'Kane's converter, and the rest from a file of my own, made with
Transcribe! 9. Its tuning, -32 cents, was the pitch I had given the same
recording in py-slowdown, which confirmed that field. The sections become
bookmarks, and the measures only when they have a name of their own: a
piece with every measure numbered would bring hundreds. The beats are not
kept as bookmarks either, but they give the first beat and, by the median
of their intervals, the tempo of the count-in. Some fields (the speed, the
names of the loops) are read as they seem to be, since my file had none
to check them with, and the transposition is not read. The recording is
looked for at the path the file names and, if it is not there, beside it.

The same version makes the Tap button show the tempo as one taps, which
before was only said, for a moment, in the status bar. It shows "…" after
the first tap, then the tempo heard, and keeps it until another file is
opened; the button has the width of its longest text, so the row does not
move.

28. Many files of Transcribe! at once
------------------------------------

After 1.6.0 I had some sixty `.xsc` files in my music folder, and opening
each one to save its `.slx` would have taken an afternoon. Version 1.6.1
adds a script for that, `tools/xsc2slx.py`, which I kept out of the
program: it is put in the folder of the recordings and run there, and it
converts every `.xsc` below it. It does not read the files on its own. It
imports the installed py-slowdown and uses the same reading of the `.xsc`
and the same writing of the `.slx` as the window, so a converted
recording opens exactly as an imported one. If the Python that runs it
has no py-slowdown, it starts again with the Python of the environment
that `install/install.sh` makes. A recording that already has its `.slx`
is skipped, since that file may hold work done since, unless `--force`
is given; `--dry-run` only lists what would be written. A dry run on my
folder found 60 files, of which 56 would be converted and 4 already had
their `.slx`.

29. Where to play on from, and which recording
---------------------------------------------

Two things came up in the same day of practice, for version 1.7.0. The
first was the pause. Since 1.0.0 a pause takes the position back to where
playing started, and the dotted line marks where it stopped; Shift+Space
goes on from there. But in a long piece I often want both: to keep the
place where the passage begins, and still go on from where I stopped,
with the plain Space. Playback > Play from the last pause does that. My
first version of it was wrong: it left the position at the pause and drew
no dotted line, which is only what a usual player does, and lost the
place to go back to. The two lines have different jobs, the solid one is
the anchor and the dotted one is temporary, so with the option the pause
still goes back to the anchor and marks the pause, and only Space changes:
it plays from the dotted line. If the position is moved by hand during
the pause, Space plays from there, since that is clearly what was meant.

The second was a `.slx` copied, with a copy of its recording, into another
folder, while the first recording was still in Downloads. The program
opened the one at the path written in the `.slx`, and not the one beside
it, without saying anything. Now, when both exist and are two different
files, it asks which one to open; the same file reached by two paths (a
link, or the same folder) is not a reason to ask.

30. A shorter File menu
-----------------------

In 1.8.0 File > Import .xsc left the menu. It had never been the only way
in: File > Open, the command line and a drop on the window all take a
`.xsc` as well, and its dialog showed nothing that Open did not show, so
the item only made the File menu longer. The reading itself stays, and so
does `tools/xsc2slx.py`. The Android version, which had no other way to
open these files, lost the import altogether at the same time.

31. Selecting by dragging, the note of a passage, and a reference tone
----------------------------------------------------------------------

Version 1.9.0 came from three requests at once. The first was small:
a plain drag on the waveform now selects, as Shift+drag did. Until then a
drag moved the position along, which I almost never needed, while
selecting is what one does all the time. A click now takes the position
there only when the button is released, and only if the mouse did not
move more than four pixels; otherwise it is a selection, and the position
stays where it was.

The second was to know which note sounds in a passage. The loudest peak
of the spectrum is not the answer, since the second or third harmonic of
a note is often louder than the note itself. So `notes.py` averages the
spectrum of the selection and, for each possible fundamental from E1 to
C7 in steps of ten cents, adds up what there is at its first ten
harmonics, each one weighing a little less than the one before; the
fundamental with the largest sum is the note, and its frequency is then
refined at the peak of its strongest harmonic. The result is written on
the selection itself, as C4 or A3 −20 ¢, and in a new panel Notes, with
the other notes that stand out (those of a chord, leaving out the
octaves and twelfths of the main one, which are its own harmonics). With
a mix, it finds the strongest note, often the bass; with a note whose
fundamental is missing altogether, it names the octave above.

The third was reference pitches. I did not want a keyboard on the screen,
so the reference is a tone that sounds with the recording, playing or
paused, as a drone: a note on a knob, with its cents, alone or with its
fifth, its octave, or a major or minor chord, in a pure, soft or bright
sound, with its own volume. Tone on the note found puts it on the note
just found, as it is heard with the pitch moved, so that it matches the
recording exactly. The tone is a few sine waves that the function of the
sound card adds to the recording; each change fades from the old sound to
the new one along a single block, so that nothing clicks. I checked it
through PipeWire, recording what went out, and not only in the tests.
Notes > Tuning sets A4, from 415 to 446 Hz, for both.

32. The pitch of a passage, from py-tuner
-----------------------------------------

Version 2.0.0 brings into py-slowdown the pitch analysis of py-tuner, a
tuner I made in the same weeks (https://github.com/nivaca/py-tuner). A tuner
must say how far a string is from its note, to the tenth of a cent, and
py-tuner's detector does it in two steps: a coarse period by McLeod's method
(the normalised square difference function, computed with the FFT), with the
octave and the twelfth checked against the harmonics, as Strobie and Entropy
Piano Tuner do; then each harmonic is located exactly, at the true maximum
of the Fourier transform of the windowed frame, and the fundamental comes
from a weighted fit to the model of a real string, with its inharmonicity.
Since both programs are mine and under the same licence, I copied that
module, `pitch.py`, whole, with its tests, rather than making py-slowdown
depend on py-tuner, which would have brought its sound input into every
package.

Three things were made with it. Find the note keeps its method, which
works on chords and mixes, but the frequency it finds is then measured
again on the harmonics, in several frames along the selection, and the
median is taken; on clean notes the error went from up to a cent and a
third to less than a thousandth. The panel Notes also shows the spectrum
of the selection, with its clearest peaks named, as py-tuner does.

The largest is Notes > Track the pitch (P). The detector runs every
twenty milliseconds along the selection, in a thread of its own, so the
window does not wait, and each estimate prefers the octave of the one
before, as Tuneo follows the note that is sounding. Frames 40 dB under the
loudest of the part are left out, and so are lone values. Then the curve
is split into notes, as py-tuner's report of a WAV file does: a note goes
on while each value stays within half a semitone of its recent median, so
that vibrato and slow slides stay one note, and a jump confirmed by three
values starts another. The first version cut a note at every frame that
was missing, so two frames without pitch are now allowed. The curve is
drawn over the waveform, on a scale of notes, with each note named and
its cents. It is drawn once into an image, like the waveform itself,
since painting thousands of points at every step of the position had
already made the sound stutter once. The detector was made for one
string, so in a mix it follows only the strongest line, and where nothing
is clearly periodic the curve has a gap; I prefer an honest gap to a
wrong note. The result is kept in the `.slx` of the recording.


33. Larger controls
-------------------

The Android version got a setting for the size of its knobs and buttons,
since on a phone held beside an instrument they were small for a finger,
and the same setting came here.  On the desktop the reasons are a large
screen seen from the music stand, a few steps away, and a touch screen.
Settings > Size of the controls leaves the knobs, the icons of the buttons
under the waveform and the texts of those buttons as they were (Normal),
or makes them 1.15 or 1.3 times as large (Large, Larger).  Normal stays
the default here, unlike on the phone, where Large is.  The sizes are
always computed from the ones of the layout, so going back to Normal
gives exactly what was there; the number inside a knob grows with it,
and the button Tap, whose width is fixed to its longest text, is measured
again with the larger letters.  In 2.1.1 the speedometer of the speeds
was drawn again, with ticks on its arc and a heavier needle, and the
Android version took it for its button Speeds, which had been a word.

In December 2026 I stopped making the installers for Windows and macOS with
every release. Each run took half an hour or so, GitHub often had no Mac
free and the release waited for one, and most releases changed little for
those two systems. The tag no longer starts `installers.yml`. At first I
kept `tools/release.py --installers`, to make them only for the versions
where I wanted them; the same day I decided not to publish them at all, and
took that option out of `release.py`, with the job of the workflow that
added them to a release. Whoever needs one makes it from the source, on that
system, with `tools/bundle-installer.py`: on Windows it needs Inno Setup, on
macOS the command line tools of Xcode, and on both uv. The README and the
manuals tell how. It is written in `build/installers/`, no longer in
`dist/`, which keeps only the RPM, the source package and the ZIP. Such an
installer carries no signature of mine. The steps for SignPath, which I had
prepared for the Windows one but never set up, went out of the workflow too,
with their configuration. I still run `installers.yml` by hand on a branch,
to see that the installers build, install and run on the two systems; what
it makes stays in the artifacts of the run.

34. “Línea de comandos”
-----------------------

In Spanish, the command line is now “línea de comandos” everywhere, in the
interface and in the documentation, never “línea de órdenes”. The release
script, at the same time, began sending the source RPM to Copr first, and
waiting for its builds, which run the tests again on each Fedora: the tag
and the release on GitHub come only once they pass. Codeberg was left at
the same time: the releases are published on GitHub alone.

35. Opening from YouTube
------------------------

Much of what I practise from is on YouTube, often a live version that
exists nowhere else, and taking its audio out with another tool before
opening it here was always the first step. So File > Open from YouTube
(Ctrl+Shift+O) takes the link of a video, on YouTube or on YouTube Music,
downloads its audio and opens it. The link is filled in from the
clipboard when one is copied there; Ctrl+V on the window, or a link
dragged from the browser and dropped on it, does the same without the
dialog. A link copied from a list (`…&list=RD…`, as YouTube gives when a
song is played from a mix) opens only its video: the program reads the
id of the video from the link itself, in its several forms (`watch?v=`,
`youtu.be/`, `shorts/`, `music.youtube.com`), and gives the downloader
only that.

The downloading is done by [yt-dlp](https://github.com/yt-dlp/yt-dlp),
which I did not make a dependency of the program. YouTube changes its
pages often, and yt-dlp follows with a new version every few weeks; a
copy fixed inside a package, or Fedora's, would stop working sooner or
later, and nothing in py-slowdown could fix it. So the program runs
whatever yt-dlp is installed (from the system, from pip, or the single
file it offers, in the `PATH` or in `~/.local/bin`, which the menu of the
desktop does not always have in its `PATH`), and, if there is none, says
how to install it; the RPM and the Debian package only recommend it. It
is run with `--ignore-config`, so that a configuration file of yt-dlp
cannot change the name or the format of the file, and with `--print` and
`--progress-template`, which make it write the title, the progress and
the final path in lines of my own, easy to read; a dialog shows the
progress and can stop the download, which also deletes the parts left.

The audio is kept as YouTube sends it, Opus or AAC, without converting
it: the program reads both, and a conversion would only lose quality and
take time. It goes to `~/Music/py-slowdown` (the Music folder of the
system), or to the folder chosen in the dialog, which is remembered; the
name is the title of the video and its id, `Liberia [1ORFirKSpXs].webm`,
so that a video already downloaded is found by its id and opened at once,
without downloading it again, and its `.slx` stays beside it as with any
other recording. The tests use a fake yt-dlp, a small script that prints
what the real one prints, so that they need no network: the download, its
progress, an error of YouTube, a download stopped halfway, and the window
opening the link from the dialog, from the clipboard and from a drop.

I have a YouTube Premium account, and the next question was whether the
program could use it. It cannot sign in by itself: yt-dlp no longer takes a
user and a password for YouTube, and I did not want my Google password to
pass through it anyway. What yt-dlp can do is read the cookies of a browser
where one is signed in, so the dialog got *Sign in as in*, with two
browsers, Firefox and Google Chrome (yt-dlp knows more, but I wanted only
these), and None, remembered for the next time. The first try with Firefox
gave only images: with an account YouTube asks for a challenge in JavaScript
to be solved, and yt-dlp, by default, looks only for Deno, which I did not
have. Node.js was there, so the program passes it to yt-dlp
(`--js-runtimes`) when there is no Deno, if the yt-dlp is new enough to know
that option. Then the formats changed: on the official track of "Giant
Steps", without the account the best audio is Opus at 158 kbps; with it, AAC
at 258 kbps and Opus at 301 kbps, and `bestaudio` takes the latter. The
status bar says which audio came, so the difference can be seen. When the
cookies cannot be read, or the challenge is not solved, the message says
what to do. Both choices, the folder and the browser, are also in Settings >
YouTube, where one looks for them first. Later I wanted to choose where the
cookies are, too: a browser may keep them out of the usual place, or have
several profiles, and yt-dlp takes the one used last. So *Cookies in* points
it to a folder, a profile or the folder of the profiles (yt-dlp accepts
both, after `firefox:` or `chrome:`), kept for each browser; a folder
without `cookies.sqlite` (Firefox) or `Cookies` (Chrome) a few levels down
is refused before anything is tried.

By then Settings > YouTube had become a submenu of nine entries in three
groups (the folder, three accounts, a folder of cookies for each browser
and a way back to the usual place), and the dialog of Open from YouTube
repeated most of it. Each choice was in two places, and neither was easy
to read. So the submenu became a single item, Settings > YouTube…, which
opens a small window with three rows: the folder of the downloads, the
account, and the folder of the cookies of the browser chosen (the row is
hidden with None; each browser still keeps its own folder). The dialog of
Open from YouTube now asks only for the link, and says in one line where
and as whom it downloads, with a button Settings… that opens the same
window. Nothing was lost; every setting is now in one place.

36. A Firefox extension
-----------------------

The links I open come almost all from Firefox, and copying each one to paste
it in the window was one step too many. py-pdftools, another program of
mine, already had a Firefox extension that gives it the PDFs of the browser,
and I followed the same scheme here, taking its code where it fitted. The
extension, "Open in py-slowdown" (`firefox/`), adds an item to the menu of
the links to YouTube videos, on youtube.com, youtu.be and music.youtube.com,
and a button for the video shown in the tab; its texts are in English and in
Spanish, by the language of Firefox. My first try with it was in YouTube
Music, and there it showed nothing: the songs there have a menu of their
own, which takes the right click from Firefox, and the page of the song
playing has no link to it. So the same item is also on the page of a video,
outside its links, for the video of the page; Firefox chooses where each
item goes by the address (of the link, or of the page), so the extension
needs no permission to read the pages, and Shift+right click brings
Firefox's menu where the site shows its own. An extension cannot start a
program by itself: Firefox gives the link, by native messaging, to a small
program, the bridge (`bridge.py`), named in a manifest that the RPM and the
Debian package install for every user, and that
`py-slowdown firefox-bridge install` writes for one user with the AppImage,
pip or the source. The bridge accepts only the link of a YouTube video,
reads the video from it as Ctrl+V does, and starts py-slowdown with a link
made again from that id alone, so that nothing else of what comes from the
browser reaches the command line.

That meant that `py-slowdown LINK` had to work, which until then I had
kept out of the command line. And a second window for each link would
have been wrong: the window already open should take it. py-slowdown had
no way to do that, so it got the local socket of py-pdftools: the first
window listens, and a second start with a link gives it the video and
ends; files still open each in a window of their own, as before. If a
dialog is open in the window, a download running or a question, the link
waits until it is closed.

Firefox for Android installs the same extension, and the scheme fails
there twice: it has no native messaging to a program of the phone, and
no items of extensions in the menu of links. I chose not to make a
different extension for it; on Android, the extension opens a page, at
its installation and from its button, which says that it works on a
computer with py-slowdown. Mozilla signs the extension without listing
it on addons.mozilla.org, and the release attaches the signed `.xpi`
(`tools/bundle-firefox.py`, `tools/amo.py`, both taken from py-pdftools).
The tests check the messages of the bridge, the links it refuses, the
manifest installed and removed, the extension against the program (its
id, its version, its texts in both languages), and the socket, with a
second start in a process of its own.

37. The installer in Python
---------------------------

My other projects install from their source with a script in Python, and I
wanted the same here. `install/install.sh` had grown to more than three
hundred lines of bash, and most of them were not work for the shell: paths,
a link, a menu entry, the type of the `.slx` files, a property list for
macOS, the check of Rubber Band and PortAudio. Only the search for a Python
must stay in the shell, because it comes before there is one. So
`install.sh` is now short: it looks for a Python 3.14 or later with venv
and pip, in the same places and the same order as before (or takes the one
given with `--python`), says how to get one if there is none, and runs
`install/install.py` with it, passing on every option as it came.
`install.py` does the rest, `--uninstall` included; the `.run` installer
has its own script and was not touched.

The new one had to do exactly what the old one did. I ran both, one after
the other, in a home folder made for the test, with the libraries taken
from a folder of wheels instead of PyPI and stubs in place of the tools
that touch the desktop (update-desktop-database, gtk-update-icon-cache,
update-mime-database), and compared what each left: the same files, modes
and links, the same files in the environment, the same output. I did it for
a first installation, an update, a file or a foreign link already in the
place of the command, `XDG_DATA_HOME` set, the uninstallation, a Python
given with `--python`, and a PortAudio that cannot be loaded, where both
stop with the same advice. Two things changed: `--help` is written by
argparse, and the messages of `install.py` begin with its own name. Since
`install.py` needs a Python to run, `--help` and `--uninstall` now need one
too. New tests check the folders it chooses, the link, the menu entry and
the type of the `.slx` files, the application for macOS, the advice when a
library is missing, and what the uninstallation leaves.

38. Renaming the presets of the equalizer
-----------------------------------------

The presets of the equalizer could be saved and removed, but not renamed:
a preset saved in a hurry as "new" stayed "new", or had to be removed and
saved again with the knobs set as before. So Presets has now *Rename a
preset*, beside *Remove a preset*, with only my own presets in it; those
of the program are translations, and keep their names. The old name is
proposed, and the preset keeps its gains under the new one. If another of
my presets already has that name, the program asks before replacing it,
since saving one over another loses it without a word. Slowdown, the
version for Android, got the same item at the same time, with the same
question. A test renames a preset from the menu, answers no and yes to the
question, and checks that an empty name, the same name or a cancelled
dialog change nothing.

39. The folder of the downloads
-------------------------------

The audio from YouTube goes to `py-slowdown` in the Music folder, which
the program asks of Qt, and Qt of `~/.config/user-dirs.dirs`. On one of my
computers that file gave my home folder as the Music folder, as
xdg-user-dirs writes it when there is no such folder the first time it
runs, and the downloads ended in `~/py-slowdown`, a folder of their own in
my home. A home folder is no Music folder, so the program now takes it as
none, and uses `~/Music/py-slowdown`, as it did already when the system
named nothing. A test gives the Music folder as a folder of its own, as
the home folder (with and without a slash at the end) and as nothing.

40. The extension only when it changes
--------------------------------------

Until 2.4.1 the Firefox extension had the version of the program, so each
release packed it again, sent it to Mozilla to be signed and attached it,
even when not a line of it had changed. py-pdftools had stopped doing this
before, and I took its way here: the extension keeps its own version, raised
to that of a release only when something in `firefox/` changes, and only
then is it signed and attached; the notes of a release without it say
which release has the latest. Since Mozilla takes each version only once, a
change of the extension without a new version would be lost, so the release
script stops before it starts and says which files changed. A test makes a
small repository and checks what the script finds after a change of the
program, a change of the extension and a new version of it.

41. The X11 libraries of Qt
---------------------------

In December 2026 I sent py-words, another program of mine, to the catalogue
of AppImages, whose test runs each AppImage on the oldest Ubuntu still
supported. There it ended at once with "no Qt platform plugin could be
initialized", and the AppImage of py-slowdown did the same: since 6.5, the
plugin of Qt for X11 needs `libxcb-cursor` and seven other small libraries
that many systems do not install, and the AppImage counted on the system for
them. Fedora has them all, so I never saw it. In 2.4.2 the AppImage carries
them, from Debian 10 (built for glibc 2.28, like Rubber Band and PortAudio
in stage 5), pinned by their SHA-256 sums and with their copyright notices,
and `packaging/appimage/x11_libs.py`, at the end of the `sitecustomize.py`
of its Python, loads each one only when the system lacks it, before Qt
starts. `libxkbcommon-x11` works only with the `libxkbcommon` of its own
version, so the two come together, or both from the system. The `.run` and
the `.deb` are made from the AppImage, so the hook finds the folder next to
itself, and all three are fixed at once. In a container like the test's, the
window now opens.

42. A `.slx` and its recording, found again
-------------------------------------------

Two things went wrong with a `.slx` opened by itself. When its recording
was neither at the path it names nor beside it, the program said only that
it could not find it, and there was nothing more to do but look for the
file by hand and open it, without its settings. Now it says where the
recording was and offers to find it: the dialog starts beside the `.slx`,
with the old name, and the file chosen opens with what the `.slx` kept,
which names it from then on.

The other was worse, because it made files. A `.slx` may have another name
than its recording, `notes.slx` for `song.mp3`, but the program wrote each
change to the `.slx` it would give the recording by its name, so a
`song.slx` appeared beside the one opened (or `song.mp3.slx`, if
`song.slx` was another file's), and the two then went apart. The window
now keeps the `.slx` it came from and writes there. It also remembers it in
the settings, so that the recording opened again later from the list of
recent files, without the `.slx`, still reads and writes `notes.slx`, as
long as that file is there and still names it. Two tests open such a
`.slx`, change it and reopen the recording, and find a recording that was
moved and renamed; an older one, where a copied `.slx` is opened with a
recording of its own beside it, now checks that no copy is made.

Testing
-------

The program has 404 tests (`tests/`), which `tools/test.py` runs at once,
each file in a process of its own, in a few seconds; the `%check` of the RPM
runs them the same way, with Fedora's Python, on the installed package. They
read the five main kinds of files (WAV, FLAC, MP3, AAC and Opus), made by
the tests themselves, with PyAV and with the ffmpeg program, and check that
the decoded samples are the written ones, also when a file is longer than it
announces or is cut halfway. They check that at 1× the output is the file
itself, sample for sample; that at six speeds the output has the right
length, keeps the pitch (a tone of 220 Hz stays at 220 Hz) and keeps each
click at its place; that a seek while playing makes no click; and the
binding to Rubber Band, also when the library is missing; and the repeating
of a selection, at normal speed and stretching, the count-in, and the pitch,
by the frequency of a tone. They check the reading in parts, identical to
the straight one with each codec and both readers, and its going back to the
straight reading when a part does not agree; the filters of Hear against a
convolution, and that a change makes no click; the formants, by the
resonance of a vowel; the equalizer, by the gain of each band and by a
convolution; each quality, by its engine, its length, its pitch and its
clicks; the export, its lengths, the places of its clicks and its formats;
and the loops, the settings kept for each file, the `.slx` file of each
recording (moved with it, two of the same name, a folder chosen, a folder
that cannot be written, the `.xml` files of 1.2.0, opening it), the first
beat and its grid, the keyboard shortcuts and the waveform kept for the next
time; and the window's details: the menus and the keys of the knobs, the
detents of the speed, the loops on the waveform, the clock, the panel Sound,
the compact mode, the start screen, the zoom to the selection, and selecting
by dragging; and the notes found in tones, chords and noise, and the
reference tone, which must not click; py-tuner's own tests of the pitch
detector (strings of known frequency, with noise, a weak or missing
fundamental, inharmonicity), and a melody tracked note by note, within a
fifth of a cent, the splitting into notes, and the pitch tracked in the
window, kept in the `.slx` and opened again; the links of YouTube
recognised, and the downloading with a fake yt-dlp (its progress, its
errors, a download stopped), from the dialog, the clipboard and a drop, with
a browser's account and without it; the bridge with Firefox, its messages
and its manifest, the extension against the program, and a link given to the
window already open. The player is tested with a sound card that the tests
drive themselves, and the window offscreen: opening a file, the controls, a
pause that goes back, the volume above 100%, the clicks of the count-in, the
speed, the pitch in semitones and cents, the bookmarks, the point where it
was left, a file that is not audio, the window without Rubber Band, and the
Spanish interface, whose file must have every text of the program and no
other. Other tests check the packaging and the documentation: the versions
agree, the licence, the desktop file, the type of the `.slx` files (through
`update-mime-database`), the metainfo, the spec, the manual pages, the
icons, the signing key and the signing of a release (with a key made for the
test), and that the manuals have the version of the program, the same
pictures in both languages, and their PDFs; and the installers: the `.run`
installed and uninstalled, the Inno Setup script, and the names that the
workflow makes and the release looks for. Besides, the player was run on the
real sound card at seven speeds, with no buffer underrun, also through the
PortAudio and the Rubber Band compiled for the AppImage; the AppImage was
built and started with a file, the Debian package was built and its contents
checked, the RPM was built (its tests need two Fedora packages not installed
here), and the installer installed the program in a temporary home and
removed it, and was compared there with the one in bash it replaced (stage
37). The bridge was run as Firefox runs it, with a link, against a window
open (which took it) and with none (a new one started and opened it). The
program has 114 text files and about 33,200 lines (21,800 of them in
Python).
