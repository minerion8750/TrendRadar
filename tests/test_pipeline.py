from datetime import UTC, datetime
from pathlib import Path

from hotstore.config import load_app_config
from hotstore.pipelines.bronze import BronzeCollector
from hotstore.pipelines.gold import GoldBuilder
from hotstore.pipelines.silver import SilverBuilder
from hotstore.pipelines.validate import Validator
from hotstore.utils.state import StateStore


def test_full_pipeline(tmp_path):
    config_dir = Path(__file__).resolve().parents[1] / "configs"
    output_dir = tmp_path / "output"
    app_config = load_app_config(config_dir, output_dir)

    state_store = StateStore(output_dir / "meta" / "state.sqlite")
    bronze = BronzeCollector(app_config, state_store)
    result = bronze.run(["mock-default", "example-rss", "example-html"], None, False)

    assert result["stats"]["written"] >= 4
    records = result["records"]
    assert any(rec.is_new for rec in records)

    day = records[0].fetch_time.strftime("%Y-%m-%d")
    silver_builder = SilverBuilder(app_config)
    silver_result = silver_builder.run(day)
    assert Path(silver_result["output"]).exists()

    start = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=UTC)
    gold_builder = GoldBuilder(app_config)
    gold_result = gold_builder.run(start, start, (0.6, 0.3, 0.1), 0.88)
    assert Path(gold_result["items_path"]).exists()
    assert Path(gold_result["topics_path"]).exists()
    assert len(gold_result["items"]) >= 1

    validator = Validator(app_config)
    report = validator.validate_latest()
    assert report["status"] == "ok"
