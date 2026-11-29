"""Listening-test kit: one test-definition file drives the server, the phone form, the panel and the analysis."""
__version__ = '1.0.0'
from .definition import DefinitionError, build, check, condition_for, settings_on, load, order_for, order_row  # noqa: F401
