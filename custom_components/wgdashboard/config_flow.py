"""Config flow for the WGDashboard integration."""

from collections.abc import Mapping
from typing import Any

from aiowgdashboard import (
    WGDashboardAuthenticationError,
    WGDashboardConnectionError,
    WGDashboardError,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio
from yarl import URL

from . import create_client
from .const import CONF_ADVANCED_SETTINGS, DOMAIN, LOGGER

ADVANCED_SETTINGS_SECTION = section(
    probatio.Schema({probatio.Required(CONF_VERIFY_SSL, default=True): bool}),
    {"collapsed": True},
)

URL_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
API_KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_SELECTOR,
        probatio.Required(CONF_API_KEY): API_KEY_SELECTOR,
        probatio.Required(CONF_ADVANCED_SETTINGS): ADVANCED_SETTINGS_SECTION,
    }
)

STEP_RECONFIGURE_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_SELECTOR,
        probatio.Required(CONF_ADVANCED_SETTINGS): ADVANCED_SETTINGS_SECTION,
    }
)

STEP_REAUTH_DATA_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_API_KEY): API_KEY_SELECTOR}
)


class WGDashboardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for WGDashboard."""

    async def _async_validate(self, data: Mapping[str, Any]) -> dict[str, str]:
        """Check that WGDashboard is reachable and accepts the API key."""
        client = create_client(self.hass, data)
        try:
            # The version endpoint needs no login, so also fetch a
            # protected endpoint.
            await client.get_version()
            await client.get_configurations()
        except WGDashboardAuthenticationError:
            return {"base": "invalid_auth"}
        except WGDashboardConnectionError:
            return {"base": "cannot_connect"}
        except WGDashboardError:
            LOGGER.exception("Unexpected error")
            return {"base": "unknown"}
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_URL: user_input[CONF_URL],
                CONF_API_KEY: user_input[CONF_API_KEY],
                CONF_VERIFY_SSL: user_input[CONF_ADVANCED_SETTINGS][CONF_VERIFY_SSL],
            }
            # WGDashboard has no unique ID, so the URL identifies it.
            self._async_abort_entries_match({CONF_URL: data[CONF_URL]})
            if not (errors := await self._async_validate(data)):
                return self.async_create_entry(
                    title=URL(data[CONF_URL]).host or data[CONF_URL], data=data
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a rejected API key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API key."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            errors = await self._async_validate({**reauth_entry.data, **user_input})
            if not errors:
                return self.async_update_reload_and_abort(
                    reauth_entry, data_updates=user_input
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            description_placeholders={"name": reauth_entry.title},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the URL of WGDashboard."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()
        if user_input is not None:
            data_updates = {
                CONF_URL: user_input[CONF_URL],
                CONF_VERIFY_SSL: user_input[CONF_ADVANCED_SETTINGS][CONF_VERIFY_SSL],
            }
            if data_updates[CONF_URL] != reconfigure_entry.data[CONF_URL]:
                self._async_abort_entries_match({CONF_URL: data_updates[CONF_URL]})
            errors = await self._async_validate(
                {**reconfigure_entry.data, **data_updates}
            )
            if not errors:
                return self.async_update_reload_and_abort(
                    reconfigure_entry, data_updates=data_updates
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_RECONFIGURE_DATA_SCHEMA,
                user_input
                or {
                    CONF_URL: reconfigure_entry.data[CONF_URL],
                    CONF_ADVANCED_SETTINGS: {
                        CONF_VERIFY_SSL: reconfigure_entry.data[CONF_VERIFY_SSL]
                    },
                },
            ),
            description_placeholders={"name": reconfigure_entry.title},
            errors=errors,
        )
