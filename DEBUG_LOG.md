# Debug log

Real problems hit while building this tool: what looked wrong, what caused it, and the fix.

---

## 2026-12-04 · NameError in the decode tests

**Symptom:** 4 of 14 tests failed with `NameError: name 'decode_tle' is not defined`,
even though the function worked when called directly.

**Cause:** `tests/test_tle.py` used `decode_tle` but never imported it. Each Python
file only sees the names it imports.

**Fix:** Added `decode_tle` to the import from `passtool.tle`, plus `math` and
`sgp4.api.Satrec` for the sgp4 comparison test. All 14 tests pass.

---

## 2026-12-04 · Note: B* prints as 0.00012989999999999999

**Not a bug.** The TLE gives B* = 0.1299e-3, but Python prints 0.00012989999999999999.
Decimal fractions can't be stored exactly in binary floating point, so values carry
tiny rounding errors. This is why the tests compare with `math.isclose()` and a
tolerance, not `==`.