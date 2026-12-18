"""Tests for glitchkit: fixed-size numbers and the spam meter."""

from __future__ import annotations

import doctest
import math
import random
import unittest

from glitchkit import numbers, spam
from glitchkit.numbers import INT8, INT32, INT64, KINDS, MOST_TYPED, UINT8, UINT64, Fixed, Kind
from glitchkit.spam import MOST_PRESSES, SpamMeter


class KindTests(unittest.TestCase):
    def test_the_usual_kinds_have_the_usual_ranges(self) -> None:
        self.assertEqual((INT8.low, INT8.high), (-128, 127))
        self.assertEqual((UINT8.low, UINT8.high), (0, 255))
        self.assertEqual((INT32.low, INT32.high), (-(2**31), 2**31 - 1))
        self.assertEqual((UINT64.low, UINT64.high), (0, 2**64 - 1))
        self.assertEqual(len(KINDS), 8)

    def test_numbers_wrap_and_clamp(self) -> None:
        self.assertEqual(INT8.wrap(128), -128)
        self.assertEqual(INT8.wrap(-129), 127)
        self.assertEqual(UINT8.wrap(-1), 255)
        self.assertEqual(UINT8.wrap(256 * 7 + 3), 3)
        self.assertEqual((INT8.clamp(500), INT8.clamp(-500), INT8.clamp(5)), (127, -128, 5))

    def test_wrapping_matches_the_bits(self) -> None:
        chance = random.Random(7)
        for kind in KINDS:
            for _ in range(200):
                number = chance.randint(-(2**70), 2**70)
                with self.subTest(kind=kind.name, number=number):
                    wrapped = kind.wrap(number)
                    self.assertTrue(kind.holds(wrapped))
                    self.assertEqual((wrapped - number) % (1 << kind.bits), 0)

    def test_sizes_no_computer_has_are_refused(self) -> None:
        for bits in (0, 65, -8):
            with self.subTest(bits=bits), self.assertRaises(ValueError):
                Kind("odd", bits)
        self.assertEqual(Kind("bit", 1, signed=False).high, 1)


