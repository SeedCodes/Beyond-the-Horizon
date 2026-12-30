
"""Search COSMIC settings using known native subcommands."""

PAGES = {
    "appearance": "Appearance Theme Colors Fonts",
    "wallpaper": "Wallpaper Background",
    "bluetooth": "Bluetooth Devices",
    "wireless": "WiFi Wireless Internet",
    "wired": "Ethernet Wired Network",
    "network": "Network Internet",
    "vpn": "VPN",
    "sound": "Sound Audio Volume Microphone",
    "power": "Power Battery Energy",
    "displays": "Displays Monitor Resolution",
    "keyboard": "Keyboard Shortcuts",
    "mouse": "Mouse Pointer",
    "touchpad": "Touchpad Gestures",
    "dock": "Dock",
    "panel": "Panel Taskbar",
    "workspaces": "Workspaces",
    "window-management": "Window Management Tiling",
    "date-time": "Date Time Clock",
    "region-language": "Region Language",
    "accessibility": "Accessibility",
    "users": "Users Accounts",
    "default-apps": "Default Applications",
    "startup-apps": "Startup Applications",
    "os-updates": "System Updates",
    "about": "System Information About Computer",
}

def search_settings(query):
    tokens = query.casefold().split()
    if not tokens:
        return []

    results = []

    for command, keywords in PAGES.items():
        if all(t in keywords.casefold() for t in tokens):
            results.append({
                "name": command.replace("-", " ").title(),
                "comment": "COSMIC System Settings",
                "command": command,
                "icon_name": "preferences-system",
                "id": "horizon-settings-" + command,
            })

    return results
