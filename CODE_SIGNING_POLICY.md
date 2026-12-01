Code signing policy
===================

What is signed
--------------

Since December 2026 the installers for Windows and macOS are not published
with the releases. Whoever needs one makes it from the source, on that
system, with `tools/bundle-installer.py` (see the README). No installer is
signed with Authenticode or by Apple, nor with the project's key: the
workflow `.github/workflows/installers.yml` is run by hand only to check
that the installers still build, and nothing it makes is published.

The libraries that an installer carries (Python, Qt, FFmpeg, NumPy,
Rubber Band and the others, listed with their licences in
[docs/THIRD-PARTY.md](docs/THIRD-PARTY.md)) are not signed by this project:
they are those of their own maintainers.

Every file of every release has a detached signature (`FILE.asc`) made with the project's own GPG key,
[packaging/RPM-GPG-KEY-py-slowdown](packaging/RPM-GPG-KEY-py-slowdown);
see the README.

Team roles
----------

py-slowdown has one maintainer, who holds every role:

- Committers and reviewers: [Nicolas Vaughan](https://github.com/nivaca)
- Approvers: [Nicolas Vaughan](https://github.com/nivaca)

Changes proposed by anyone else (pull requests) are reviewed by him
before they are merged. Multi-factor authentication is used for GitHub.

Privacy policy
--------------

This program will not transfer any information to other networked systems
unless specifically requested by the user or the person installing or
operating it.

py-slowdown reads and plays the files one opens, and writes its settings,
its bookmarks and the `.slx` of each recording on the computer itself. It
never connects to the internet.
