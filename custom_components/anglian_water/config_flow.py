"""Adds config flow for Blueprint."""

from __future__ import annotations

import voluptuous as vol
from aiohttp import CookieJar
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, CONF_ACCESS_TOKEN
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from pyanglianwater.auth import MSOB2CAuth
from pyanglianwater.exceptions import (
    ServiceUnavailableError,
    SelfAssertedError,
)


from .const import (
    DOMAIN,
    LOGGER,
    CONF_ACCOUNT_NUMBER
)


class AnglianWaterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Blueprint."""

    VERSION = 1
    _user_input: dict = {}

    async def async_step_reauth(self, entry_data):
        """Handle configuration by re-auth."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict | None = None):
        """Handle re-auth confirm."""
        _errors = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            auth = MSOB2CAuth(
                username=user_input[CONF_USERNAME],
                password=user_input[CONF_PASSWORD],
                session=async_create_clientsession(
                    self.hass,
                    cookie_jar=CookieJar(quote_cookie=False)
                ),
            )
            try:
                await auth.send_login_request()
            except SelfAssertedError:
                _errors["base"] = "auth"
            except ServiceUnavailableError:
                _errors["base"] = "maintenance"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data={
                        **reauth_entry.data,
                        CONF_USERNAME: user_input[CONF_USERNAME],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                        CONF_ACCESS_TOKEN: auth.refresh_token
                    }
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USERNAME,
                        default=(reauth_entry.data or {}).get(CONF_USERNAME, ""),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.TEXT
                        ),
                    ),
                    vol.Required(
                        CONF_PASSWORD,
                        default=reauth_entry.data.get(CONF_PASSWORD, ""),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        ),
                    )
                }),
                errors=_errors
            )

    async def async_step_user(
        self,
        user_input: dict | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle a flow initialized by the user."""
        _errors = {}
        if user_input is not None:
            try:
                auth = MSOB2CAuth(
                    username=user_input[CONF_USERNAME],
                    password=user_input[CONF_PASSWORD],
                    session=async_create_clientsession(
                        self.hass,
                        cookie_jar=CookieJar(quote_cookie=False)
                    ),
                )
                await auth.send_login_request()
                user_input[CONF_ACCESS_TOKEN] = auth.refresh_token
            except SelfAssertedError as exception:
                LOGGER.warning(exception)
                _errors["base"] = "auth"
            except ServiceUnavailableError:
                LOGGER.warning(
                    "Anglian Water app service is unavailable. Check the app for more information."
                )
                _errors["base"] = "maintenance"
            else:
                self._user_input = user_input
                return self.async_create_entry(
                    title=user_input[CONF_USERNAME],
                    data=user_input,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USERNAME,
                        default=(user_input or {}).get(CONF_USERNAME, ""),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.TEXT
                        ),
                    ),
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        ),
                    ),
                    vol.Required(
                        CONF_ACCOUNT_NUMBER,
                    ): selector.TextSelector()
                }
            ),
            errors=_errors,
        )
