import unittest
from unittest import mock

from checkpause.gui import backdrop


class BackdropTests(unittest.TestCase):
    def test_non_windows_does_nothing(self):
        with mock.patch.object(backdrop.sys, "platform", "linux"):
            self.assertFalse(backdrop.apply_system_backdrop(1))

    def test_old_windows_does_nothing(self):
        with (
            mock.patch.object(backdrop.sys, "platform", "win32"),
            mock.patch.object(backdrop, "_windows_build", return_value=19045),
            mock.patch.object(backdrop, "_set_dwm_attribute") as set_attribute,
        ):
            self.assertFalse(backdrop.apply_system_backdrop(1))
        set_attribute.assert_not_called()

    def test_windows_11_sets_dark_mode_and_acrylic_backdrop(self):
        with (
            mock.patch.object(backdrop.sys, "platform", "win32"),
            mock.patch.object(backdrop, "_windows_build", return_value=26200),
            mock.patch.object(backdrop, "_set_dwm_attribute", return_value=True) as set_attribute,
        ):
            self.assertTrue(backdrop.apply_system_backdrop(1234, dark=True))

        self.assertEqual(
            set_attribute.call_args_list,
            [
                mock.call(1234, 20, 1),
                mock.call(1234, 38, 3),
            ],
        )

    def test_backdrop_failure_is_reported(self):
        with (
            mock.patch.object(backdrop.sys, "platform", "win32"),
            mock.patch.object(backdrop, "_windows_build", return_value=26200),
            mock.patch.object(backdrop, "_set_dwm_attribute", return_value=False),
        ):
            self.assertFalse(backdrop.apply_system_backdrop(1234))

    def test_platform_errors_fall_back_quietly(self):
        with (
            mock.patch.object(backdrop.sys, "platform", "win32"),
            mock.patch.object(backdrop, "_windows_build", return_value=26200),
            mock.patch.object(backdrop, "_set_dwm_attribute", side_effect=OSError),
        ):
            self.assertFalse(backdrop.apply_system_backdrop(1234))


if __name__ == "__main__":
    unittest.main()
