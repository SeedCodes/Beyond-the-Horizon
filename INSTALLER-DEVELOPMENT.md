# Beyond the Horizon installer

## Development commands

- `./bth dry-run`: Preview planned file installation.
- `./bth status`: Inspect managed installation state.
- `./bth dependencies`: Check required system packages.
- `./bth --help`: Display available commands.

## Implemented components

- Portable Horizon runtime planning.
- Native COSMIC shortcut and dock integration.
- Dock favorites filtering.
- Application visibility planning.
- Combined file installation planning.
- Existing transactional file backup and restoration.
- Existing journal-backed asset installation and removal.

## Safety status

Live installation, uninstallation and recovery commands
remain disabled pending coordinated transaction validation.

Automated installation tests use temporary directories.

Existing historical desktop backups are not migrated
or deleted.

## Remaining requirements

- Coordinated file-and-asset operation recovery.
- Horizon settings path and runtime launch validation.
- Complete XDG application directory precedence.
- Existing Colloid compatibility policy.
- Orphaned asset workspace handling.
- Dependency installation workflow.
- Real clean-system COSMIC validation.
- Wallpaper redistribution permission.
- Exact Lucide dataset provenance.
- Final release documentation and licensing review.

Phase 08 remains in progress.
