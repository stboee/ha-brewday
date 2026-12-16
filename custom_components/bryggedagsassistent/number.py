from homeassistant.components.number import NumberEntity, NumberMode

from .entity import BrewEntity, add


async def async_setup_entry(hass, entry, async_add_entities):
    add(hass, async_add_entities, "number", BrewNumber)


class BrewNumber(BrewEntity, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_native_step = 1

    def __init__(self, controller, key, spec):
        super().__init__(controller, key, spec)
        self._attr_native_min_value = spec["min_value"]
        self._attr_native_max_value = spec["max_value"]
        self._attr_native_unit_of_measurement = spec.get("unit_of_measurement")
        if not spec["min_value"] <= self._attr_native_value <= spec["max_value"]:
            self._attr_native_value = max(0, spec["min_value"])

    async def async_set_native_value(self, value):
        await self.apply(value)
