"""Fixtures for the WGDashboard integration tests."""

from collections.abc import Generator
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiowgdashboard import ConfigurationInfo
from homeassistant.const import CONF_API_KEY, CONF_URL, CONF_VERIFY_SSL
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.wgdashboard.const import DOMAIN

URL = "http://192.168.1.2:10086"
PHONE_ID = "cGhvbmUtcHVibGljLWtleS0wMDAwMDAwMDAwMDAwMDA="
LAPTOP_ID = "bGFwdG9wLXB1YmxpYy1rZXktMDAwMDAwMDAwMDAwMDA="
TABLET_ID = "dGFibGV0LXB1YmxpYy1rZXktMDAwMDAwMDAwMDAwMDA="


def load_configuration_info() -> ConfigurationInfo:
    """Return the configuration info of wg0 from the fixture."""
    body = (Path(__file__).parent / "fixtures" / "configuration_info.json").read_text()
    return ConfigurationInfo.from_dict(json.loads(body)["data"])


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Override async_setup_entry."""
    with patch(
        "custom_components.wgdashboard.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


@pytest.fixture
def configuration_info() -> ConfigurationInfo:
    """Return the configuration info of wg0. Parametrize to change it."""
    return load_configuration_info()


@pytest.fixture
def mock_wgdashboard_client(
    configuration_info: ConfigurationInfo,
) -> Generator[AsyncMock]:
    """Mock the WGDashboard client."""
    with patch(
        "custom_components.wgdashboard.WGDashboardClient", autospec=True
    ) as mock_client:
        client = mock_client.return_value
        client.get_version.return_value = "v4.3.4"
        client.get_configurations.return_value = [configuration_info.configuration]
        client.get_configuration_info.return_value = configuration_info
        client.toggle_configuration.return_value = False
        yield client


@pytest.fixture
def mock_config_entry() -> MockConfigEntry:
    """Return a WGDashboard config entry."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="192.168.1.2",
        entry_id="01JWGDASHBOARD0000000000000",
        data={CONF_URL: URL, CONF_API_KEY: "my-api-key", CONF_VERIFY_SSL: True},
    )
