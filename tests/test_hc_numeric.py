"""Numeric validation must fail closed; pure data, no I/O or network."""
import unittest

from security_core.http.contract import strict_json
from security_core.evidence_verification import _strict_parse_json, _is_finite_nonneg
from security_core.models import InvalidInput, number


class HCNonfiniteNumericTests(unittest.TestCase):
    def test_contract_json_exponent_overflow_rejected(self):
        for raw in (b'{"n":1e400}', b'{"nested":[-1e400]}',
                    b'{"n":NaN}', b'{"n":Infinity}'):
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidInput):
                    strict_json(raw)

    def test_valid_contract_numbers_retained(self):
        self.assertEqual(strict_json(b'{"a":1.25,"b":-2e2,"c":7,"d":0}'),
                         {'a': 1.25, 'b': -200.0, 'c': 7, 'd': 0})

    def test_number_validation_has_controlled_error_for_unrepresentable_integer(self):
        for value in (10**1000, -(10**1000), float('inf'), float('-inf'), True):
            with self.subTest(kind=type(value).__name__):
                with self.assertRaisesRegex(InvalidInput, 'INVALID_NUMBER'):
                    number(value)
        self.assertEqual(number(10, positive=True), 10)
        self.assertEqual(number(1.25), 1.25)
        self.assertEqual(number(0), 0)

    def test_independent_evidence_json_rejects_nonfinite_results(self):
        for raw in (b'{"n":1e400}', b'{"nested":[-1e400]}', b'{"n":NaN}'):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    _strict_parse_json(raw)
        self.assertEqual(_strict_parse_json(b'{"n":1.25}'), {'n': 1.25})

    def test_independent_evidence_number_validation_rejects_oversized_integer(self):
        for value in (10**1000, -(10**1000), True, -3, float('inf')):
            with self.subTest(kind=type(value).__name__):
                self.assertFalse(_is_finite_nonneg(value))
        for value in (0, 1.25, 7):
            self.assertTrue(_is_finite_nonneg(value))


if __name__ == '__main__':
    unittest.main()
