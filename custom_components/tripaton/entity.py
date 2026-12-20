"""Zajednička osnova entiteta: jedan uređaj po vozilu."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import TroskoviCoordinator


class TroskoviEntity(CoordinatorEntity[TroskoviCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TroskoviCoordinator, vehicle_id: str, key: str) -> None:
        super().__init__(coordinator)
        self.vehicle_id = vehicle_id
        self._attr_unique_id = f"{vehicle_id}_{key}"
        v = self.vehicle or {}
        model = " ".join(str(x) for x in (v.get("model"), v.get("model_year")) if x)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, vehicle_id)},
            name=v.get("name") or "Vozilo",
            manufacturer=v.get("make") or None,
            model=model or None,
            serial_number=v.get("registration_plate") or None,
            configuration_url=f"{coordinator.client.url}/#/vehicles/{vehicle_id}",
        )

    @property
    def vehicle(self) -> dict[str, Any] | None:
        return self.coordinator.data["vehicles"].get(self.vehicle_id)

    @property
    def available(self) -> bool:
        return super().available and self.vehicle is not None


class TroskoviAccountEntity(CoordinatorEntity[TroskoviCoordinator]):
    """Podaci računa (izvještaji, obavijesti, loco naknada): jedan uređaj po računu."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TroskoviCoordinator, key: str) -> None:
        super().__init__(coordinator)
        user = coordinator.data.get("user") or {}
        account = f"account_{coordinator.config_entry.unique_id or coordinator.config_entry.entry_id}"
        self._attr_unique_id = f"{account}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, account)},
            name=f"Tripaton {user.get('name') or ''}".strip(),
            manufacturer="Tripaton",
            model="Account",
            configuration_url=f"{coordinator.client.url}/#/account",
        )

    @property
    def user(self) -> dict[str, Any]:
        return self.coordinator.data.get("user") or {}
