import pytest


@pytest.fixture(autouse=True)
def outboxes(send_now):
    """Boîtes d'envoi simulées (push, SMS), envois immédiats."""
    return send_now
