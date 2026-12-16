import json

from src import eval_style
from src.features import load_features


def test_style_report_splits_sure_and_hesitant_cases():
    df = load_features()
    cases = json.loads(eval_style.CASES_PATH.read_text())[:4]
    for i, c in enumerate(cases):  # annotation = style calculé : le plateau complet doit faire 100 %
        r = eval_style._board_row(df, c)
        c["annotation"] = {"strategie": r["strategy"], "degats": r["carry_damage"],
                           "confiance": "sûr" if i < 3 else "hésitant"}
    out = eval_style.evaluate(cases, df)
    assert "| plateau complet (unités, étoiles, objets, niveau) — tous (4) | 100 % | 100 % | 100 % |" in out
    assert "— sûrs (3) |" in out and "(hésitant)" in out
