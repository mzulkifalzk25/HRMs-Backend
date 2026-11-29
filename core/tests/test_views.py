def test_health_is_public_and_uses_the_convention(api_client):
    response = api_client.get("/api/v1/health/")
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Service is healthy."
    assert body["data"]["status"] == "ok"
    assert body["data"]["checked_at"].endswith("+05:00")
