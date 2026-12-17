import pytest

from benchmarks.paired import compare


def test_matched_measurements():
    rows = [
        dict(
            machine="unit",
            mode="typed",
            task="click",
            trial=str(i),
            system=s,
            elapsed_ms=str(n),
            verified=v,
        )
        for i, s, n, v in [
            (1, "VYOM", 30, "yes"),
            (1, "Skydive", 15, "yes"),
            (2, "VYOM", 50, "no"),
            (2, "Skydive", 60, "yes"),
        ]
    ]
    report = compare(rows)[0]
    assert report["VYOM"]["verified"] == 1 and report["Skydive"]["verified"] == 2
    assert report["jointly_verified"] == 1 and report["skydive_over_vyom_median"] == 0.5
    for invalid in (
        rows[:-1],
        rows + rows,
        [],
        [dict(rows[0], elapsed_ms="nan"), rows[1]],
    ):
        with pytest.raises(ValueError):
            compare(invalid)
