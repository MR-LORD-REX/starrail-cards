# Changelog

All notable changes to Starrail Cards are recorded here. The project follows
semantic versioning while it is in beta. Entries describe the source tree and
do not imply that a release has already been uploaded to PyPI.

## 0.1.0b1

The first public beta packages the complete card rendering library.

- Added asynchronous Enka and HoYoLAB clients backed by `hoyo-py`.
- Added 16 card methods and 18 layout templates for profiles, characters,
  calendars, battles and owner progress.
- Added typed results, roster/world/run navigation and response replay through
  `render_from_data`.
- Added 13 locales, packaged artwork and fonts, and a bounded artwork cache.
- Added optional `hsr-opt` benchmark scoring with lazy client ownership.
- Added MkDocs reference pages, a generated gallery and offline rendering
  guidance.
- Added privacy controls for card labels and documented the boundary between
  rendered images and retained account data.

This is a beta release. Provider response shapes, card layouts and public API
details may change before 1.0.0. Review the [privacy guide](guides/privacy.md)
before sharing generated images or saved SDK responses.

