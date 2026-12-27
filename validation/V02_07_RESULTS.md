# V02-07 — Release candidate

The macOS Apple Silicon candidate is built from Studio **0.2.0rc1** and
WaveSimulator2D **0.2.0.dev3**. The engine is exactly pinned in the Studio
wheel. The candidate is an experimental evaluation build. Final 0.2.0 release
acceptance remains open.

## Artifacts and evidence

- Exact wheels are in [packaging/wheels](../packaging/wheels/).
- [Artifact manifest](results/v02-07/artifact-manifest.json) records wheel and
  ZIP SHA-256 hashes, size, platform and signing scope.
- [Bundle workflow](results/v02-07/bundle-workflow.json) records 24 native
  Cocoa CPU/MPS example runs, PNG/JPEG decoding, offline reopening, Run/Pause,
  Step, references, CSV and PNG export. Maximum tested CPU/MPS relative L2
  difference is below 0.001.
- [Mach-O inventory](results/v02-07/mac-distribution.json) records 264 arm64
  binaries and a highest declared minimum target of macOS 26.0. The actual
  test ran on macOS 27.2.1. Minimum-OS compatibility remains unverified.
- Combined Studio/engine regression: 330 passed. The bundle was ad-hoc signed
  and passed local strict signature verification. No notarization is claimed.

The generated ZIP is kept locally under
`dist/v02-07-rc1/WaveStudio-0.2.0rc1-macos-arm64.zip`. It is excluded from
Git because of its size. Build instructions are in [DEVELOPMENT.md](../docs/DEVELOPMENT.md).
The ZIP is suitable for attachment to a GitHub Release after the distribution
review. Its hash is recorded in the manifest.

## Remaining acceptance

A02-02 and A02-04 quantitative field gates remain failed, as documented in
[V02-06](V02_06_RESULTS.md). The historical GUI interruptions, human keyboard
and VoiceOver acceptance, clean-Mac offline installation and minimum-OS test
remain open. The project redistribution permissions and complete third-party
notices require review. The collected notices are incomplete. Developer ID
signing and notarization remain a distribution decision. Windows and Linux
remain deferred. No final release or universal accuracy guarantee is claimed.
