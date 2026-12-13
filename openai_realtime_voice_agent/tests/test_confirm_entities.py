"""confirm_entities: a call that could start a guarded entity needs a spoken yes."""
import unittest

from app.action_gate import ActionGate, EntityDirectory

STATES = [
    {"entity_id": "cover.garage", "attributes": {"friendly_name": "Big Garage Door", "device_class": "garage"}},
    {"entity_id": "climate.flame", "attributes": {"friendly_name": "Lounge Fireplace Flame"}},
    {"entity_id": "switch.ember", "attributes": {"friendly_name": "Ember Bed"}},
    {"entity_id": "zone.garage", "attributes": {"friendly_name": "Garage"}},
    {"entity_id": "light.spots", "attributes": {"friendly_name": "Study Spots"}},
]
AREAS = {"Garage": ["cover.garage", "light.garage"], "Lounge": ["climate.flame", "switch.ember", "light.lounge"],
         "Study": ["light.spots"]}
GUARDED = ("cover.garage=garage door|garage", "climate.flame=fireplace", "switch.ember=ember bed")


async def states():
    return STATES


async def area(name, domain):
    return [e for e in AREAS.get(name, []) if e.startswith(domain + ".")]


async def broken(*_):
    raise OSError("down")


def gate(fetch=states, areas=area):
    return ActionGate(directory=EntityDirectory(fetch, areas), confirm_entities=GUARDED)


class TestConfirmEntities(unittest.IsolatedAsyncioTestCase):
    async def held(self, args, intent="HassTurnOn", **kw):
        return (await gate(**kw).check(intent, args)).requires_confirmation

    async def test_every_way_to_reach_a_guarded_entity_asks(self):
        for args in ({"name": "garage door"}, {"name": "the Garage Door", "domain": ["cover"]}, {"name": "garage"},
                     {"area": "Garage"}, {"area": "Lounge"}, {"area": "Lounge", "domain": "switch"},
                     {"area": "car hole"}, {"floor": "first"}, {}, {"name": "big door"}, {"name": "fireplace"},
                     {"name": "Lounge Fireplace Flame"}, {"name": "ember bed"}, {"area": ["Study", "Garage"]}):
            self.assertTrue(await self.held(args), args)
        self.assertTrue(await self.held({"name": "fireplace"}, "HassClimateSetTemperature"))
        self.assertTrue(await self.held({"name": "garage door"}, "intent__HassTurnOn"))

    async def test_ordinary_calls_and_closing_do_not_ask(self):
        for args in ({"name": "Study Spots"}, {"area": "Study"}, {"area": "Study", "domain": ["light"]},
                     {"area": "Garage", "domain": ["light"]}, {"area": "car hole", "domain": "light"}):
            self.assertFalse(await self.held(args), args)
        self.assertFalse(await self.held({"name": "garage door"}, "HassTurnOff"))
        self.assertFalse(await self.held({"name": "garage door", "position": 0}, "HassSetPosition"))

    async def test_asks_when_home_assistant_cannot_be_read(self):
        self.assertTrue(await self.held({"name": "Study Spots"}, fetch=broken))
        self.assertTrue(await self.held({"area": "Study"}, areas=broken))

    async def test_a_bad_entity_id_is_refused_at_startup(self):
        with self.assertRaises(ValueError):
            ActionGate(confirm_entities=["garage door"])


if __name__ == "__main__":
    unittest.main()
