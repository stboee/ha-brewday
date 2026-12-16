from homeassistant.components.text import TextEntity, TextMode

from .entity import BrewEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(hass, async_add_entities, "text", BrewText)


class BrewText(BrewEntity, TextEntity):
    _attr_mode = TextMode.TEXT
    _attr_native_min = 0

    def __init__(self, controller, key, spec):
        super().__init__(controller, key, spec)
        self._attr_native_max = spec["max_length"]

    async def async_set_value(self, value):
        await self.apply(value)
