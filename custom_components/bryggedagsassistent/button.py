from homeassistant.components.button import ButtonEntity

from .entity import BrewEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(hass, async_add_entities, "button", BrewButton)


class BrewButton(BrewEntity, ButtonEntity):
    async def async_press(self):
        await self.apply()
