"""Typer CLI entry point for Hotstore."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from .collectors import example_html, example_rss, mock  # noqa: F401  Ensure registration
from .config import AppConfig, load_app_config
from .indexing.fts import FTSIndexer
from .indexing.vectors import VectorIndexer
from .pipelines.bronze import BronzeCollector
from .pipelines.gold import GoldBuilder
from .pipelines.retag import RetagPipeline
from .pipelines.silver import SilverBuilder
from .pipelines.validate import Validator
from .utils.datetime import utc_now
from .utils.io import ensure_dir
from .utils.logging import configure_logging
from .utils.meta import write_run_meta
from .utils.state import StateStore

app = typer.Typer(add_completion=False)
console = Console()


def build_app_config(config_dir: Path, output_dir: Optional[Path]) -> AppConfig:
    return load_app_config(config_dir, output_dir)


def parse_date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)


def expand_days(start: datetime, end: datetime) -> list[str]:
    rng = pd.date_range(start=start, end=end, freq="D")
    return [dt.strftime("%Y-%m-%d") for dt in rng]


def parse_weights(weights: str) -> tuple[float, float, float]:
    parts = [float(part.strip()) for part in weights.split(",")]
    if len(parts) != 3:
        raise ValueError("weights must have exactly three comma separated values")
    return tuple(parts)  # type: ignore[return-value]


@app.command()
def crawl(
    config_dir: Path = typer.Option(Path("config"), help="Configuration directory"),
    output_dir: Optional[Path] = typer.Option(None, help="Output root directory"),
    sources: list[str] = typer.Option(["all"], help="Source IDs to run"),
    top_k: Optional[int] = typer.Option(None, help="Override top-k"),
    allow_summary_fetch: bool = typer.Option(False, help="Allow summary fetching at crawl time"),
) -> None:
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    state_store = StateStore(app_config.output_dir / "meta" / "state.sqlite")
    bronze = BronzeCollector(app_config, state_store)
    result = bronze.run(sources, top_k, allow_summary_fetch)
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "crawl", result["stats"], True)
    table = Table(title="Crawl Summary")
    table.add_column("Metric")
    table.add_column("Value")
    for key, value in result["stats"].items():
        table.add_row(key, str(value))
    console.print(table)


@app.command("to-silver")
def to_silver(
    date: str = typer.Option(..., help="Date partition to process (YYYY-MM-DD)"),
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    builder = SilverBuilder(app_config)
    result = builder.run(date)
    stats = {"records": len(result["records"]), "output": result["output"]}
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "to-silver", stats, True)
    console.print(f"Silver records written to {result['output']}")


@app.command("to-gold")
def to_gold(
    date_range: str = typer.Option(..., help="Range in YYYY-MM-DD:YYYY-MM-DD"),
    weights: str = typer.Option("0.6,0.3,0.1", help="Weights for rank,freq,hot"),
    cluster_threshold: float = typer.Option(0.88, help="Clustering threshold"),
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    start_str, end_str = date_range.split(":")
    start = parse_date(start_str)
    end = parse_date(end_str)
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    builder = GoldBuilder(app_config)
    result = builder.run(start, end, parse_weights(weights), cluster_threshold)
    stats = {
        "items": len(result["items"]),
        "topics": len(result["topics"]),
        "items_path": result["items_path"],
        "topics_path": result["topics_path"],
    }
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "to-gold", stats, True)
    console.print("Gold metrics computed")


@app.command()
def retag(
    date_range: str = typer.Option(..., help="Range in YYYY-MM-DD:YYYY-MM-DD"),
    keywords_file: Path = typer.Option(Path("config/keywords.yaml")),
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    start_str, end_str = date_range.split(":")
    start = parse_date(start_str)
    end = parse_date(end_str)
    days = expand_days(start, end)
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    pipeline = RetagPipeline(app_config, keywords_file)
    paths = pipeline.run(days)
    stats = {"files": len(paths), "version": pipeline.keywords_cfg.content_hash}
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "retag", stats, True)
    console.print(f"Retagged files: {len(paths)}")


@app.command("reindex-fts")
def reindex_fts(
    date_range: str = typer.Option(..., help="Range in YYYY-MM-DD:YYYY-MM-DD"),
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    start_str, end_str = date_range.split(":")
    start = parse_date(start_str)
    end = parse_date(end_str)
    days = expand_days(start, end)
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    indexer = FTSIndexer(app_config, app_config.output_dir / "meta" / "fts.sqlite")
    indexer.build(days)
    stats = {"days": len(days), "db": str(indexer.db_path)}
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "reindex-fts", stats, True)
    console.print("FTS index rebuilt")


@app.command("reindex-vectors")
def reindex_vectors(
    date_range: str = typer.Option(..., help="Range in YYYY-MM-DD:YYYY-MM-DD"),
    embedder_name: str = typer.Option("none", help="Embedding model name"),
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    start_str, end_str = date_range.split(":")
    start = parse_date(start_str)
    end = parse_date(end_str)
    days = expand_days(start, end)
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    indexer = VectorIndexer(app_config, app_config.output_dir / "meta" / "vector_index.json")
    indexer.build(days, embedder_name)
    stats = {"days": len(days), "embedder": embedder_name}
    meta_dir = ensure_dir(app_config.output_dir / "meta")
    write_run_meta(meta_dir, "reindex-vectors", stats, True)
    console.print("Vector index metadata updated")


@app.command()
def validate(
    config_dir: Path = typer.Option(Path("config")),
    output_dir: Optional[Path] = typer.Option(None),
) -> None:
    app_config = build_app_config(config_dir, output_dir)
    configure_logging()
    validator = Validator(app_config)
    report = validator.validate_latest()
    table = Table(title="Validation Report")
    table.add_column("Key")
    table.add_column("Value")
    for key, value in report.items():
        table.add_row(key, str(value))
    console.print(table)


if __name__ == "__main__":  # pragma: no cover
    app()
