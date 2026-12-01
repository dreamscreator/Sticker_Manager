"""Comprehensive backend tests: import, security, duplicates, AI, packs, export, transfers, backup."""
from __future__ import annotations

import io
import json
import zipfile

from tests.conftest import make_synthetic_sticker


def test_health_and_seeded_categories(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    cats = client.get("/api/categories").json()
    slugs = {c["slug"] for c in cats}
    assert "risas" in slugs
    assert "blood-bowl" in slugs
    assert "gatos" in slugs
    assert len(cats) >= 50


def test_import_static_animated_and_exact_duplicate(client):
    png_bytes = make_synthetic_sticker(color=(22, 140, 105, 255), fmt="PNG")
    anim_bytes = make_synthetic_sticker(color=(244, 162, 97, 255), animated=True)

    r = client.post(
        "/api/stickers/import",
        files=[
            ("files", ("jajaja_gato.png", png_bytes, "image/png")),
            ("files", ("anim.webp", anim_bytes, "image/webp")),
            ("files", ("jajaja_dup.png", png_bytes, "image/png")),  # exact duplicate
        ],
    )
    assert r.status_code == 200
    data = r.json()
    assert data["total_files"] == 3
    assert data["imported_count"] == 2
    assert data["duplicate_count"] == 1
    assert data["error_count"] == 0

    listing = client.get("/api/stickers").json()
    assert listing["total"] == 2
    formats = {s["format"]: s for s in listing["items"]}
    assert "png" in formats
    assert "webp" in formats
    assert formats["webp"]["is_animated"] is True
    assert formats["webp"]["frame_count"] == 4


def test_security_rejects_fake_image_and_zip_slip(client):
    # Fake PNG (plain text disguised as .png)
    r = client.post(
        "/api/stickers/import",
        files=[("files", ("evil.png", b"#!/bin/sh\necho pwned", "image/png"))],
    )
    assert r.status_code == 200
    assert r.json()["error_count"] == 1

    # ZIP Slip attempt
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("../../evil.png", make_synthetic_sticker())
        zf.writestr("safe/good.png", make_synthetic_sticker(color=(100, 50, 200, 255)))
    r2 = client.post(
        "/api/stickers/import",
        files=[("files", ("attack.zip", zbuf.getvalue(), "application/zip"))],
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["imported_count"] == 1
    assert d2["error_count"] == 1


def test_visual_duplicate_detection_and_merge(client):
    # Create two visually nearly identical stickers with slight size difference
    s1 = make_synthetic_sticker(color=(200, 40, 40, 255), size=(256, 256))
    s2 = make_synthetic_sticker(color=(202, 42, 42, 255), size=(300, 300))
    client.post(
        "/api/stickers/import",
        files=[("files", ("a.png", s1, "image/png")), ("files", ("b.png", s2, "image/png"))],
    )
    scan = client.post("/api/duplicates/scan").json()
    assert len(scan) >= 1
    grp = scan[0]
    ids = [it["sticker"]["id"] for it in grp["items"]]
    merge_res = client.post(
        "/api/duplicates/merge",
        json={"group_id": grp["id"], "keep_sticker_id": ids[0], "delete_sticker_ids": [ids[1]]},
    )
    assert merge_res.status_code == 200
    assert client.get("/api/stickers").json()["total"] == 1


def test_categories_tags_search_and_feedback(client):
    s1 = make_synthetic_sticker(color=(10, 180, 120, 255))
    imp = client.post("/api/stickers/import", files=[("files", ("gato_risa_jaja.png", s1, "image/png"))]).json()
    sid = imp["items"][0]["sticker_id"]

    cats = client.get("/api/categories").json()
    risas_id = next(c["id"] for c in cats if c["slug"] == "risas")

    upd = client.patch(
        f"/api/stickers/{sid}",
        json={"custom_name": "Gato riendo", "is_favorite": True, "category_ids": [risas_id], "tag_names": ["gato", "jaja"]},
    )
    assert upd.status_code == 200
    assert upd.json()["custom_name"] == "Gato riendo"
    assert upd.json()["is_favorite"] is True

    sr = client.post("/api/stickers/search", json={"query": "gato riendo"}).json()
    assert sr["total"] >= 1
    assert sr["items"][0]["id"] == sid


def test_pack_validation_auto_split_export_and_qr_transfer(client):
    # Import 5 distinct static stickers
    files = []
    for i in range(5):
        img = make_synthetic_sticker(color=(20 + i * 40, 100, 150, 255), label=f"S{i}")
        files.append(("files", (f"stk_{i}.png", img, "image/png")))
    imp = client.post("/api/stickers/import", files=files).json()
    ids = [it["sticker_id"] for it in imp["items"]]

    # Invalid pack (<3 stickers)
    bad_pack = client.post("/api/packs", json={"name": "Too Small", "sticker_ids": ids[:2]}).json()
    assert bad_pack["validation_status"] == "invalid"

    # Valid pack (>=3 stickers)
    good_pack = client.post("/api/packs", json={"name": "Risas Pack", "sticker_ids": ids}).json()
    assert good_pack["validation_status"] == "valid"

    # Export ZIP & inspect manifest
    exp = client.post(f"/api/packs/{good_pack['id']}/export")
    assert exp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exp.content), "r") as zf:
        names = zf.namelist()
        assert "manifest.json" in names
        assert "tray_icon.png" in names
        assert "stickers/sticker_001.webp" in names
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["name"] == "Risas Pack"
        assert len(manifest["stickers"]) == 5

    # One-time QR transfer token
    tr = client.post("/api/transfers", json={"pack_id": good_pack["id"]})
    assert tr.status_code == 200
    token = tr.json()["token"]
    assert tr.json()["qr_image_base64"].startswith("data:image/png;base64,")

    dl1 = client.get(f"/api/transfers/{token}")
    assert dl1.status_code == 200
    dl2 = client.get(f"/api/transfers/{token}")
    assert dl2.status_code == 410  # single-use token invalidated!


