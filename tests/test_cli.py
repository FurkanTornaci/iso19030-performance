"""The command line, the ship register and the templates, on the synthetic example in the repository."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from iso19030 import registry
from iso19030 import schema as s
from iso19030.cli import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def home(monkeypatch):
    monkeypatch.setenv("ISO19030_HOME", str(ROOT))
    return ROOT


def test_template_files_cover_every_column():
    header = (ROOT / "templates/ship_data_template.csv").read_text().splitlines()[0].split(",")
    assert header == s.TEMPLATE_COLUMNS
    guide = (ROOT / "templates/DATA_FORMAT.md").read_text()
    for name in s.TEMPLATE_COLUMNS:
        assert f"`{name}`" in guide, name


def test_example_data_follow_the_template(home):
    path = registry.data_path("example_tanker")
    assert path is not None and path.name == "example_tanker.csv.gz"
    head = pd.read_csv(path, nrows=1000)
    assert list(head.columns) == s.TEMPLATE_COLUMNS


def test_register_finds_the_example(home, capsys):
    assert registry.find_vessel("Example_Tanker") == ROOT / "vessels/example_tanker.yaml"
    assert main(["vessels"]) == 0
    assert "example_tanker" in capsys.readouterr().out


def test_unknown_ship_points_to_the_template(home):
    with pytest.raises(SystemExit, match="vessel_template"):
        main(["check", "no_such_ship"])


def test_new_ship_from_the_template(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ISO19030_HOME", str(tmp_path))
    assert main(["new", "My_Ship"]) == 0
    assert (tmp_path / "vessels/my_ship.yaml").is_file()
    assert "data/my_ship.csv" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="exists"):
        main(["new", "my_ship"])


def test_check_and_run_on_two_months_of_the_example(home, tmp_path, capsys):
    window = ["--start", "2024-01-01", "--end", "2024-03-01"]
    assert main(["check", "example_tanker", *window]) == 0
    assert "ready" in capsys.readouterr().out
    out = tmp_path / "out"
    assert main(["run", "example_tanker", *window, "--out", str(out), "--bootstrap", "0"]) == 0
    info = json.loads((out / "run.json").read_text())
    assert info["curve_by_condition"]
    assert any("Sampling interval" in d for d in info["deviations"])
    daily = pd.read_csv(out / "daily_values.csv")
    # The sample starts days after out-docking with a clean hull: speed loss near 0, within the noise of
    # the ballast curve offset, waves and fouling of the first weeks.
    assert -2.0 < daily["speed_loss"].mean() < 1.0
    assert (out / "report.html").is_file() and (out / "figures/speed_loss.png").is_file()
