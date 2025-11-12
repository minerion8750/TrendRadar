from pathlib import Path

from hotstore.collectors.base import create_collector
from hotstore.config import load_app_config


def test_example_collectors(tmp_path):
    config_dir = Path(__file__).resolve().parents[1] / "configs"
    app_config = load_app_config(config_dir, tmp_path / "output")

    rss_cfg = next(src for src in app_config.sources.sources if src.type == "example_rss")
    html_cfg = next(src for src in app_config.sources.sources if src.type == "example_html")

    rss_collector = create_collector(rss_cfg.type, rss_cfg.options)
    html_collector = create_collector(html_cfg.type, html_cfg.options)

    rss_items = rss_collector.fetch(10)
    html_items = html_collector.fetch(10)

    assert len(rss_items) == 2
    assert rss_items[0].title.startswith("Sample RSS")
    assert len(html_items) == 3
    assert html_items[0].rank == 1
