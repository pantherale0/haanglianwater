"""AnglianWaterEntity class."""

from __future__ import annotations
from typing import cast
import logging
from datetime import timedelta, datetime

from homeassistant.const import MATCH_ALL
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import (
    statistics_during_period,
)
from pyanglianwater import SmartMeter

from .const import DOMAIN, NAME
from .coordinator import AnglianWaterUpdateCoordinator
from .migrations import migrate_statistics

_LOGGER = logging.getLogger(__name__)

class AnglianWaterEntity(CoordinatorEntity[AnglianWaterUpdateCoordinator]):
    """AnglianWaterEntity class."""

    _unrecorded_attributes = frozenset({MATCH_ALL})

    def __init__(
        self,
        coordinator: AnglianWaterUpdateCoordinator,
        entity: str,
        meter: SmartMeter
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self.meter = meter
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{entity}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
            name=meter.serial_number,
            manufacturer=NAME,
            serial_number=meter.serial_number
        )

    async def async_added_to_hass(self):
        """Functions to run once added to HASS."""
        self.coordinator.api.register_callback(self.schedule_update_ha_state)
        await self._maybe_migrate_statistics()
        return await super().async_added_to_hass()

    async def _maybe_migrate_statistics(self):
        """Migrate statistics from internal to external."""
        if "migrated_statistics" in self.coordinator.config_entry.data:
            return
        start = datetime.now() - timedelta(days=365*10)
        end = datetime.now()
        legacy_stat_id = f"{DOMAIN}:anglian_water_previous_consumption".lower()
        legacy_stats = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            start,
            end,
            {
                legacy_stat_id
            },
            "hour",
            None,
            {"sum", "state"}
        )
        if legacy_stats and legacy_stat_id in legacy_stats:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                "legacy_statistics_found",
                is_fixable=True,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="legacy_statistics_found",
                translation_placeholders={
                    "entity": self.entity_id,
                    "statistic_id": legacy_stat_id,
                    "stats_count": len(legacy_stats[legacy_stat_id])
                },
                data={
                    "entry_id": self.coordinator.config_entry.entry_id
                }
            )
            return
        await migrate_statistics(
            self.hass,
            self.entity_id,
            self.meter.serial_number,
            self.coordinator,
            migrate_legacy=False
        )
