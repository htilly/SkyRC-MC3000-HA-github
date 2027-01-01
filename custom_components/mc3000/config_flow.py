"""Setup and options dialog: which phones get the test notifications."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

from .const import CONF_NOTIFY, DOMAIN

SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_NOTIFY): EntitySelector(
            EntitySelectorConfig(domain="notify", multiple=True)
        )
    }
)


class Mc3000ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add the integration."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose phones and create the entry."""
        if user_input is not None:
            return self.async_create_entry(
                title="SkyRC MC3000", data={}, options=user_input
            )
        return self.async_show_form(step_id="user", data_schema=SCHEMA)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options dialog."""
        return Mc3000OptionsFlow()


class Mc3000OptionsFlow(OptionsFlow):
    """Change the chosen phones."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show or save the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                SCHEMA, self.config_entry.options
            ),
        )
