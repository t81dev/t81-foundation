# TernaryOS QEMU tooling

The local wrappers launch and inspect AArch64 guest images. The verifier runs
bounded boot and shell smoke checks. Its scope and result format are documented
in the [verification guide](scripts/VERIFICATION.md).

From the repository root, build an EFI candidate with a configured TernaryOS
CMake build. On macOS, create the raw disk image with the Slice 6 image builder.

```bash
cmake --build build --target t81_ternaryos_qemu_slice6_efi
ternaryos/scripts/build_qemu_slice6_artifact.sh build build/qemu_test_debug
```

The launch, monitor, and automated verification commands below use
`build/qemu_test_debug/qemu_slice6_guest.img` by default.
Set `QEMU_IMG` to select another existing image, including an artifact from
the [AArch64 boot capture workflow](../../.github/workflows/qemu-boot.yml).
Set `BIOS` to select an EDK2 firmware file or `QEMU_BIN` to select the QEMU
executable.

```bash
bash drivers/qemu/scripts/automated_verification.sh
bash drivers/qemu/scripts/launch_production.sh
bash drivers/qemu/scripts/monitor_production.sh
```

The monitor listens on localhost at port 1234 by default. Set `MONITOR_PORT`
to override it. Launch and monitor use QEMU snapshot mode, so guest writes
are temporary.

The [historical boot probe](production_image/README.md) remains in the
repository at its recorded path for the [Phase 3 investigation](../../docs/architecture/diagnostics/phase3/REPORT.md).
For the historical `verify_production.sh` wrapper, set `QEMU_IMG` explicitly.
Earlier development reports are under [docs/](docs/).
