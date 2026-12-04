from app.main import app
from fastapi.testclient import TestClient


def test_health_and_repository_url_validation():
    client = TestClient(app)
    assert client.get("/health").json()["service"] == "repomind"
    response = client.post("/api/repositories", json={"repo_url": "https://example.com/not-github"})
    assert response.status_code == 422
    assert "GitHub repository URL" in response.json()["detail"]
