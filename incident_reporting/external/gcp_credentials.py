"""Build the Google Cloud credentials used by the application."""

import json

from google.oauth2 import service_account

from incident_reporting.utils.constants import (
    ENV_GCP_CREDENTIALS,
    ENV_GCP_DEPLOY,
    FILE_TYPE_JSON,
)


def uses_default_credentials(
    credentials_env: str = ENV_GCP_CREDENTIALS,
    deploy: bool = ENV_GCP_DEPLOY,
) -> bool:
    """Whether Google's default credential lookup should be used.

    That is the case when running on Google Cloud, or when the environment
    variable points at a service account file instead of containing its JSON.
    """
    return deploy or credentials_env.endswith(FILE_TYPE_JSON)


def get_credentials(
    credentials_env: str = ENV_GCP_CREDENTIALS,
    deploy: bool = ENV_GCP_DEPLOY,
) -> service_account.Credentials | None:
    """Return service account credentials, or None to use the defaults."""
    if uses_default_credentials(credentials_env, deploy):
        return None

    return service_account.Credentials.from_service_account_info(
        json.loads(credentials_env)
    )
