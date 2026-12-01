"""Real performance benchmark on synthetic stickers (import, listing, FTS5 search, pHash scan)."""
from __future__ import annotations

import time

from tests.conftest import make_synthetic_sticker


def test_performance_benchmark_100_stickers(client):
    batch = []
    for i in range(100):
        img = make_synthetic_sticker(color=((i * 17) % 255, (i * 31) % 255, (i * 47) % 255, 255), size=(256, 256))
        batch.append(("files", (f"bench_{i:03d}_gato.png", img, "image/png")))

    t0 = time.perf_counter()
    imp = client.post("/api/stickers/import", files=batch)
    t_import = time.perf_counter() - t0
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 100

    t1 = time.perf_counter()
    lst = client.get("/api/stickers?page=1&page_size=60")
    t_list = time.perf_counter() - t1
    assert lst.status_code == 200
    assert lst.json()["total"] == 100

    t2 = time.perf_counter()
    srch = client.post("/api/stickers/search", json={"query": "gato"})
    t_search = time.perf_counter() - t2
    assert srch.status_code == 200
    assert srch.json()["total"] == 100

    t3 = time.perf_counter()
    dup = client.post("/api/duplicates/scan")
    t_dup = time.perf_counter() - t3
    assert dup.status_code == 200

    print(
        f"\n[PERF 100 stickers] import={t_import:.3f}s | list={t_list:.3f}s | search={t_search:.3f}s | dup_scan={t_dup:.3f}s"
    )
