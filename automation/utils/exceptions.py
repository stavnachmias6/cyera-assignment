"""Framework-specific exceptions, so failures explain *what* the test was trying to do."""


class AutomationError(Exception):
    """Base class for all framework errors."""


class LoginError(AutomationError):
    """Login did not reach the authenticated app shell."""


class ScanError(AutomationError):
    """A scan could not be started or did not complete in time."""


class AlertNotFoundError(AutomationError):
    """No alert in the table matched the requested criteria."""


class ResetDataError(AutomationError):
    """The Reset Data action failed or the system was not reset."""
