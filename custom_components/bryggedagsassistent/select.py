from homeassistant.components.select import SelectEntity

from .entity import BrewEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(hass, async_add_entities, "select", BrewSelect)


class BrewSelect(BrewEntity, SelectEntity):
    async def async_select_option(self, option):
        await self.apply(option)
