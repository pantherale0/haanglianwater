from __future__ import annotations
from typing import cast
import voluptuous as vol

from homeassistant import data_entry_flow
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er, issue_registry as ir
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SelectOptionDict
)

from .const import DOMAIN

from .coordinator import AnglianWaterConfigEntry
from .migrations import migrate_statistics

class LegacyStatisticsFoundRepairFlow(RepairsFlow):
    """Handler to migrate legacy statistics."""

    def __init__(self, entry: AnglianWaterConfigEntry) -> None:
        """Create flow."""
        self.entry = entry

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> data_entry_flow.FlowResult:
        """Handle the first step of a fix flow."""
        return await (self.async_step_confirm())

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> data_entry_flow.FlowResult:
        """Handle the confirm step of a fix flow."""
        if user_input is not None:
            entities = er.async_entries_for_device(
                er.async_get(self.hass),
                device_id=user_input["device_id"]
            )
            device = dr.async_get(self.hass).async_get(user_input["device_id"])
            if len(entities) == 0:
                return self.async_abort(reason="no_entities_found")
            for entity in entities:
                if entity.unique_id == f"{self.entry.entry_id}_anglian_water_latest_reading":
                    await migrate_statistics(
                        self.hass,
                        entity.entity_id,
                        device.serial_number,
                        self.entry.runtime_data,
                        migrate_legacy=True
                    )
            ir.async_delete_issue(
                self.hass,
                DOMAIN,
                "legacy_statistics_found"
            )
            return self.async_abort(reason="done")

        # Get the devices from the config entry.
        devices = dr.async_entries_for_config_entry(
            dr.async_get(self.hass), self.entry.entry_id
        )
        if len(devices) == 0:
            return self.async_abort(reason="no_devices_found")

        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({
            vol.Required("device_id"): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=device.id, label=device.name)
                        for device in devices
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                    multiple=False
                )
            )
        }
        ))


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create flow."""
    entry = None
    if data and (entry_id := data.get("entry_id")):
        entry_id = cast(str, entry_id)
        entry = hass.config_entries.async_get_entry(entry_id)
    if issue_id == "legacy_statistics_found":
        return LegacyStatisticsFoundRepairFlow(entry)
