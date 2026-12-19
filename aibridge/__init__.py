"""AIBridge — Android/KMP/Flutter Dev Studio & 4-Edition Device Bridge."""
from ._common import VERSION as __version__, resolve_data_file

__all__ = ["AIBridgeClient", "__version__", "resolve_data_file"]


def __getattr__(name: str):
    if name == "AIBridgeClient":
        try:
            from .host.aibridge_client import AIBridgeClient
        except ImportError:
            from host.aibridge_client import AIBridgeClient
        return AIBridgeClient
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
