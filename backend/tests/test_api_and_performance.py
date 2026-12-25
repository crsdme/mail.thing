import io
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from app.core.container import Container
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    test_container = Container(
        db_path=tmp_path / "test.db",
        uploads_dir=tmp_path / "uploads",
    )
    app = create_app(test_container)
    return TestClient(app)


def test_full_import_dedup_segment_and_address_book_flow(client: TestClient):
    csv1 = (
        "Email;Имя;Фамилия;Отчество;Телефон;Город\n"
        "Ivan@Gmail.com;Иван;Петров;;+380991112233;Киев\n"
        "maria@ukr.net;Мария;Иванова;Сергеевна;;Львов\n"
        "bad-email;Ошибочный;Юзер;;;Одесса\n"
        "ivan@gmail.com;;Петров;Олегович;;Киев\n"
    ).encode("utf-8")

    res = client.post(
        "/api/v1/files/upload",
        files={"file": ("clients_1.csv", io.BytesIO(csv1), "text/csv")},
    )
    assert res.status_code == 200, res.text
    upload_data = res.json()
    file_id = upload_data["file"]["id"]
    mapping = upload_data["suggested_mapping"]
    assert mapping["Email"] == "email"
    assert mapping["Имя"] == "first_name"
    assert mapping["Фамилия"] == "last_name"
    assert mapping["Отчество"] == "middle_name"
    assert mapping["Телефон"] == "phone"
    assert mapping["Город"] == "extra"

    imp = client.post(
        f"/api/v1/files/{file_id}/import",
        json={"column_mapping": mapping},
    )
    assert imp.status_code == 200, imp.text
    summary = imp.json()
    assert summary["total_rows"] == 4
    assert summary["imported_new"] == 2
    assert summary["merged_duplicates"] == 1
    assert summary["skipped_rows"] == 1

    # Second file merges missing phone & extra field into existing email
    csv2 = (
        "email,phone,VIP\n"
        "MARIA@UKR.NET,+380671234567,yes\n"
        "new.user@gmail.com,+380501234567,no\n"
    ).encode("utf-8")
    res2 = client.post(
        "/api/v1/files/upload",
        files={"file": ("clients_2.csv", io.BytesIO(csv2), "text/csv")},
    )
    assert res2.status_code == 200
    f2_id = res2.json()["file"]["id"]
    imp2 = client.post(
        f"/api/v1/files/{f2_id}/import",
        json={"column_mapping": res2.json()["suggested_mapping"]},
    )
    assert imp2.status_code == 200
    assert imp2.json()["imported_new"] == 1
    assert imp2.json()["merged_duplicates"] == 1

    # Query customers and check merged fields
    q = client.post("/api/v1/customers/query", json={"search": "maria@ukr.net"})
    assert q.status_code == 200
    maria = q.json()["items"][0]
    assert maria["first_name"] == "Мария"
    assert maria["phone"] == "+380671234567"
    assert maria["extra_fields"]["Город"] == "Львов"
    assert maria["extra_fields"]["VIP"] == "yes"
    assert len(maria["source_files"]) == 2

    # Create dynamic segment for gmail.com
    seg_res = client.post(
        "/api/v1/segments",
        json={
            "name": "Gmail клиенты",
            "description": "Все клиенты на gmail.com",
            "filter_rules": {
                "match": "AND",
                "conditions": [
                    {"field": "email_domain", "operator": "eq", "value": "gmail.com"}
                ],
            },
        },
    )
    assert seg_res.status_code == 200
    seg = seg_res.json()
    assert seg["customers_count"] == 2

    # Create address book and populate from segment
    ab_res = client.post(
        "/api/v1/address-books",
        json={"name": "Весенняя рассылка", "description": "Gmail база"},
    )
    assert ab_res.status_code == 200
    book_id = ab_res.json()["id"]

    add_res = client.post(
        f"/api/v1/address-books/{book_id}/customers/add-from-segment",
        json={"segment_id": seg["id"]},
    )
    assert add_res.status_code == 200
    assert add_res.json()["added"] == 2
    assert add_res.json()["book"]["customers_count"] == 2

    # Export TXT
    exp_txt = client.get(f"/api/v1/address-books/{book_id}/export?format=txt")
    assert exp_txt.status_code == 200
    emails = [line.strip() for line in exp_txt.text.splitlines() if line.strip()]
    assert set(emails) == {"ivan@gmail.com", "new.user@gmail.com"}


