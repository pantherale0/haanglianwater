"""Home Assistant statistics migration for Anglian Water integration."""

from __future__ import annotations
from typing import cast
import logging
from datetime import timedelta, datetime

from homeassistant.core import HomeAssistant
from homeassistant.const import UnitOfVolume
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
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .const import DOMAIN, CONF_ACCOUNT_NUMBER
from .coordinator import AnglianWaterUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

async def migrate_statistics(hass: HomeAssistant, entity_id: str, meter_serial: str, coordinator: AnglianWaterUpdateCoordinator, migrate_legacy: bool = False):
    """Migrate statistics from internal to external."""
    start = datetime.now() - timedelta(days=365*10)
    end = datetime.now()
    account_number = coordinator.config_entry.data[CONF_ACCOUNT_NUMBER]
    id_prefix = (
        f"{account_number}_{meter_serial}"
    )
    name_prefix = (
        f"Anglian Water {account_number} "
        f"{meter_serial}"
    )
    stat_id = f"{DOMAIN}:{id_prefix}_usage".lower()
    metadata = StatisticMetaData(
        mean_type=StatisticMeanType.NONE,
        has_sum=True,
        name=f"{name_prefix} Usage",
        source=DOMAIN,
        statistic_id=stat_id,
        unit_class=VolumeConverter.UNIT_CLASS,
        unit_of_measurement=UnitOfVolume.CUBIC_METERS
    )
    # stats = await get_instance(hass).async_add_executor_job(
    #     statistics_during_period,
    #     hass,
    #     start,
    #     end,
    #     {
    #         entity_id
    #     },
    #     "hour",
    #     None,
    #     {"sum", "state"}
    # )
    migration_stats = []
    # validate all deprecated stats
    # if entity_id in stats:
    #     previous_state = None
    #     for stat in stats[entity_id]:
    #         if not previous_state:
    #             previous_state = cast(float, stat["state"])
    #             continue
    #         new_state = cast(float, stat["state"]) - previous_state
    #         start = dt_util.utc_from_timestamp(stat["start"])
    #         if start.minute != 0 or start.second != 0:
    #             _LOGGER.debug("Deprecated statistic %s is invalid.", stat)
    #             start = start.replace(minute=0, second=0)
    #             stat["start"] = dt_util.as_timestamp(start)
    #             _LOGGER.debug("Fixed stat %s", stat)
    #         migration_stats.append({
    #             "start": stat["start"],
    #             "end": stat["end"],
    #             "state": new_state,
    #             "sum": stat["state"]
    #         })
    #         previous_state = cast(float, stat["state"])

    # Now test for legacy stats (CONFIG ENTRY VERSION < 2)
    legacy_stat_id = f"{DOMAIN}:anglian_water_previous_consumption".lower()
    legacy_stats = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        start,
        end,
        {
            legacy_stat_id
        },
        "hour",
        None,
        {"sum", "state"}
    )
    if legacy_stats and legacy_stat_id in legacy_stats and migrate_legacy:
        # Update all legacy stats and fix consumption
        for stat in legacy_stats[legacy_stat_id]:
            stat["state"] = max(0, cast(float, stat["state"]) / 1000)
            start = dt_util.utc_from_timestamp(stat["start"])
            if start.minute != 0 or start.second != 0:
                _LOGGER.debug("Legacy statistic %s is invalid.", stat)
                start = start.replace(minute=0, second=0)
                stat["start"] = dt_util.as_timestamp(start)
                _LOGGER.debug("Fixed stat %s", stat)
        migration_stats.extend(legacy_stats[legacy_stat_id])
    if len(migration_stats) > 0:
        # Scan all stats and validate they start at the top of the hour
        async_add_external_statistics(
            hass,
            metadata=metadata,
            statistics=[
                StatisticData(
                    start=dt_util.utc_from_timestamp(stat["start"]),
                    end=dt_util.utc_from_timestamp(stat["end"]),
                    state=cast(float, stat["state"]),
                    sum=cast(float, stat["sum"])
                ) for stat in migration_stats
            ]
        )
        # get_instance(hass).async_clear_statistics(
        #     [entity_id]
        # )
        if migrate_legacy:
            get_instance(hass).async_clear_statistics(
                [legacy_stat_id]
            )
        _LOGGER.info(
            "Migrated %d statistics for entity %s",
            len(migration_stats),
            entity_id
        )
        # hass.config_entries.async_update_entry(
        #     coordinator.config_entry,
        #     data={
        #         **coordinator.config_entry.data,
        #         "migrated_statistics": True
        #     }
        # )
