from .adapters import AdapterInfo, discover_adapters
from .health import HealthResult, check_adapter_health, check_many
from .privilege import app_executable, is_admin, relaunch_as_admin
from .routes import MetricSnapshot, apply_primary, capture_metrics, restore_metrics

__all__ = [
    "AdapterInfo",
    "HealthResult",
    "MetricSnapshot",
    "apply_primary",
    "capture_metrics",
    "check_adapter_health",
    "check_many",
    "app_executable",
    "discover_adapters",
    "is_admin",
    "relaunch_as_admin",
    "restore_metrics",
]
