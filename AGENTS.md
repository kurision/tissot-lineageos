# Workspace instructions

Before editing any file, explain the problem, the exact proposed change
and file, why that location is appropriate, and how the change will be
checked. Wait for my explicit confirmation before editing.

Do not start a kernel build unless I ask.

## Tissot builds

Use `scripts/build-tissot.sh` from the root of this repository for kernel
builds, staging, and ROM builds.

- `./scripts/build-tissot.sh all` builds the kernel, stages it, and builds
  the ROM. Use it when the request includes all three steps.
- `./scripts/build-tissot.sh kernel <run>` builds the kernel and modules.
- `./scripts/build-tissot.sh stage <run>` stages a completed kernel run.
- `./scripts/build-tissot.sh rom` checks the staged hashes and builds the ROM.

The [build guide](docs/building.md) documents the environment and outputs.

## Mainline transition

The goal is to move Tissot to LineageOS mainline. Read
[the migration record](docs/mainline-transition.md) before mainline work.
Keep ACK 6.18 recoverable and preserve the existing dynamic partition layout.
The current build script targets ACK. Mainline build support is still pending.
