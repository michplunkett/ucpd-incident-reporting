"""Test how the Google Cloud credentials are chosen and built."""

import json

import pytest

from incident_reporting.external import gcp_credentials

SERVICE_ACCOUNT_JSON = '{"type": "service_account", "project_id": "test"}'


@pytest.mark.parametrize(
    ("credentials_env", "deploy", "expected"),
    [
        ("/keys/service_account.json", False, True),
        ("", True, True),
        (SERVICE_ACCOUNT_JSON, True, True),
        (SERVICE_ACCOUNT_JSON, False, False),
        ("", False, False),
    ],
)
def test_uses_default_credentials(credentials_env, deploy, expected):
    assert (
        gcp_credentials.uses_default_credentials(credentials_env, deploy)
        is expected
    )


@pytest.mark.parametrize(
    ("credentials_env", "deploy"),
    [("/keys/service_account.json", False), ("", True)],
)
def test_get_credentials_uses_defaults(credentials_env, deploy):
    assert gcp_credentials.get_credentials(credentials_env, deploy) is None


def test_get_credentials_builds_service_account_credentials(monkeypatch):
    received = []

    def fake_from_service_account_info(info):
        received.append(info)
        return "service account credentials"

    monkeypatch.setattr(
        gcp_credentials.service_account.Credentials,
        "from_service_account_info",
        fake_from_service_account_info,
    )

    credentials = gcp_credentials.get_credentials(SERVICE_ACCOUNT_JSON, False)

    assert credentials == "service account credentials"
    assert received == [{"type": "service_account", "project_id": "test"}]


def test_get_credentials_rejects_invalid_json():
    with pytest.raises(json.JSONDecodeError):
        gcp_credentials.get_credentials("not json or a file", False)
