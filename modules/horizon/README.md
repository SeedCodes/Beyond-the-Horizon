# Horizon

Custom application drawer for Beyond the Horizon.

Based on LinxPad by Andrianos Papamarkou.
Licensed under GPL-3.0-or-later.

## Features

- Custom desktop interface
- Adaptive application icons
- Manual application ordering
- Cross-page drag and drop
- Application folders
- Automatic empty-page removal
- Application and system settings search
- XDG application visibility support
- Native COSMIC dock integration
- Super+A keyboard integration

## Launch

./modules/horizon/launch.sh

## Apply COSMIC integration

python3 modules/horizon/integrate.py

## Restore original integration

python3 modules/horizon/restore.py

Log out and back in after applying or restoring integration.

## Validation

- Python syntax: PASS
- Clean integration: PASS
- Repeated integration: PASS
- Original absence restoration: PASS
- Existing configuration restoration: PASS
- Native dock and keyboard integration: manually verified
- Empty-page removal: manually verified

## Known limitations

- Qt layer-shell integration warning
- Watchdog shutdown exception on repeated interruption
- Integration writes are not transactional
- Rollback may overwrite subsequent manual changes
- Moving the project requires reapplying integration
- Clean-system deployment not yet tested

## Privacy

Personal application arrangements and runtime data
must not be included in the distributed project.

## Live application synchronization

- Thread-safe Qt signal bridge for filesystem events.
- Automatic follow-up scans for missing applications.
- Three-scan absence confirmation.
- Scanner exceptions no longer emit empty results.
- Live application discovery and removal manually verified.
- No launcher restart required.
