import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.analysis.collections_manager import (
    CollectionManager,
)


def test_collections_crud(tmp_path, monkeypatch):
    # Use a temporary DB path for isolation
    tmp_db = tmp_path / "collections.db"
    monkeypatch.setattr("collections_manager.COLLECTIONS_DB", tmp_db)

    # Create manager
    cm = CollectionManager()

    # Create collection
    cid = cm.create_collection("Test Collection", description="desc")
    assert isinstance(cid, str)

    col = cm.get_collection(cid)
    assert col.name == "Test Collection"

    # Add to collection (monkeypatch get_article_by_id to return a fake article)
    fake_article = {"id": "art1", "title": "Test Article", "content": "Something"}
    monkeypatch.setattr(
        "collections_manager.get_article_by_id", lambda aid: fake_article
    )

    added = cm.add_to_collection(cid, "art1", notes="note1")
    assert added

    items = cm.get_collection_items(cid)
    assert len(items) == 1
    assert items[0]["article"]["id"] == "art1"

    # Bookmarks
    added_bm = cm.add_bookmark("art1", notes="bookmark")
    assert added_bm
    assert cm.is_bookmarked("art1")
    bms = cm.get_bookmarks()
    assert any(b["article"]["id"] == "art1" for b in bms)

    # Remove bookmark
    rm = cm.remove_bookmark("art1")
    assert rm
    assert not cm.is_bookmarked("art1")

    # Cleanup
    deleted = cm.delete_collection(cid)
    assert deleted
