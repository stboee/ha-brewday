from homeassistant.components.sensor import SensorEntity

from .entity import BrewEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(hass, async_add_entities, "sensor", BrewSensor)


class BrewSensor(BrewEntity, SensorEntity):
    pass
