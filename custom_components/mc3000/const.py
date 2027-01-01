"""Constants for the SkyRC MC3000 integration."""

DOMAIN = "mc3000"

CONF_NOTIFY = "notify_entities"

CHANNELS = (1, 2, 3, 4)
# Entity ids of the ESPHome device start with this (its name is skyrc-mc3000)
ESP = "skyrc_mc3000"

PROGRAMS = (
    "kwaliteit",
    "capaciteit",
    "laden",
    "ontladen",
    "opslag",
    "cyclus",
    "refresh",
    "ir",
)
