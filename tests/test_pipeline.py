"""End-to-end: synthetic query outputs -> analysis -> figures, reports, README block, dashboard."""
import pytest

from src import build
from src.analysis import load, summarize
from src.report import END, START


def test_summary_metrics_are_consistent(synthetic_data_dir):
    s = summarize(load(synthetic_data_dir))
    f = s.funnel
    assert list(f["step"]) == ["Session", "View item", "Add to cart", "Begin checkout", "Purchase"]
    assert (f["sessions"].diff().dropna() <= 0).all(), "funnel counts must not increase"
    assert 0 < f["pct_of_start"].iloc[-1] < 1
    assert s.leak["step"] in {"Add to cart", "Begin checkout", "Purchase"}
    assert s.device_test is not None and s.device_test.labels == ("desktop", "mobile")
    assert set(s.devices["segment_value"]) >= {"desktop", "mobile"}
    # cohort week-0 retention is 1 by definition, so it is the diagonal anchor
    assert (s.retention[0] == 1).all()
    assert len(s.products["browse_not_buy"]) == 8


def test_missing_data_gives_helpful_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="make extract"):
        load(tmp_path)


def test_build_writes_every_output(synthetic_data_dir, tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(f"# Title\n\n{START}\nplaceholder\n{END}\n\nmore text\n")
    out = build.run(synthetic_data_dir, tmp_path / "reports", tmp_path / "docs", readme)

    assert len(out["figures"]) == 8 and all(p.stat().st_size > 10_000 for p in out["figures"])
    findings = out["findings"].read_text()
    for heading in ["## Key findings", "## 2. Purchase funnel", "## 7. Retention", "## Recommendations", "## Caveats"]:
        assert heading in findings
    assert "nan" not in findings.lower().replace("financ", "")
    assert "## What I recommend" in out["memo"].read_text()

    text = readme.read_text()
    assert "placeholder" not in text and "more text" in text and text.count(START) == 1
    assert "plotly" in out["dashboard"].read_text().lower()
