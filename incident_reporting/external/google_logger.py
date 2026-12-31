"""Initialize and set the logging defaults."""

import logging
import sys

import google.cloud.logging as gcp_logging

from incident_reporting.external.gcp_credentials import get_credentials
from incident_reporting.utils.constants import ENV_GCP_DEPLOY


def init_logger(deploy: bool = ENV_GCP_DEPLOY) -> None:
    """Set logger defaults."""
    logging_client = gcp_logging.Client(credentials=get_credentials())
    logging_client.setup_logging(log_level=logging.INFO)
    # App Engine also collects stdout, so printing there as well would record
    # every message twice.
    if not deploy:
        logging.getLogger().addHandler(logging.StreamHandler(sys.stdout))
