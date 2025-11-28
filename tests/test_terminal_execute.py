from web_server import app


def test_terminal_help():
    client = app.test_client()
    resp = client.post("/api/v1/terminal/execute", json={"command": "help"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "output" in data
    assert any("Available commands" in o["text"] for o in data["output"]) or (
        isinstance(data["output"], list)
        and "Available commands" in data["output"][0]["text"]
    )


def test_terminal_status():
    client = app.test_client()
    resp = client.post("/api/v1/terminal/execute", json={"command": "status"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert "output" in data
    # Response is textified dict - contains 'is_running'
    assert any("is_running" in o["text"] for o in data["output"]) or (
        isinstance(data["output"], list) and "is_running" in data["output"][0]["text"]
    )
