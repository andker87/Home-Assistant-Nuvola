from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity

from .entity import NuvolaEntity
from .sensor import today_iso


class NuvolaHomeworkBinarySensor(NuvolaEntity, BinarySensorEntity):
    _attr_name = "Compiti presenti oggi"
    _attr_icon = "mdi:book-open-page-variant"
    _unrecorded_attributes = frozenset({"compiti"})

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "homework_today")

    def _today(self) -> list[dict]:
        today = today_iso()
        return [x for x in self.coordinator.data.get("homework", []) if x["data"] == today]

    @property
    def is_on(self) -> bool:
        return bool(self._today())

    @property
    def extra_state_attributes(self):
        return {"compiti": self._today()}


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities(
        NuvolaHomeworkBinarySensor(coordinator)
        for coordinator in entry.runtime_data.coordinators.values()
    )
