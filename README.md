# Beyond the Horizon

A customized, modular COSMIC desktop experience.

Beyond the Horizon combines a cohesive visual identity,
a customized application launcher called Horizon,
native COSMIC integration, and a reversible installer.

## Features

- Custom COSMIC appearance
- Nord-inspired icons and Bibata cursors
- Customized panel, dock and workspaces
- Horizon application launcher
- Zsh and Starship terminal configuration
- Application visibility management
- Automatic dependency acquisition with approval
- Configuration backup and restoration
- Interrupted installation recovery

## Requirements

- Pop!_OS with COSMIC desktop
- Python 3
- Internet access for initial asset acquisition
- A normal user account with sudo access for dependencies

## Installation

This is an experimental release.
Back up important configuration before proceeding.

Preview the installation:

    ./bth dry-run

Check dependencies:

    ./bth dependencies

Install:

    ./bth install

Log out and log back in after installation.

Optional personalized terminal identity:

    ./bth install --identity YOUR_NAME

## Uninstallation

    ./bth uninstall

The installer restores previously captured managed files
and removes assets owned by the installer.

System packages installed as dependencies are retained.

## Recovery

    ./bth status
    ./bth recover

Do not manually delete transaction journals.

## Verification

- 148 automated tests passed.
- 306-file isolated installation passed.
- Reinstallation passed.
- Uninstallation and original-file restoration passed.
- Real upstream asset acquisition passed.
- All bundled asset checksums passed.

## Known limitations

- Fresh-system graphical activation is not yet verified.
- Sudden power-loss recovery is not guaranteed.
- Existing damaged or incompatible icon themes may block
  installation rather than being overwritten.
- Unmanaged assets are preserved.
- Terminal login-shell selection is not changed automatically.
- Exact Lucide dataset revision remains unresolved.
- Backup restoration covers managed file contents and modes,
  not all filesystem metadata.
- Close applications before applying or restoring configuration.

## Credits

Horizon is derived from LinXPad by Andrianos Papamarkou.

Third-party projects include Colloid, Bibata, Lucide,
Simple Icons, Starship and COSMIC.

See dependencies/sources.toml and licenses/ for provenance
and third-party licensing information.

The bundled wallpaper was generated using ChatGPT for
this project, as confirmed by the project creator.
