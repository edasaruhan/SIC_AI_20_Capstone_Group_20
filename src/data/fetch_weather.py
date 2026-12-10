"""Download hourly historical weather (ERA5 reanalysis archive) from Open-Meteo.

One Parquet file per region defined in config/config.yaml (no API key needed).

Usage:
    python -m src.data.fetch_weather
    python -m src.data.fetch_weather --source historical_forecast
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
import requests
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"


def fetch_region(url: str, lat: float, lon: float, start: str, end: str,
                 variables: list[str], timezone: str, retries: int = 3) -> pd.DataFrame:
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(variables),
        "timezone": timezone,
    }
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=120)
            resp.raise_for_status()
            hourly = resp.json()["hourly"]
            df = pd.DataFrame(hourly)
            df["time"] = pd.to_datetime(df["time"]).dt.tz_localize(timezone)
            return df.rename(columns={"time": "date"})
        except Exception as exc:
            if attempt == retries:
                raise
            print(f"  ! request failed ({exc}); retrying in {10 * attempt}s")
            time.sleep(10 * attempt)
    raise RuntimeError("unreachable")


def main() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=config["data"]["date_range"]["start_date"])
    parser.add_argument("--end", default=config["data"]["date_range"]["end_date"])
    parser.add_argument("--source", choices=["archive", "historical_forecast"], default="archive")
    args = parser.parse_args()

    om = config["open_meteo"]
    url = om["archive_url"] if args.source == "archive" else om["historical_forecast_url"]
    out_dir = ROOT / config["data"]["weather_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    for name, region in config["weather_regions"].items():
        out_path = out_dir / f"{args.source}_{name}_{args.start}_{args.end}.parquet"
        if out_path.exists():
            print(f"= {name} cached")
            continue
        df = fetch_region(url, region["latitude"], region["longitude"], args.start, args.end,
                          om["hourly_variables"], config["project"]["timezone"])
        df.to_parquet(out_path, index=False)
        print(f"+ {name} ({region['role']}): {len(df)} rows, "
              f"{int(df.isna().sum().sum())} missing values -> {out_path.relative_to(ROOT)}")
        time.sleep(2)


if __name__ == "__main__":
    main()
