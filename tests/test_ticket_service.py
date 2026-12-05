import pytest

from app.support import ticket_service as tickets


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    """Use a temporary SQLite database so tests never touch project data."""
    test_db = tmp_path / "test_support_tickets.db"
    monkeypatch.setattr(tickets, "DB_PATH", test_db)
    tickets.initialize_ticket_db()
    return test_db


@pytest.mark.parametrize(
    ("message", "expected_department"),
    [
        ("I need a refund for my order", "Returns & Refunds"),
        ("My payment was charged twice", "Billing & Payments"),
        ("Where is my delivery?", "Orders & Shipping"),
        ("I forgot my account password", "Account & Security"),
        ("Please cancel my subscription", "Subscription Support"),
        ("The application has a technical issue", "Technical Support"),
        ("My product warranty is not working", "Product & Warranty"),
        ("I need general assistance", "General Customer Support"),
    ],
)
def test_assign_department(message, expected_department):
    assert tickets.assign_department(message) == expected_department


@pytest.mark.parametrize(
    ("message", "reason", "expected_error"),
    [
        ("", "Need help", "Customer message must not be empty."),
        ("   ", "Need help", "Customer message must not be empty."),
        ("My order is late", "", "Ticket reason must not be empty."),
        ("My order is late", "   ", "Ticket reason must not be empty."),
    ],
)
def test_create_ticket_rejects_invalid_values(
    isolated_database, message, reason, expected_error
):
    with pytest.raises(ValueError, match=expected_error):
        tickets.create_support_ticket(message, reason)


def test_create_ticket_persists_ticket(isolated_database):
    created = tickets.create_support_ticket(
        message="My payment failed",
        reason="Customer requested human assistance.",
    )

    assert created["ticket_id"].startswith("SUP-")
    assert created["department"] == "Billing & Payments"
    assert created["status"] == "open"
    assert created["reason"] == "Customer requested human assistance."
    assert created["created_at"]

    saved = tickets.list_support_tickets()
    assert len(saved) == 1
    assert saved[0]["ticket_id"] == created["ticket_id"]
    assert saved[0]["customer_message"] == "My payment failed"


def test_list_tickets_filters_by_status(isolated_database):
    first = tickets.create_support_ticket("My payment failed", "Payment issue")
    second = tickets.create_support_ticket("My order is late", "Delivery issue")
    tickets.update_ticket_status(first["ticket_id"], "resolved")

    open_tickets = tickets.list_support_tickets(status="open")
    assert len(open_tickets) == 1
    assert open_tickets[0]["ticket_id"] == second["ticket_id"]


def test_list_tickets_filters_by_department(isolated_database):
    tickets.create_support_ticket("My payment failed", "Payment issue")
    tickets.create_support_ticket("My order is late", "Delivery issue")

    billing_tickets = tickets.list_support_tickets(
        department="Billing & Payments"
    )
    assert len(billing_tickets) == 1
    assert billing_tickets[0]["department"] == "Billing & Payments"


def test_list_tickets_rejects_invalid_status(isolated_database):
    with pytest.raises(ValueError, match="Invalid ticket status."):
        tickets.list_support_tickets(status="closed")


@pytest.mark.parametrize("new_status", ["open", "in_progress", "resolved"])
def test_update_ticket_status(isolated_database, new_status):
    created = tickets.create_support_ticket(
        "I need help with my account password",
        "Account issue",
    )

    updated = tickets.update_ticket_status(
        created["ticket_id"],
        new_status,
    )

    assert updated is not None
    assert updated["ticket_id"] == created["ticket_id"]
    assert updated["status"] == new_status


def test_update_ticket_rejects_invalid_status(isolated_database):
    created = tickets.create_support_ticket("My order is late", "Delivery issue")

    with pytest.raises(ValueError, match="Invalid ticket status."):
        tickets.update_ticket_status(created["ticket_id"], "closed")


def test_update_ticket_returns_none_when_ticket_does_not_exist(
    isolated_database,
):
    result = tickets.update_ticket_status("SUP-NOTFOUND", "resolved")
    assert result is None
