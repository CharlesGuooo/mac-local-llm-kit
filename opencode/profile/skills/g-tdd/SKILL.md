---
name: g-tdd
description: For behavior changes, drive a minimal patch with a failing test.
---

Test the public behavior with one concrete independent expectation. Run the test, confirm failure for the intended reason. If it passes or fails in setup, correct the test. Implement the minimum, rerun, then clean up while green. Test edge cases and run the relevant suite. Mock external boundaries only.
