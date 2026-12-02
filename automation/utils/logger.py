"""Logging helpers.

Handlers (console + file) are configured by pytest via pytest.ini (log_cli / log_file),
so modules only need a named logger.
"""
import logging


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"dspm.{name}")
