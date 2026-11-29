"""Immutable lifecycle controls; only the SimulationEngine owns their timing."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

from .models import DeviceConfig
from .validation import _text, _time, validate_device_configs


class DeviceEventAction(Enum):
    """Supported explicit lifecycle transitions, not event priority classes."""

    DEVICE_FAIL = "DEVICE_FAIL"
    DEVICE_RECOVER = "DEVICE_RECOVER"


@dataclass(frozen=True, kw_only=True)
class DeviceLifecycleEvent:
    """Absolute-time instruction, ordered by time, target ID, then insertion.

    Equal-time controls for one device retain configuration order. Completion
    callbacks use owner PID (device ID for endpoint travel), so failures have no
    implicit priority over completions. Invalid state transitions fail the run.
    """

    timestamp: float
    action: DeviceEventAction
    device_id: str
    reason: str | None = None


def validate_device_events(
    events: Sequence[DeviceLifecycleEvent], configs: Mapping[str, DeviceConfig],
) -> tuple[DeviceLifecycleEvent, ...]:
    """Validate and detach controls before engine reset or runtime mutation."""
    registry = validate_device_configs(list(configs.values()))
    if not isinstance(events, (list, tuple)):
        raise ValueError("device_events must be a list or tuple")
    for event in events:
        if not isinstance(event, DeviceLifecycleEvent):
            raise ValueError("device_events must contain DeviceLifecycleEvent")
        _time(event.timestamp, "Device event timestamp")
        _text(event.device_id, "Device event device_id")
        if event.device_id not in registry:
            raise ValueError(f"Unknown Device event device_id: {event.device_id}")
        if not isinstance(event.action, DeviceEventAction):
            raise ValueError("Device event action must be DeviceEventAction")
        if event.action == DeviceEventAction.DEVICE_FAIL:
            _text(event.reason, "Device failure reason")
        elif event.reason is not None:
            raise ValueError("DEVICE_RECOVER prohibits a reason")
    return tuple(events)