class FixedTests(unittest.TestCase):
    def test_arithmetic_wraps_and_says_so(self) -> None:
        top = INT8.of(127)
        self.assertFalse(top.overflowed)
        over = top + 1
        self.assertEqual((over.value, over.overflowed), (-128, True))
        self.assertFalse((over + 1).overflowed)  # each result says only for itself
        self.assertEqual(((UINT8.of(0) - 1).value, (UINT8.of(16) * 16).value), (255, 0))
        self.assertEqual((INT8.of(100) + INT8.of(27)).value, 127)

    def test_division_goes_toward_zero_as_c_does(self) -> None:
        cases = ((7, 2, 3), (-7, 2, -3), (7, -2, -3), (-7, -2, 3), (0, 5, 0))
        for top, bottom, quotient in cases:
            with self.subTest(top=top, bottom=bottom):
                self.assertEqual((INT32.of(top) // bottom).value, quotient)
        least = INT8.of(-128) // -1
        self.assertEqual((least.value, least.overflowed), (-128, True))

    def test_dividing_by_zero_is_no_crash(self) -> None:
        result = INT8.of(42) // 0
        self.assertEqual((result.value, result.by_zero, result.overflowed), (42, True, False))
        self.assertTrue((UINT8.of(1) // 256).by_zero)  # 256 is 0, as a uint8

    def test_negation_and_casts(self) -> None:
        self.assertEqual(((-INT8.of(-128)).value, (-INT8.of(5)).value), (-128, -5))
        self.assertTrue((-INT8.of(-128)).overflowed)
        cast = INT32.of(300).to(UINT8)
        self.assertEqual((cast.value, cast.overflowed), (44, True))
        self.assertEqual((int(cast), str(cast)), (44, "44"))

    def test_kinds_dont_mix_and_only_whole_numbers_go_in(self) -> None:
        bad: tuple[object, ...] = (UINT8.of(1), 1.5, "1", True, None)
        for other in bad:
            with self.subTest(other=other), self.assertRaises(TypeError):
                INT8.of(1) + other  # type: ignore[operator]

    def test_a_value_outside_its_kind_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            Fixed(INT8, 200)


class ReadTests(unittest.TestCase):
    def test_what_a_player_types_is_read_safely(self) -> None:
        cases: tuple[tuple[object, int | None, bool], ...] = (
            ("42", 42, False),
            ("  -7 ", -7, False),
            ("+5", 5, False),
            ("1_00", 100, False),
            ("128", -128, True),
            ("99999999999999999999", INT8.wrap(99999999999999999999), True),
        )
        for typed, value, overflowed in cases:
            with self.subTest(typed=typed):
                read = INT8.read(typed)
                assert read is not None
                self.assertEqual((read.value, read.overflowed), (value, overflowed))

    def test_what_isnt_a_number_is_none(self) -> None:
        bad: tuple[object, ...] = (
            "", " ", "abc", "1.5", "1e9", "--5", "+-5", "0x10", "١٢٣", "1__0", "_1",
            "9" * (MOST_TYPED + 1), None, 12, b"12", "∞", "NaN",
        )  # fmt: skip
        for typed in bad:
            with self.subTest(typed=typed):
                self.assertIsNone(INT64.read(typed))


class SpamTests(unittest.TestCase):
    def test_steady_presses_below_the_need_never_overload(self) -> None:
        meter = SpamMeter(need=10)
        for _ in range(200):
            meter.press()
            self.assertFalse(meter.tick(0.2))
        self.assertFalse(meter.overloaded)
        # five a second, give or take the press exactly a window old
        self.assertTrue(4.0 <= meter.rate <= 5.0)
        self.assertTrue(0.4 <= meter.level <= 0.5)

    def test_fast_presses_overload_once(self) -> None:
        meter = SpamMeter(need=10, window=1.0)
        said = []
        for _ in range(40):
            meter.press()
            said.append(meter.tick(0.05))
        self.assertEqual(said.count(True), 1)
        self.assertTrue(meter.overloaded)
        self.assertEqual(meter.level, 1.0)
        self.assertGreaterEqual(meter.peak, 10)
        self.assertEqual(meter.presses, 40)

    def test_a_hold_must_be_kept_up(self) -> None:
        meter = SpamMeter(need=10, hold=1.0)
        for _ in range(15):  # fast, but not for long enough
            meter.press()
            meter.tick(0.05)
        self.assertFalse(meter.overloaded)
        self.assertGreater(meter.level, 0.5)
        self.assertLess(meter.level, 1.0)
        for _ in range(30):  # a pause lets it fall back
            meter.tick(0.1)
        self.assertEqual(meter.level, 0.0)
        overloaded_at = None
        for n in range(60):
            meter.press()
            if meter.tick(0.05):
                overloaded_at = n
        self.assertIsNotNone(overloaded_at)
        self.assertGreaterEqual(overloaded_at or 0, 20)  # a second of spam after the window filled

    def test_reset_starts_afresh_on_the_same_clock(self) -> None:
        meter = SpamMeter(need=2)
        for _ in range(5):
            meter.press()
        meter.tick(0.01)
        self.assertTrue(meter.overloaded)
        clock = meter.clock
        meter.reset()
        self.assertEqual((meter.overloaded, meter.presses, meter.rate), (False, 0, 0.0))
        self.assertEqual(meter.clock, clock)

    def test_impossible_time_is_no_time(self) -> None:
        meter = SpamMeter()
        for seconds in (-1.0, math.nan, math.inf, -math.inf, "soon"):
            meter.tick(seconds)  # type: ignore[arg-type]
        self.assertEqual(meter.clock, 0.0)

    def test_no_amount_of_spam_slows_it_down(self) -> None:
        meter = SpamMeter(need=MOST_PRESSES)
        for _ in range(100_000):
            meter.press()
        self.assertTrue(meter.tick(0.016))
        self.assertEqual(meter.rate, MOST_PRESSES)
        self.assertEqual(meter.presses, 100_000)

    def test_meters_that_couldnt_work_are_refused(self) -> None:
        bad: tuple[dict[str, float], ...] = (
            {"need": 0}, {"need": -1}, {"window": 0}, {"need": math.nan}, {"hold": -1},
            {"hold": math.inf}, {"need": MOST_PRESSES + 1}, {"window": math.inf},
        )  # fmt: skip
        for settings in bad:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                SpamMeter(**settings)


class DocTests(unittest.TestCase):
    def test_the_examples_in_the_docs_run(self) -> None:
        for module in (numbers, spam):
            with self.subTest(module=module.__name__):
                self.assertEqual(doctest.testmod(module).failed, 0)


if __name__ == "__main__":
    unittest.main()
