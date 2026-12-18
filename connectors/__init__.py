"""VYOM Connectors Package - Pre-built integrations for popular services."""

from .gmail import GmailConnector, GmailToolConnector, GMAIL_CONNECTOR_SPEC
from .github import GitHubConnector, GitHubToolConnector, GITHUB_CONNECTOR_SPEC
from .drive import DriveConnector, DriveToolConnector, DRIVE_CONNECTOR_SPEC
from .calendar import CalendarConnector, CalendarToolConnector, CALENDAR_CONNECTOR_SPEC

__all__ = [
    "GmailConnector",
    "GmailToolConnector",
    "GMAIL_CONNECTOR_SPEC",
    "GitHubConnector",
    "GitHubToolConnector",
    "GITHUB_CONNECTOR_SPEC",
    "DriveConnector",
    "DriveToolConnector",
    "DRIVE_CONNECTOR_SPEC",
    "CalendarConnector",
    "CalendarToolConnector",
    "CALENDAR_CONNECTOR_SPEC",
]

# Registry of all available connectors
CONNECTOR_REGISTRY = {
    "gmail": GMAIL_CONNECTOR_SPEC,
    "github": GITHUB_CONNECTOR_SPEC,
    "drive": DRIVE_CONNECTOR_SPEC,
    "calendar": CALENDAR_CONNECTOR_SPEC,
}

CONNECTOR_CLASSES = {
    "gmail": (GmailConnector, GmailToolConnector),
    "github": (GitHubConnector, GitHubToolConnector),
    "drive": (DriveConnector, DriveToolConnector),
    "calendar": (CalendarConnector, CalendarToolConnector),
}


def get_connector_spec(name: str):
    """Get connector specification by name."""
    return CONNECTOR_REGISTRY.get(name)


def get_connector_classes(name: str):
    """Get connector and tool classes by name."""
    return CONNECTOR_CLASSES.get(name)


def list_connectors() -> List[Dict]:
    """List all available connectors."""
    return [
        {"name": name, **spec.__dict__}
        for name, spec in CONNECTOR_REGISTRY.items()
    ]


async def create_connector(name: str, config: Dict) -> Any:
    """Factory function to create a connector instance."""
    classes = CONNECTOR_CLASSES.get(name)
    if not classes:
        raise ValueError(f"Unknown connector: {name}")

    connector_class, tool_class = classes
    connector = connector_class(config)
    await connector.initialize()
    return connector