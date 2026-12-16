"""Shared bindings. Service calls are serialized and never write to Node-RED."""
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers.entity import Entity

from .contracts import DOMAIN


def add(hass, async_add_entities, kind, cls):
    controller = hass.data[DOMAIN]["controller"]
    async_add_entities(cls(controller, key, spec) for key, spec in controller.brew.spec.items()
                       if spec["platform"] == kind)


class BrewEntity(Entity):
    _attr_should_poll = False

    def __init__(self, controller, key, spec):
        self.controller, self.key, self.kind = controller, key, spec["platform"]
        self._attr_unique_id = DOMAIN + "_" + key
        self.entity_id = self.kind + "." + self._attr_unique_id
        self._attr_name, self._attr_icon = spec["name"], spec.get("icon")
        self.last = None
        self.update_snapshot(controller.snapshot)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.controller.entities[self.key] = self

    async def async_will_remove_from_hass(self):
        self.controller.entities.pop(self.key, None)
        await super().async_will_remove_from_hass()

    def update_snapshot(self, snapshot):
        values, attrs, options = snapshot
        new = values[self.key], attrs.get(self.key), options.get(self.key)
        if self.last == new or self.kind == "button":
            return False
        self.last = new
        self._attr_extra_state_attributes = new[1]
        if self.kind == "select":
            self._attr_current_option, self._attr_options = new[0], new[2]
        else:
            self._attr_native_value = new[0]
        return True

    async def apply(self, value=None):
        user_id = self._context.user_id if self._context else None
        user = await self.hass.auth.async_get_user(user_id) if user_id else None
        if not user or not user.is_admin:
            raise Unauthorized
        await self.controller.apply(self.key, value)
