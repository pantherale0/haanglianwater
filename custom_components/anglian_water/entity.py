"""AnglianWaterEntity class."""

from __future__ import annotations
import logging
from datetime import timedelta, datetime

from homeassistant.const import MATCH_ALL
from homeassistant.const import UnitOfVolume
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
    statistics_during_period,
)
from homeassistant.util.unit_conversion import VolumeConverter
from pyanglianwater import SmartMeter

from .const import DOMAIN, NAME, CONF_ACCOUNT_NUMBER
from .coordinator import AnglianWaterUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

class AnglianWaterEntity(CoordinatorEntity):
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
        await self.migrate_statistics()
        return await super().async_added_to_hass()

    async def migrate_statistics(self):
        """Migrate statistics from internal to external."""
        start = datetime.now() - timedelta(days=365*10)
        end = datetime.now().timestamp()
        account_number = self.coordinator.config_entry.data[CONF_ACCOUNT_NUMBER]
        try:
            if self.entity_description.key == "anglian_water_latest_consumption":
                id_prefix = (
                    f"{account_number}_{self.meter.serial_number}"
                )
                name_prefix = (
                    f"Anglian Water {account_number} "
                    f"{self.meter.serial_number}"
                )
                stat_id = f"{DOMAIN}:{id_prefix}_usage".lower()
                stats = await get_instance(self.hass).async_add_executor_job(
                    statistics_during_period,
                    self.hass,
                    start,
                    end,
                    {
                        self.entity_id
                    },
                    "hour",
                    None,
                    {"sum", "state"}
                )
                metadata = StatisticMetaData(
                    mean_type=StatisticMeanType.NONE,
                    has_sum=True,
                    name=f"{name_prefix} Usage",
                    source=DOMAIN,
                    statistic_id=stat_id,
                    unit_class=VolumeConverter.UNIT_CLASS,
                    unit_of_measurement=UnitOfVolume.LITERS
                )
            else:
                return None
            if len(stats) > 0:
                async_add_external_statistics(
                    self.hass,
                    metadata=metadata,
                    statistics=[
                        StatisticData(
                            start=stat["start"],
                            end=stat["end"],
                            state=stat["state"],
                            sum=stat["sum"]
                        ) for stat in stats[self.entity_id]
                    ]
                )
        except Exception as exception:
            _LOGGER.error("Stats migration failed: %s", exception)
            return False
