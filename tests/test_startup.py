import sys
from unittest import TestCase
from unittest.mock import MagicMock, patch

from desktop_buddy import startup


class StartupTests(TestCase):
    def test_registers_and_removes_only_the_current_users_buddy_entry(self):
        registry = MagicMock()
        command = r'"C:\My Apps\DesktopBuddy.exe"'
        with patch.dict(sys.modules, {"winreg": registry}), patch.object(startup, "_command", return_value=command):
            registry.QueryValueEx.side_effect = FileNotFoundError
            self.assertFalse(startup.startup_enabled())
            startup.set_startup_enabled(True)
            registry.CreateKeyEx.assert_called_once_with(
                registry.HKEY_CURRENT_USER, startup.RUN_KEY, access=registry.KEY_SET_VALUE
            )
            registry.SetValueEx.assert_called_once_with(
                registry.CreateKeyEx.return_value.__enter__.return_value, startup.VALUE_NAME, 0, registry.REG_SZ, command
            )

            registry.QueryValueEx.side_effect = None
            registry.QueryValueEx.return_value = command, registry.REG_SZ
            self.assertTrue(startup.startup_enabled())
            startup.set_startup_enabled(False)
            registry.DeleteValue.assert_called_once_with(
                registry.OpenKey.return_value.__enter__.return_value, startup.VALUE_NAME
            )
