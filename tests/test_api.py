from fastapi.testclient import TestClient
from app.main import app
import pytest
from unittest.mock import AsyncMock,patch
@pytest.fixture(scope="module")
def client():
    return TestClient(app)
def test_health_check(client):
    
    response=client.get("/health")
    assert response.status_code==200
    assert response.json()=={
        "status": "healthy",
        "service": "customer-support-api",
    }

def test_invalid_route(client):
   response=client.get("/invalid_route")
   assert response.status_code==404

def test_empty_chat_message(client):
    response=client.post("/api/chat",json={"message":""})
    assert response.status_code==422

def test_large_chat_message(client):
    response=client.post("/api/chat",json={"message":'a'*50001})
    assert response.status_code==422

def test_successfull_chat_message(client):
    with patch("app.main.process_support_message",new_callable=AsyncMock)as mock_process:
        mock_process.return_value={
            "response": "You can reset your password from account settings.",
            "handoff": False,
            "ticket_id": None,
            "department": None,
            "ticket_status": None

        }
        response=client.post("/api/chat",json={"message":"how can i reset my password?"})
        data=response.json()
        assert response.status_code==200
        assert data["response"] == "You can reset your password from account settings."
        assert data["handoff"] is False
        assert data["ticket_id"] is None
        mock_process.assert_called_once_with("how can i reset my password?")
