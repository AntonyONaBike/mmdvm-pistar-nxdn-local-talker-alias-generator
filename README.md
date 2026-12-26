# NXDN Talker Alias Generator for Pi-Star (MMDVMHost)

Shows the callsign of network stations on NXDN radios by generating the Talker Alias locally.

This patch exists because the original NXDN implementation in the MMDVM project does not support Talker Alias at all. With this modification, Pi-Star generates and transmits the Talker Alias on its own, regardless of whether the remote transmitting station sends one or not.

The patched MMDVMHost looks up the source ID in `NXDN.csv` and injects the callsign (up to 7 characters) as an over-the-air alias in the SACCH channel. Voice frames and modem firmware are not touched.

## Features

- **Host-only patch:** no modem firmware changes
- **Local alias generation:** sends Talker Alias even if the remote station does not transmit one
- Alternates alias superframes with normal VCALL to keep late entry
- Kenwood NEXEDGE alias format (`3F 68 82 04`)
- Icom IDAS / ARIB alias format (experimental and unverified, disable with `IC_ENABLED = false`)
- One Python installer: build, backup, automatic rollback, update lock, restore

Radios without alias support should keep showing the ID as before (not tested on all models).

## Tested with

Pi-Star 4.3.10 (Debian Bookworm, aarch64), MMDVMHost `20250925_PS4`, commit `05b10ac`. Other versions may not work. The installer builds the public g4klx source at your binary's commit, which may lack Pi-Star specific changes (`_PS4`).

## Installation

See [INSTALL.md](INSTALL.md).

## Disclaimer

Unofficial modification, not affiliated with Pi-Star, MMDVM, Kenwood or Icom. Use at your own risk.
Based on [MMDVMHost](https://github.com/g4klx/MMDVMHost) by Jonathan Naylor G4KLX (GPL-2.0).
Alias format information comes from open-source NXDN decoders such as DSD-FME.
Feedback and frame captures from other radios are welcome.
