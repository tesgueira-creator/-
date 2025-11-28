def test_related_computation_timeout(tmp_path, monkeypatch):
    import storage
    import config

    config.DB_PATH = tmp_path / "test_content.db"
    config.API_KEY_REQUIRED = False
    storage.init_db()

    from web_server import app

    # Insert a few articles
    articles = []
    for i in range(3):
        articles.append(
            {
                "id": f"t{i}",
                "url": f"https://example.com/t{i}",
                "title": f"Title {i}",
                "content": "test content",
                "scraped_at": "2025-01-01T00:00:00Z",
                "source_name": "Test",
            }
        )
    storage.save_articles_db(articles)

    # Fake ThreadPoolExecutor
    class FakeFuture:
        def result(self, timeout=None):
            from concurrent.futures import TimeoutError

            raise TimeoutError()

    class FakeExecutor:
        def __init__(self, *args, **kwargs):
            pass

        def submit(self, fn, *args, **kwargs):
            return FakeFuture()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    # Patch the ThreadPoolExecutor used in web_server to force TimeoutError
    monkeypatch.setattr("web_server.ThreadPoolExecutor", FakeExecutor)

    client = app.test_client()
    resp = client.post("/api/v1/analysis/related", json={"article_id": "t0"})
    assert resp.status_code == 504
    data = resp.get_json()
    assert "error" in data
    assert "timed out" in data["error"]
