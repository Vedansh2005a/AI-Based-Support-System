import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app

@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "customer-support-api",
    }


def test_invalid_route_returns_404(client):
    response = client.get("/this-route-does-not-exist")
    assert response.status_code == 404


def test_chat_rejects_empty_message(client):
    response = client.post("/api/chat", json={"message": ""})
    assert response.status_code == 422


def test_chat_rejects_message_over_5000_characters(client):
    response = client.post("/api/chat", json={"message": "a" * 5001})
    assert response.status_code == 422


def test_chat_rejects_missing_message(client):
    response = client.post("/api/chat", json={})
    assert response.status_code == 422


def test_chat_success_response(client):
    expected = {
        "response": "You can reset your password from account settings.",
        "handoff": False,
        "ticket_id": None,
        "department": None,
        "ticket_status": None,
    }

    with patch(
        "app.main.process_support_message",
        new_callable=AsyncMock,
    ) as mock_process:
        mock_process.return_value = expected

        response = client.post(
            "/api/chat",
            json={"message": "how can i reset my password?"},
        )

    assert response.status_code == 200
    assert response.json() == expected
    mock_process.assert_awaited_once_with(
        "how can i reset my password?"
    )


def test_chat_converts_value_error_to_422(client):
    with patch(
        "app.main.process_support_message",
        new_callable=AsyncMock,
    ) as mock_process:
        mock_process.side_effect = ValueError("Message must not be empty.")
        response = client.post(
            "/api/chat",
            json={"message": "   "},
        )

    assert response.status_code == 422
    assert response.json()["detail"] == "Message must not be empty."


def test_chat_returns_503_when_support_service_fails(client):
    with patch(
        "app.main.process_support_message",
        new_callable=AsyncMock,
    ) as mock_process:
        mock_process.side_effect = RuntimeError("External service failed")
        response = client.post(
            "/api/chat",
            json={"message": "I need help with my order"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The support service is temporarily unavailable."
    )


def test_ticket_list_endpoint(client):
    expected_tickets = [
        {
            "ticket_id": "SUP-TEST1234",
            "customer_message": "My payment failed",
            "department": "Billing & Payments",
            "reason": "Payment issue",
            "status": "open",
            "created_at": "2026-01-01T00:00:00+00:00",
        }
    ]

    with patch(
        "app.main.list_support_tickets",
        return_value=expected_tickets,
    ) as mock_list:
        response = client.get(
            "/api/tickets",
            params={"status": "open", "department": "Billing & Payments"},
        )

    assert response.status_code == 200
    assert response.json() == {"tickets": expected_tickets}
    mock_list.assert_called_once_with(
        status="open",
        department="Billing & Payments",
    )


def test_ticket_list_rejects_invalid_status(client):
    response = client.get("/api/tickets", params={"status": "closed"})
    assert response.status_code == 422


def test_ticket_status_update_success(client):
    expected_ticket = {
        "ticket_id": "SUP-TEST1234",
        "customer_message": "My payment failed",
        "department": "Billing & Payments",
        "reason": "Payment issue",
        "status": "in_progress",
        "created_at": "2026-01-01T00:00:00+00:00",
    }

    with patch(
        "app.main.update_ticket_status",
        return_value=expected_ticket,
    ) as mock_update:
        response = client.patch(
            "/api/tickets/SUP-TEST1234/status",
            json={"status": "in_progress"},
        )

    assert response.status_code == 200
    assert response.json() == expected_ticket
    mock_update.assert_called_once_with(
        ticket_id="SUP-TEST1234",
        status="in_progress",
    )


def test_ticket_status_update_rejects_invalid_status(client):
    response = client.patch(
        "/api/tickets/SUP-TEST1234/status",
        json={"status": "closed"},
    )
    assert response.status_code == 422


def test_ticket_status_update_returns_404_for_unknown_ticket(client):
    with patch("app.main.update_ticket_status", return_value=None):
        response = client.patch(
            "/api/tickets/SUP-DOESNOTEXIST/status",
            json={"status": "resolved"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ticket not found."