def test_100k_rows_import_performance(client: TestClient):
    buf = io.StringIO()
    buf.write("email,first_name,last_name,middle_name,phone,city\n")
    domains = ("gmail.com", "ukr.net", "outlook.com", "yahoo.com", "company.ua")
    for i in range(100_000):
        dom = domains[i % 5]
        # 5% duplicates
        idx = i if i < 95_000 else i - 95_000
        buf.write(f"user{idx}@{dom},Имя{idx},Фамилия{idx},Отчество{idx},+38099{idx:07d},City{i % 20}\n")

    raw_bytes = buf.getvalue().encode("utf-8")
    res = client.post(
        "/api/v1/files/upload",
        files={"file": ("big_100k.csv", io.BytesIO(raw_bytes), "text/csv")},
    )
    assert res.status_code == 200
    file_id = res.json()["file"]["id"]
    mapping = res.json()["suggested_mapping"]

    t0 = time.perf_counter()
    imp = client.post(
        f"/api/v1/files/{file_id}/import",
        json={"column_mapping": mapping},
    )
    elapsed = time.perf_counter() - t0
    assert imp.status_code == 200, imp.text
    summary = imp.json()
    assert summary["total_rows"] == 100_000
    assert summary["imported_new"] == 95_000
    assert summary["merged_duplicates"] == 5_000
    assert summary["skipped_rows"] == 0
    print(f"\n[BENCHMARK] 100,000 rows imported in {summary['duration_ms']} ms (HTTP total: {elapsed:.2f}s)")
    assert elapsed < 10.0

    # Verify fast filtered query on 95k records
    q0 = time.perf_counter()
    q = client.post(
        "/api/v1/customers/query",
        json={
            "filter_rules": {
                "match": "AND",
                "conditions": [
                    {"field": "email_domain", "operator": "eq", "value": "gmail.com"}
                ],
            },
            "page": 1,
            "page_size": 50,
        },
    )
    q_ms = (time.perf_counter() - q0) * 1000
    assert q.status_code == 200
    assert q.json()["total"] == 19_000
    print(f"[BENCHMARK] Filtered query on 95k rows took {q_ms:.1f} ms")


