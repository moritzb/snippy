"""Mit dem System starten: is_enabled() und set_enabled(on), je nach Betriebssystem."""

import sys

if sys.platform == "darwin":
    from .autostart_mac import is_enabled, set_enabled
else:
    from .autostart_win import is_enabled, set_enabled

__all__ = ["is_enabled", "set_enabled"]
