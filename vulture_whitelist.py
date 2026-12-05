"""Known external entry points for the src-only Vulture scan."""

from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client

# Public entry point exercised by the integration and system tests.
Client
# Accessor intended for client diagnostics and test harnesses.
Client.get_account_manager
# Reachability check declared by the interface and provided by the HTTP client.
IAuthorizationSource.ping
ApiClient.ping
