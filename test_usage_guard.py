import unittest
from unittest.mock import patch
from fastapi import HTTPException
import usage_guard as guard


class UsageGuardTests(unittest.TestCase):

    def setUp(self):
        guard._recent.clear()
        guard._day = None
        guard._used = 0
        guard._active = 0

        self.env = patch.dict("os.environ", {
            "PUBLIC_DEMO": "1",
            "API_DAILY_LIMIT": "200",
            "API_MINUTE_LIMIT": "15",
            "API_CONCURRENT_LIMIT": "3",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_normal_request(self):
        with guard.api_slot():
            self.assertEqual(guard._active, 1)
        self.assertEqual(guard._active, 0)
        self.assertEqual(guard._used, 1)

    def test_daily_limit(self):
        with patch.dict("os.environ", {"API_DAILY_LIMIT": "2"}):
            for _ in range(2):
                with guard.api_slot():
                    pass
            with self.assertRaises(HTTPException) as error:
                with guard.api_slot():
                    pass
            self.assertEqual(error.exception.status_code, 429)

    def test_zero_and_invalid_limits_fail_closed(self):
        for value, expected in (("0", 429), ("bad", 503)):
            with patch.dict("os.environ", API_DAILY_LIMIT=value):
                with self.assertRaises(HTTPException) as error:
                    with guard.api_slot():
                        self.fail("disabled quota admitted a call")
                self.assertEqual(error.exception.status_code, expected)
                self.assertEqual(guard._used, 0)

    def test_minute_limit(self):
        with patch.dict("os.environ", {"API_MINUTE_LIMIT": "2"}):
            for _ in range(2):
                with guard.api_slot():
                    pass
            with self.assertRaises(HTTPException) as error:
                with guard.api_slot():
                    pass
            self.assertEqual(error.exception.status_code, 429)

    def test_concurrent_limit(self):
        with patch.dict("os.environ", {"API_CONCURRENT_LIMIT": "1"}):
            with guard.api_slot():
                with self.assertRaises(HTTPException) as error:
                    with guard.api_slot():
                        pass
                self.assertEqual(error.exception.status_code, 429)
            self.assertEqual(guard._active, 0)

    def test_failed_request_releases_slot(self):
        with self.assertRaises(RuntimeError):
            with guard.api_slot():
                raise RuntimeError("Simulated failure")
        self.assertEqual(guard._active, 0)
        self.assertEqual(guard._used, 1)

    def test_local_mode_unrestricted(self):
        with patch.dict("os.environ", {"PUBLIC_DEMO": "0"}):
            for _ in range(250):
                with guard.api_slot():
                    pass
            self.assertEqual(guard._used, 0)

    def test_daily_reset(self):
        with patch.dict("os.environ", {"API_DAILY_LIMIT": "1"}):
            with guard.api_slot():
                pass
            guard._day = None
            with guard.api_slot():
                pass
            self.assertEqual(guard._used, 1)

    def test_minute_window_expiration(self):
        with patch.dict("os.environ", {"API_MINUTE_LIMIT": "1"}):
            with patch.object(guard.time, "monotonic", return_value=100):
                with guard.api_slot():
                    pass
            with patch.object(guard.time, "monotonic", return_value=161):
                with guard.api_slot():
                    pass
            self.assertEqual(guard._used, 2)


if __name__ == "__main__":
    unittest.main()
