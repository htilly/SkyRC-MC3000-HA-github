"""Notifications to the phones chosen in the integration."""

from __future__ import annotations

import logging

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import CONF_NOTIFY, DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_notify(hass: HomeAssistant, title: str, message: str) -> None:
    """Notify the chosen phones, or Home Assistant itself if none gets it."""
    chosen: list[str] = []
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        chosen += entry.options.get(CONF_NOTIFY, [])
    sent = False
    # One call per phone: one that fails must not stop the others.
    for entity_id in chosen:
        if hass.states.get(entity_id) is None:
            _LOGGER.warning("Notification target %s does not exist", entity_id)
            continue
        try:
            await hass.services.async_call(
                "notify",
                "send_message",
                {"entity_id": entity_id, "title": title, "message": message},
                blocking=True,
            )
            sent = True
        except HomeAssistantError as err:
            _LOGGER.warning("Notification to %s failed: %s", entity_id, err)
    if not sent:
        persistent_notification.async_create(hass, message, title)
