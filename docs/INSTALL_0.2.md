# Installing the macOS 0.2 candidate

The candidate targets Apple Silicon. The bundle declares macOS 26.0 or later.
It was tested on macOS 27.2.1; a separate minimum-OS and clean-Mac test is
pending. Python and the source repositories are not required to run it.

1. Obtain `WaveStudio-0.2.0rc1-macos-arm64.zip` from the distributor.
2. Compare its SHA-256 with the [artifact manifest](../validation/results/v02-07/artifact-manifest.json)
   using `shasum -a 256 WaveStudio-0.2.0rc1-macos-arm64.zip`.
3. Extract the ZIP and move WaveStudio.app to Applications.
4. Open the app. It is ad-hoc signed and unnotarized. macOS may require
   explicit approval in System Settings > Privacy & Security after an attempted
   launch. Only approve a copy whose checksum and origin you have verified.

For a manual update, quit Wave Studio, back up your projects, verify the new
archive, and replace the application in Applications. Projects are stored
separately. Keep the previous application if rollback is needed. No automatic
updater is included.

The candidate includes embedded examples and supports offline project editing,
simulation and export. Review [known limitations](../validation/V02_07_RESULTS.md)
before using quantitative results.
