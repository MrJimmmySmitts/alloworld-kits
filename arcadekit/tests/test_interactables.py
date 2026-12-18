"""Things to use: chests, levers, plates, locks, links to targets, and reading them from maps."""

from __future__ import annotations

import unittest

from arcadekit.interactables import (
    CHEST,
    LEVER,
    PLATE,
    REACH,
    Device,
    Devices,
    Need,
    device_of,
)
from arcadekit.vector import Vec


def room() -> Devices:
    return Devices.of(
        [
            Device("chest", CHEST, Vec(2, 2), contents={"slime": 8}),
            Device("left", LEVER, Vec(5, 2), links=("gate",)),
            Device("right", LEVER, Vec(8, 2), links=("gate", "trap")),
            Device("plate", PLATE, Vec(5, 6), links=("trap",)),
        ]
    )


class UseTests(unittest.TestCase):
    def test_a_chest_opens_once_and_gives_up_its_contents(self) -> None:
        devices = room()
        used = devices.use("chest")
        assert used is not None
        self.assertEqual((used.on, used.given), (True, {"slime": 8}))
        self.assertTrue(devices["chest"].spent)
        self.assertIsNone(devices.use("chest"), "already open")

    def test_a_lever_flips_each_time(self) -> None:
        devices = room()
        first, second = devices.use("left"), devices.use("left")
        assert first is not None and second is not None
        self.assertEqual((first.on, second.on, first.given), (True, False, {}))

    def test_a_plate_is_on_only_while_weighed(self) -> None:
        devices = room()
        self.assertIsNone(devices.use("plate"), "stood on, not used")
        changed = devices.weigh([(Vec(5.5, 6), 0.3)])
        self.assertEqual([(used.device.name, used.on) for used in changed], [("plate", True)])
        self.assertEqual(devices.weigh([(Vec(5.5, 6), 0.3)]), [], "no change")
        changed = devices.weigh([])
        self.assertEqual([(used.device.name, used.on) for used in changed], [("plate", False)])

    def test_locked_until_unlocked(self) -> None:
        devices = Devices.of(
            [Device("a", CHEST, Vec(), locked=True), Device("b", PLATE, Vec(), locked=True)]
        )
        self.assertIsNone(devices.use("a"))
        self.assertEqual(devices.weigh([(Vec(), 0.3)]), [], "a locked plate stays off")
        devices.unlock(name for name in ("x", "a"))  # (any iterable, even used once)
        self.assertIsNotNone(devices.use("a"))
        devices.unlock()
        self.assertEqual(len(devices.weigh([(Vec(), 0.3)])), 1)


class ReachTests(unittest.TestCase):
    def test_the_near_ones_nearest_first_never_a_spent_chest(self) -> None:
        devices = room()
        self.assertEqual([d.name for d in devices.near(Vec(4.6, 2))], ["left"])
        both = devices.near(Vec(3.6, 2), radius=0.8)
        self.assertEqual([d.name for d in both], ["left", "chest"])
        self.assertEqual(
            [d.name for d in devices.near(Vec(3.5, 2), 0.8, kinds=[CHEST])], ["chest"]
        )
        devices.use("chest")
        self.assertEqual([d.name for d in devices.near(Vec(2, 2))], [], "opened: nothing to use")
        self.assertTrue(devices["left"].within(Vec(5, 2 + REACH)))
        self.assertEqual(len(list(devices)), 4)


class LinkTests(unittest.TestCase):
    def test_a_target_is_powered_by_all_or_any_of_its_links(self) -> None:
        devices = room()
        self.assertEqual([d.name for d in devices.linked("gate")], ["left", "right"])
        self.assertTrue(devices.powered("door"), "nothing linked: powered")
        self.assertFalse(devices.powered("gate"))
        devices.use("left")
        self.assertFalse(devices.powered("gate"), "one of two")
        self.assertTrue(devices.powered("gate", Need.ANY))
        devices.use("right")
        self.assertTrue(devices.powered("gate"))
        self.assertFalse(devices.powered("trap"), "the plate's off")

    def test_names_are_unique(self) -> None:
        with self.assertRaises(ValueError):
            Devices.of([Device("a", LEVER, Vec()), Device("a", CHEST, Vec())])


class MapTests(unittest.TestCase):
    def test_a_device_from_a_placed_thing(self) -> None:
        properties = {
            "links": "gate, trap",
            "contents": "slime=8, keys=1",
            "locked": "true",
            "reach": 1.5,
        }
        device = device_of(CHEST, "loot", Vec(3, 4), properties)
        self.assertEqual(device.links, ("gate", "trap"))
        self.assertEqual(device.contents, {"slime": 8, "keys": 1})
        self.assertEqual((device.locked, device.on, device.reach), (True, False, 1.5))
        lever = device_of(LEVER, "", Vec(3, 4), {"on": True})
        self.assertEqual(
            (lever.name, lever.on, lever.links, lever.reach), ("lever@3,4", True, (), REACH)
        )
        self.assertFalse(device_of(LEVER, "x", Vec(), {"locked": "no"}).locked)

    def test_unreadable_contents_are_refused(self) -> None:
        for words in ("slime", "slime=lots", "=3"):
            with self.subTest(words=words), self.assertRaises(ValueError):
                device_of(CHEST, "c", Vec(), {"contents": words})


if __name__ == "__main__":
    unittest.main()
