from src.db import assign_patches, connect, insert_match, load_raw, parse_patch

FAKE = {
    "metadata": {"match_id": "EUW1_1"},
    "info": {
        "game_version": "Linux Version 16.3.712.1234 (Feb 1 2026/12:00:00) [PUBLIC] <Releases/16.3>",
        "game_datetime": 1_700_000_000_000,
        "game_length": 2100.5,
        "queue_id": 1100,
        "tft_set_number": 16,
        "participants": [
            {
                "puuid": f"p{i}",
                "placement": i,
                "level": 8,
                "gold_left": 3,
                "last_round": 30,
                "units": [{"character_id": "TFT16_Ahri", "tier": 2, "rarity": 4,
                           "itemNames": ["TFT_Item_JeweledGauntlet"]}],
                "traits": [{"name": "TFT16_Arcana", "num_units": 4, "style": 2,
                            "tier_current": 2, "tier_total": 3}],
            }
            for i in range(1, 9)
        ],
    },
}


def test_parse_patch():
    assert parse_patch(FAKE["info"]["game_version"]) == "16.3"
    assert parse_patch("Version 15.24.1 (x)") == "15.24"
    assert parse_patch(None) is None


def test_insert_is_idempotent(tmp_path):
    conn = connect(tmp_path / "t.db")
    insert_match(conn, FAKE)
    insert_match(conn, FAKE)
    assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 8
    assert conn.execute("SELECT COUNT(*) FROM units").fetchone()[0] == 8
    assert conn.execute("SELECT patch FROM matches").fetchone()[0] == "16.3"
    assert conn.execute("SELECT status FROM match_queue").fetchone()[0] == "done"
    assert load_raw(conn, "EUW1_1") == FAKE


def test_assign_patches(tmp_path):
    import json
    conn = connect(tmp_path / "t.db")
    insert_match(conn, FAKE)  # 2023-11-14
    f = tmp_path / "patches.json"
    f.write_text(json.dumps({"x.1": "2023-11-01", "x.2": "2023-11-20"}))
    assert assign_patches(conn, f) == 1
    assert conn.execute("SELECT patch FROM matches").fetchone()[0] == "x.1"


def test_patch_of_skips_release_day():
    from src.db import patch_of
    day = 24 * 3600 * 1000
    starts = [(0, "19.1"), (10 * day, "19.2")]
    assert patch_of(5 * day, starts) == "19.1"
    assert patch_of(10 * day + 3600_000, starts) == "19.2"
    assert patch_of(10 * day + 3600_000, starts, skip_release_day=True) is None
    assert patch_of(11 * day + 1, starts, skip_release_day=True) == "19.2"
    assert patch_of(3600_000, starts, skip_release_day=True) == "19.1"  # premier patch connu : pas de coupure
