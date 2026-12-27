"""Shared connection handling for setup, reconfiguration and migration."""

from urllib.parse import parse_qs, urlsplit

from .constants import CONF_CONNECTION


def normalize_connection(value: str) -> str:
    """Validate and normalize a user-facing connection target."""
    connection = value.strip()
    lowered = connection.lower()

    if lowered.startswith("/dev/"):
        return connection

    if lowered.startswith("socket://"):
        parsed = urlsplit(connection)

        if (
            parsed.scheme.lower() != "socket"
            or parsed.hostname is None
            or parsed.port is None
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Invalid socket connection")

        return connection

    if lowered.startswith("esphome-hass://"):
        parsed = urlsplit(connection)
        query = parse_qs(parsed.query)

        if (
            parsed.scheme.lower() != "esphome-hass"
            or parsed.hostname != "esphome"
            or not parsed.path.strip("/")
            or not query.get("port_name")
        ):
            raise ValueError("Invalid Home Assistant ESPHome serial proxy")

        return connection

    raise ValueError("Unsupported connection")


def _format_host_port(host: str, port: int) -> str:
    """Return host:port with brackets around an IPv6 literal."""
    formatted_host = (
        f"[{host}]"
        if ":" in host and not host.startswith("[")
        else host
    )
    return f"{formatted_host}:{port}"


def connection_unique_id(connection: str) -> str:
    """Return a stable unique ID, retaining legacy host:port for TCP."""
    if connection.lower().startswith("socket://"):
        parsed = urlsplit(connection)

        if parsed.hostname is not None and parsed.port is not None:
            return _format_host_port(parsed.hostname, parsed.port)

    return connection


def effective_connection(data, options) -> str | None:
    """Resolve the actual connection, including old options and v1 IP/port."""
    if CONF_CONNECTION in options:
        return options[CONF_CONNECTION]

    # v1 options could override just one of the original connection fields.
    if "ip_address" in options or "port" in options:
        host = options.get("ip_address", data.get("ip_address"))
        port = options.get("port", data.get("port"))
        if host is not None and port is not None:
            return f"socket://{_format_host_port(host, port)}"

    if CONF_CONNECTION in data:
        return data[CONF_CONNECTION]

    host = data.get("ip_address")
    port = data.get("port")
    if host is not None and port is not None:
        return f"socket://{_format_host_port(host, port)}"

    return None


def connection_in_use(entries, connection: str, exclude_entry_id=None) -> bool:
    """Check both stored unique IDs and effective connections of other entries.

    Older options flows could change the transport without updating the unique
    ID. Checking both prevents duplicate devices even before migration.
    """
    unique_id = connection_unique_id(connection)
    for entry in entries:
        if entry.entry_id == exclude_entry_id:
            continue
        if entry.unique_id == unique_id:
            return True

        other = effective_connection(entry.data, entry.options)
        if isinstance(other, str) and other:
            try:
                if connection_unique_id(other) == unique_id:
                    return True
            except ValueError:
                # A malformed legacy connection cannot be equivalent.
                continue

    return False
