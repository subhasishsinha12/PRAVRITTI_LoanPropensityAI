class PravrittiError(Exception):
    """Base class for typed adapter errors — handled as decisions, not crashes."""


class ConsentInactiveError(PravrittiError):
    def __init__(self, customer_id: str, detail: str = "AA consent not ACTIVE"):
        self.customer_id = customer_id
        super().__init__(f"{detail} for {customer_id}")


class UpstreamAuthError(PravrittiError):
    def __init__(self, source: str, detail: str = "auth failed"):
        self.source = source
        super().__init__(f"{source} upstream auth error: {detail}")


class UpstreamUnavailableError(PravrittiError):
    def __init__(self, source: str, detail: str = "unavailable"):
        self.source = source
        super().__init__(f"{source} upstream unavailable: {detail}")
