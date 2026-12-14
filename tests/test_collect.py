import copy

from tqdm import tqdm

from src.collect import download_pending, enqueue_ids
from src.db import connect
from tests.test_db import FAKE


def make(mid, queue=1100, patch="16.3"):
    d = copy.deepcopy(FAKE)
    d["metadata"]["match_id"] = mid
    d["info"]["queue_id"] = queue
    d["info"]["game_version"] = f"Version {patch}.1 <Releases/{patch}>"
    return d


class FakeClient:
    def __init__(self, matches):
        self.matches = matches
        self.calls = []
        self.n_requests = self.n_429 = 0

    def match_ids(self, puuid, count=20):
        return list(self.matches)

    def match(self, mid):
        self.calls.append(mid)
        return self.matches.get(mid)


def test_collect_filters_stops_and_resumes(tmp_path):
    conn = connect(tmp_path / "t.db")
    conn.execute("INSERT INTO players(puuid) VALUES ('p')")
    ms = {"A": make("A"), "B": make("B", queue=1090), "C": make("C", patch="16.2"),
          "D": make("D"), "E": make("E"), "F": None}
    client = FakeClient(ms)
    assert enqueue_ids(client, conn, "p", 20) == 6

    bar = tqdm(total=2, disable=True)
    patch = download_pending(client, conn, bar, "auto")
    assert patch == "16.3" and bar.n == 2          # s'arrête dès 2 parties du patch
    status = dict(conn.execute("SELECT match_id, status FROM match_queue"))
    assert status["B"] == "skipped"                 # pas classé
    assert status["C"] == "done"                    # ancien patch gardé mais non compté

    # reprise : seules les parties encore 'pending' sont demandées
    before = list(client.calls)
    bar2 = tqdm(total=10, disable=True)
    download_pending(client, conn, bar2, "auto")
    assert set(client.calls[len(before):]) == {m for m, s in status.items() if s == "pending"}
    assert dict(conn.execute("SELECT match_id, status FROM match_queue"))["F"] == "skipped"
