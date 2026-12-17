#!/bin/sh
# Builds what hitchhiking-rides draws: the Hitchhiking Rides Dataset (Hitchwiki, on Hugging Face),
# every ride people logged on hitchwiki.org, hitchmap.com, liftershalte.info, maps.hitchwiki.org
# and triphopping.com since 2005, about 87,000, one row per ride:
#
#   rides.parquet   where the hitchhiker stood (exact) and when, how long they waited, how they
#                   asked (sign, thumb, asking), the rating they gave the spot (1 to 5), whether they
#                   gave up, where the ride took them when they said so (often only roughly), the
#                   country of the spot and the comment they left. ODbL (Hitchwiki), the comments
#                   partly CC BY-SA 4.0 (hitchwiki.org).
#
# The dataset is updated weekly on Hugging Face; this script takes its latest version, so run it
# again to catch up. One download of about 11 MB plus Natural Earth's 1:50m countries (public
# domain, version 5.1.2), not kept. The gateway serves the file at
# http://feeds/datasets/hitchhiking/rides.parquet; nothing to restart.
#
# Needs curl and unzip; DuckDB installs its json and spatial extensions the first time.
set -eu
cd "$(dirname "$0")"
here=$(pwd)
DUCKDB_VERSION=1.5.4
RIDES=https://huggingface.co/datasets/Hitchwiki/hitchhiking-rides-dataset/resolve/main/rides.parquet
LAND=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/ne_50m_admin_0_countries.geojson

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

case $(uname -m) in
  x86_64) arch=amd64 ;;
  aarch64 | arm64) arch=arm64 ;;
  *) echo "No DuckDB CLI for $(uname -m)" >&2; exit 1 ;;
esac
echo "DuckDB $DUCKDB_VERSION ..."
curl -fsSL -o "$work/duckdb.zip" "https://github.com/duckdb/duckdb/releases/download/v$DUCKDB_VERSION/duckdb_cli-linux-$arch.zip"
unzip -q "$work/duckdb.zip" -d "$work"

echo "Hitchhiking rides ..."
curl -fsSL -o "$work/source.parquet" "$RIDES"
echo "Natural Earth countries ..."
curl -fsSL -o "$work/countries.geojson" "$LAND"
(cd "$work" && "$work/duckdb" -bail -c ".read '$here/build.sql'")

mv "$work/rides.parquet" "$here/rides.parquet.tmp" && mv "$here/rides.parquet.tmp" "$here/rides.parquet"
echo "Done: $here/rides.parquet"