def test_non_destructive_editor_and_backup_restore(client):
    s1 = make_synthetic_sticker(color=(50, 120, 200, 255))
    imp = client.post("/api/stickers/import", files=[("files", ("orig.png", s1, "image/png"))]).json()
    sid = imp["items"][0]["sticker_id"]

    edited = client.post(
        f"/api/stickers/{sid}/edit",
        json={"rotate_deg": 90, "text_overlay": "HOLA", "border_width": 4, "save_as_new": True},
    )
    assert edited.status_code == 200
    assert edited.json()["id"] != sid
    assert client.get("/api/stickers").json()["total"] == 2

    # Backup & Restore
    bk = client.post("/api/backups/create")
    assert bk.status_code == 200
    rest = client.post("/api/backups/restore", files={"file": ("backup.zip", bk.content, "application/zip")})
    assert rest.status_code == 200
    assert rest.json()["restored_files"] >= 1


def test_import_more_than_1000_files_multipart(client):
    sample = make_synthetic_sticker(color=(22, 140, 105, 255), size=(64, 64))
    files = [("files", (f"s_{i:04d}.png", sample, "image/png")) for i in range(1050)]
    r = client.post("/api/stickers/import", files=files)
    assert r.status_code == 200
    data = r.json()
    assert data["total_files"] == 1050
    assert data["imported_count"] == 1
    assert data["duplicate_count"] == 1049


def test_remove_stickers_from_pack(client):
    files = [
        ("files", (f"rm_{i}.png", make_synthetic_sticker(color=(30 + i * 50, 120, 90, 255)), "image/png"))
        for i in range(4)
    ]
    imp = client.post("/api/stickers/import", files=files).json()
    ids = [it["sticker_id"] for it in imp["items"]]

    pack = client.post("/api/packs", json={"name": "Remove Test", "sticker_ids": ids}).json()
    assert pack["item_count"] == 4

    # Remove single sticker
    r1 = client.delete(f"/api/packs/{pack['id']}/stickers/{ids[0]}")
    assert r1.status_code == 200
    assert r1.json()["item_count"] == 3
    assert r1.json()["validation_status"] == "valid"

    # Bulk remove 2 stickers -> drops below 3 -> invalid pack, stickers still exist
    r2 = client.post(f"/api/packs/{pack['id']}/remove-stickers", json={"sticker_ids": ids[1:3]})
    assert r2.status_code == 200
    assert r2.json()["item_count"] == 1
    assert r2.json()["validation_status"] == "invalid"
    assert client.get("/api/stickers").json()["total"] == 4


def test_category_reorder_preserves_order_in_pack_export(client):
    files = [
        ("files", (f"ord_{i}.png", make_synthetic_sticker(color=(20 + i * 60, 80, 140, 255)), "image/png"))
        for i in range(3)
    ]
    imp = client.post("/api/stickers/import", files=files).json()
    ids = [it["sticker_id"] for it in imp["items"]]

    cats = client.get("/api/categories").json()
    cat_id = cats[0]["id"]
    client.post("/api/stickers/bulk-update", json={"sticker_ids": ids, "add_category_ids": [cat_id]})

    reversed_ids = list(reversed(ids))
    r_ord = client.post(f"/api/categories/{cat_id}/reorder", json={"sticker_ids": reversed_ids})
    assert r_ord.status_code == 200

    listed = client.get(f"/api/stickers?category_id={cat_id}&sort_by=category_order").json()
    assert [s["id"] for s in listed["items"]] == reversed_ids

    packs = client.post("/api/packs/auto-split", json={"category_id": cat_id}).json()
    assert len(packs) == 1
    assert [it["sticker_id"] for it in packs[0]["items"]] == reversed_ids
