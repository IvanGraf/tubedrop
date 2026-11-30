# Changelog

## 1.4.3 — 2026-11-30 — First public release candidate

- Independent MP3 and MP4 playlist queues.
- Clean filenames with collision numbering and a local cache index; old ID-based files remain compatible.
- Includes previous 1.4.x changes: separate download folders, playlist item selection, recommendation exclusion, neon icons, optional aria2, progress details and SPA-navigation fixes.
- MP3 V0 with covers; MP4 resolution ceiling from 360p to 2160p without video re-encoding.
- Linux and Windows installers, bilingual documentation and offline tests.
- Windows installation remains beta; Linux offline and mocked browser tests pass. Real Windows and full native-messaging integration verification are outstanding.

Packaging-only changes: public documentation, proposed MIT license, CI configuration, and correction of the old version number displayed by `upgrade.sh`. No changes to the downloading engine or extension JavaScript in this package.
