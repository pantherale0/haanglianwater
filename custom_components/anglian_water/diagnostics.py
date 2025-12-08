"""Home Assistant Anglian Water Diagnostics."""

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, CONF_ACCESS_TOKEN
from homeassistant.core import HomeAssistant
from typing import Any
from homeassistant.helpers.device_registry import DeviceEntry

from pyanglianwater.enum import UsagesReadGranularity

from .const import DOMAIN
from .coordinator import AnglianWaterConfigEntry

REDACTED_FIELDS = [
    CONF_USERNAME,
    CONF_PASSWORD,
    CONF_ACCESS_TOKEN,
    "refresh_token",
    "address",
    "formatted_address",
    "business_partner_number",
    "account_number",
    "sub_building_name",
    "house_number",
    "street",
    "city",
    "postcode",
    "move_in_date",
    "payment_type",
    "payment_arrangement_type"
    "meter_serial_number"
]


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    config_entry: AnglianWaterConfigEntry,
) -> dict[str, Any]:
    """Get diagnostics for a config entry."""
    return {
        "config_entry": async_redact_data(config_entry.data, REDACTED_FIELDS),
        "options": async_redact_data(config_entry.options, REDACTED_FIELDS),
        "anglian_water": async_redact_data(config_entry.runtime_data.api.to_dict(), REDACTED_FIELDS),
        "metering_data": async_redact_data(
            await config_entry.runtime_data.api.get_usages(
                interval=UsagesReadGranularity.HOURLY,
                update_cache=False
            ),
            REDACTED_FIELDS
        )
    }


async def async_get_device_diagnostics(
    hass: HomeAssistant,
    config_entry: AnglianWaterConfigEntry,
    device_entry: DeviceEntry,
) -> dict[str, Any]:
    """Get diagnostics for a device entry."""
    meter = config_entry.runtime_data.api.meters.get(device_entry.serial_number)
    if meter is not None:
        meter = meter.to_dict()
    else:
        meter = {}
    return {
        "device_entry": async_redact_data(device_entry.serial_number, REDACTED_FIELDS),
        "config_entry": async_redact_data(device_entry.config_entries, REDACTED_FIELDS),
        "device_id": device_entry.id,
        "serial": device_entry.serial_number,
        "meter": async_redact_data(meter, REDACTED_FIELDS),
    }
