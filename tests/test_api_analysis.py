import pytest

import storage
import config


@pytest.fixture(autouse=True)
def use_temp_db(tmp_path):
    # Use a temporary database file for tests to isolate DB state
    db_file = tmp_path / "test_content.db"
    config.DB_PATH = db_file
    # Ensure API key is not required for tests
    config.API_KEY_REQUIRED = False
    # Ensure directory exists
    db_file.parent.mkdir(parents=True, exist_ok=True)
    storage.init_db()
    yield
    # Cleanup: remove file
    try:
        db_file.unlink()
    except Exception:
        pass


def make_article(i):
    return {
        "id": f"a{i}",
        "url": f"https://example.com/article-{i}",
        "domain": "example.com",
        "source_name": "TestSource",
        "title": f"Test Article {i}",
        "content": (
            "This is a test article with some similar content."
            if i % 2 == 0
            else "Different content sample."
        ),
        "published_date": "2025-01-01T00:00:00Z",
        "author": "Tester",
        "tags": [],
        "images": [],
        "scraped_at": "2025-01-01T00:00:00Z",
    }


def test_related_api_by_article_id():
    # Insert some articles (including a pair with similar contents)
    articles = [make_article(i) for i in range(1, 6)]
    storage.save_articles_db(articles)

    from web_server import app

    client = app.test_client()
    resp = client.post(
        "/api/v1/analysis/related",
        json={"article_id": "a2", "top_n": 3, "min_similarity": 0.01},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "related" in data
    assert isinstance(data["related"], list)
    # Ensure we get at most the requested top_n results
    assert len(data["related"]) <= 3
    # Each related item should have id, score and metadata
    for r in data["related"]:
        assert "id" in r
        assert "score" in r
        assert "title" in r
        assert "url" in r
        assert "source" in r
        assert "thumbnail" in r
        assert "tags" in r


def test_related_api_by_index():
    articles = [make_article(i) for i in range(1, 5)]
    storage.save_articles_db(articles)

    from web_server import app

    client = app.test_client()
    resp = client.post(
        "/api/v1/analysis/related",
        json={"index": 0, "top_n": 2, "min_similarity": 0.01},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "related" in data
    assert isinstance(data["related"], list)
    # Index-based results include id, title and metadata
    for r in data["related"]:
        assert "id" in r or "index" in r
        assert "score" in r
        assert "title" in r
        assert "url" in r
        assert "source" in r
        assert "thumbnail" in r
        assert "tags" in r
