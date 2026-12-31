"""Test the logging setup without connecting to Google Cloud."""

import logging

import pytest

from incident_reporting.external import google_logger


class FakeLoggingClient:
    """Stands in for the Cloud Logging client."""

    def __init__(self, credentials=None):
        pass

    def setup_logging(self, log_level):
        pass


@pytest.mark.parametrize(("deploy", "stdout_handlers"), [(True, 0), (False, 1)])
def test_init_logger_prints_only_when_not_deployed(
    monkeypatch, deploy, stdout_handlers
):
    added = []
    monkeypatch.setattr(google_logger.gcp_logging, "Client", FakeLoggingClient)
    monkeypatch.setattr(google_logger, "get_credentials", lambda: None)
    monkeypatch.setattr(logging.getLogger(), "addHandler", added.append)

    google_logger.init_logger(deploy)

    assert len(added) == stdout_handlers