def test_utf8_cyrillic_boundary_and_subscriber_id_mapping(client: TestClient):
    # Create >65536 bytes UTF-8 CSV with Cyrillic so byte 65536 splits a multi-byte char
    header = "subscriber_id;email;email_status;phone;phone_status;Lastname;name;Ім'я\n"
    row = "1139112408;test@example.com;Active;+38(063)228-86-55;New;Магомедов;Шамиль;Шамиль\n"
    raw = (header + row * 1200).encode("utf-8")
    assert len(raw) > 70_000

    res = client.post(
        "/api/v1/files/upload",
        files={"file": ("cyrillic_big.csv", io.BytesIO(raw), "text/csv")},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["file"]["encoding"] == "utf-8"
    assert data["file"]["delimiter"] == ";"
    assert "Ім'я" in data["file"]["headers"]
    assert data["preview_rows"][0][5] == "Магомедов"
    assert data["suggested_mapping"]["subscriber_id"] == "extra"
    assert data["suggested_mapping"]["phone"] == "phone"
    assert data["suggested_mapping"]["phone_status"] == "extra"
    assert data["suggested_mapping"]["email"] == "email"
    assert data["suggested_mapping"]["email_status"] == "email_status"


def test_email_status_rating_added_at_and_update_sync_flow(client: TestClient):
    # 1. Initial import with default_rating=3 and Added dates
    csv1 = (
        "email;email_status;Lastname;name;Added\n"
        "alice@gmail.com;Active;Иванова;Алиса;2025-08-23 14:15:51\n"
        "bob@ukr.net;Active;Петров;Боб;2025-09-01 10:00:00\n"
    ).encode("utf-8")

    r1 = client.post(
        "/api/v1/files/upload",
        files={"file": ("export-3star.csv", io.BytesIO(csv1), "text/csv")},
    )
    assert r1.status_code == 200
    f1 = r1.json()
    assert f1["suggested_mapping"]["email_status"] == "email_status"
    assert f1["suggested_mapping"]["Added"] == "added_at"

    imp1 = client.post(
        f"/api/v1/files/{f1['file']['id']}/import",
        json={
            "column_mapping": f1["suggested_mapping"],
            "update_mode": "update_changed",
            "default_rating": 3,
        },
    )
    assert imp1.status_code == 200
    assert imp1.json()["imported_new"] == 2
    assert imp1.json()["updated_existing"] == 0

    # 2. Re-import results from mailing service: bob unsubscribed, alice upgraded to rating 5
    csv2 = (
        "email;email_status;rating;Added\n"
        "alice@gmail.com;Active;5;2026-01-01 00:00:00\n"
        "bob@ukr.net;Unsubscribed;1;2026-01-01 00:00:00\n"
    ).encode("utf-8")
    r2 = client.post(
        "/api/v1/files/upload",
        files={"file": ("campaign_result.csv", io.BytesIO(csv2), "text/csv")},
    )
    f2 = r2.json()
    imp2 = client.post(
        f"/api/v1/files/{f2['file']['id']}/import",
        json={
            "column_mapping": f2["suggested_mapping"],
            "update_mode": "update_changed",
        },
    )
    assert imp2.status_code == 200
    assert imp2.json()["imported_new"] == 0
    assert imp2.json()["updated_existing"] == 2

    # 3. Re-import the exact same file again -> 0 updated_existing!
    imp2_again = client.post(
        f"/api/v1/files/{f2['file']['id']}/import",
        json={
            "column_mapping": f2["suggested_mapping"],
            "update_mode": "update_changed",
        },
    )
    assert imp2_again.status_code == 200
    assert imp2_again.json()["updated_existing"] == 0

    # 4. Verify alice kept original added_at, updated rating to 5, and can_send filter works
    q_sendable = client.post(
        "/api/v1/customers/query",
        json={
            "filter_rules": {
                "match": "AND",
                "conditions": [
                    {"field": "can_send", "operator": "eq", "value": "yes"},
                    {"field": "rating", "operator": "gte", "value": 4},
                ],
            }
        },
    )
    assert q_sendable.status_code == 200
    items = q_sendable.json()["items"]
    assert len(items) == 1
    assert items[0]["email"] == "alice@gmail.com"
    assert items[0]["rating"] == 5
    assert items[0]["added_at"] == "2025-08-23 14:15:51"

    # 5. Verify stop-list filter finds bob
    q_stop = client.post(
        "/api/v1/customers/query",
        json={
            "filter_rules": {
                "match": "AND",
                "conditions": [
                    {"field": "can_send", "operator": "eq", "value": "no"},
                ],
            }
        },
    )
    assert q_stop.status_code == 200
    assert [x["email"] for x in q_stop.json()["items"]] == ["bob@ukr.net"]


def test_multi_tags_import_merge_filter_and_bulk_update(client: TestClient):
    csv1 = (
        "email;Tags\n"
        "u1@gmail.com;vip, киев\n"
        "u2@gmail.com;\n"
    ).encode("utf-8")

    r1 = client.post(
        "/api/v1/files/upload",
        files={"file": ("tagged.csv", io.BytesIO(csv1), "text/csv")},
    )
    f1 = r1.json()
    assert f1["suggested_mapping"]["Tags"] == "tags"

    imp1 = client.post(
        f"/api/v1/files/{f1['file']['id']}/import",
        json={
            "column_mapping": f1["suggested_mapping"],
            "default_tags": ["3star", "осень2026"],
        },
    )
    assert imp1.status_code == 200
    assert imp1.json()["imported_new"] == 2

    # Filter by tag 'vip'
    q_vip = client.post(
        "/api/v1/customers/query",
        json={
            "filter_rules": {
                "match": "AND",
                "conditions": [{"field": "tags", "operator": "contains", "value": "vip"}],
            }
        },
    )
    assert q_vip.status_code == 200
    assert q_vip.json()["total"] == 1
    assert set(q_vip.json()["items"][0]["tags"]) == {"vip", "киев", "3star", "осень2026"}

    # Bulk add & remove tags for all customers
    bulk = client.post(
        "/api/v1/customers/tags",
        json={"add_tags": ["акция", "проверен"], "remove_tags": ["3star"]},
    )
    assert bulk.status_code == 200
    assert bulk.json()["updated"] == 2

    q_all = client.post("/api/v1/customers/query", json={})
    for item in q_all.json()["items"]:
        assert "акция" in item["tags"]
        assert "проверен" in item["tags"]
        assert "3star" not in item["tags"]


def test_reset_default_tags_and_segment_target_total_limit(client: TestClient):
    # Import 5 users with different ratings and tag 'active' on first 3
    csv1 = (
        "email;rating\n"
        "a1@gmail.com;5\n"
        "a2@gmail.com;4\n"
        "a3@gmail.com;3\n"
        "a4@gmail.com;2\n"
        "a5@gmail.com;1\n"
    ).encode("utf-8")
    r1 = client.post("/api/v1/files/upload", files={"file": ("all.csv", io.BytesIO(csv1), "text/csv")})
    f1 = r1.json()
    client.post(
        f"/api/v1/files/{f1['file']['id']}/import",
        json={"column_mapping": f1["suggested_mapping"], "default_tags": ["active"]},
    )

    # Now re-import only a1 and a5 with reset_default_tags=True -> only a1 and a5 keep 'active'
    csv2 = "email\na1@gmail.com\na5@gmail.com\n".encode("utf-8")
    r2 = client.post("/api/v1/files/upload", files={"file": ("active_fresh.csv", io.BytesIO(csv2), "text/csv")})
    f2 = r2.json()
    client.post(
        f"/api/v1/files/{f2['file']['id']}/import",
        json={
            "column_mapping": f2["suggested_mapping"],
            "default_tags": ["active"],
            "reset_default_tags": True,
        },
    )

    q_act = client.post(
        "/api/v1/customers/query",
        json={"filter_rules": {"match": "AND", "conditions": [{"field": "tags", "operator": "contains", "value": "active"}]}},
    )
    assert {x["email"] for x in q_act.json()["items"]} == {"a1@gmail.com", "a5@gmail.com"}

    # Create segment of all users and a book, fill book to target_total=3 ordered by rating_desc -> a1(5), a2(4), a3(3)
    seg_all = client.post(
        "/api/v1/segments",
        json={"name": "Все", "description": "", "filter_rules": {"match": "AND", "conditions": []}},
    ).json()
    book = client.post("/api/v1/address-books", json={"name": "2026-12-25", "description": ""}).json()

    add1 = client.post(
        f"/api/v1/address-books/{book['id']}/customers/add-from-segment",
        json={"segment_id": seg_all["id"], "target_total": 3, "order_by": "rating_desc"},
    ).json()
    assert add1["added"] == 3
    assert add1["book"]["customers_count"] == 3

    book_items = client.get(f"/api/v1/address-books/{book['id']}/customers").json()["items"]
    assert {x["email"] for x in book_items} == {"a1@gmail.com", "a2@gmail.com", "a3@gmail.com"}

    # Calling again with target_total=4 adds exactly 1 more (a4 with rating 2)
    add2 = client.post(
        f"/api/v1/address-books/{book['id']}/customers/add-from-segment",
        json={"segment_id": seg_all["id"], "target_total": 4, "order_by": "rating_desc"},
    ).json()
    assert add2["added"] == 1
    assert add2["book"]["customers_count"] == 4

    # SendPulse config endpoint returns unconfigured initially
    sp_cfg = client.get("/api/v1/sendpulse/config")
    assert sp_cfg.status_code == 200
    assert sp_cfg.json()["configured"] is False


def test_domain_blacklist_and_whitelist_rules(client: TestClient):
    csv_data = (
        "email\n"
        "good@gmail.com\n"
        "good2@ukr.net\n"
        "fake@localhost.net\n"
        "ru1@mail.ru\n"
        "ru2@yandex.ru\n"
    ).encode("utf-8")
    up = client.post("/api/v1/files/upload", files={"file": ("doms.csv", io.BytesIO(csv_data), "text/csv")}).json()
    client.post(
        f"/api/v1/files/{up['file']['id']}/import",
        json={"column_mapping": up["suggested_mapping"]},
    )

    # Blacklist mode: block *.ru and localhost.net
    client.put("/api/v1/domains/mode", json={"mode": "blacklist"})
    client.post("/api/v1/domains/rules", json={"pattern": "*.ru", "rule_type": "block"})
    client.post("/api/v1/domains/rules", json={"pattern": "localhost.net", "rule_type": "block"})

    q_send = client.post(
        "/api/v1/customers/query",
        json={"filter_rules": {"match": "AND", "conditions": [{"field": "can_send", "operator": "eq", "value": "yes"}]}},
    ).json()
    assert {x["email"] for x in q_send["items"]} == {"good@gmail.com", "good2@ukr.net"}

    # Switch to whitelist mode: allow only gmail.com
    client.put("/api/v1/domains/mode", json={"mode": "whitelist"})
    client.post("/api/v1/domains/rules", json={"pattern": "gmail.com", "rule_type": "allow"})

    q_wl = client.post(
        "/api/v1/customers/query",
        json={"filter_rules": {"match": "AND", "conditions": [{"field": "can_send", "operator": "eq", "value": "yes"}]}},
    ).json()
    assert [x["email"] for x in q_wl["items"]] == ["good@gmail.com"]


def test_backup_download_strips_secrets_and_restore_works(client: TestClient):
    # Insert a customer and a fake SendPulse secret directly into DB
    c = client.app.state.container
    with c.db.session() as conn:
        c.settings_repo.set(conn, "sendpulse_client_secret", "super-secret-value")

    csv_data = b"email,first_name\nbackup@gmail.com,Test\n"
    up = client.post("/api/v1/files/upload", files={"file": ("b.csv", io.BytesIO(csv_data), "text/csv")}).json()
    client.post(f"/api/v1/files/{up['file']['id']}/import", json={"column_mapping": up["suggested_mapping"]})

    # Download backup and verify secret is NOT inside the downloaded bytes
    dl = client.get("/api/v1/backup/download")
    assert dl.status_code == 200
    assert b"super-secret-value" not in dl.content
    assert b"backup@gmail.com" in dl.content

    # Delete all customers, then restore from downloaded backup
    client.post("/api/v1/customers/delete-by-filter", json={})
    assert client.post("/api/v1/customers/query", json={}).json()["total"] == 0

    rest = client.post(
        "/api/v1/backup/restore",
        files={"file": ("backup.db", io.BytesIO(dl.content), "application/octet-stream")},
    )
    assert rest.status_code == 200, rest.text
    assert rest.json()["customers"] == 1

    # Local secret was preserved!
    with c.db.session() as conn:
        assert c.settings_repo.get(conn, "sendpulse_client_secret") == "super-secret-value"






