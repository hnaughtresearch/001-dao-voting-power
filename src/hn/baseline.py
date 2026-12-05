"""Stage S0 · Freeze the v1 baseline. Offline: no RPC, no HyperSync, nothing is modified.

  python -m hn baseline            # hash every file, snapshot derived outputs, measure votes
  python -m hn baseline --verify   # re-hash and compare with the stored manifest

Writes
  results/baseline_v1/manifest_files.csv   path, bytes, sha256 of every file under data/, config/,
                                           results/collection/, config.yaml, research_design.md, src/
  results/baseline_v1/baseline.json        git commit, totals, snapshot location, manifest sha256
  results/baseline_v1/votes_v1_set.csv     zero-weight and repeated votes in data/processed/votes.parquet
  data/baselines/v1/...                    copy of the derived outputs (outside Git; raw pages and
                                           per-governor logs are not copied: they are immutable or
                                           re-derivable, and their hashes are in the manifest)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "baseline_v1"
SNAP = ROOT / "data" / "baselines" / "v1"
HASHED = ["data", "config", "results/collection", "config.yaml", "research_design.md", "src"]
SKIP_PARTS = {"__pycache__", "baselines"}
# Derived outputs copied into the snapshot (small; the raw scan is never copied).
COPY = ["data/processed", "config", "config.yaml", "results/collection", "research_design.md"]
COPY_INTERIM = ("views.jsonl.gz", "manifest.json", "split.json")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _files() -> list[Path]:
    out = []
    for item in HASHED:
        p = ROOT / item
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += [f for f in p.rglob("*") if f.is_file() and not SKIP_PARTS & set(f.relative_to(ROOT).parts)]
    return sorted(out)


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _git(*args: str) -> str | None:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None


def hash_all() -> pd.DataFrame:
    rows = []
    files = _files()
    for i, f in enumerate(files, 1):
        rows.append({"path": _rel(f), "bytes": f.stat().st_size, "sha256": sha256(f)})
        if i % 200 == 0 or i == len(files):
            print(f"  hashed {i}/{len(files)}", end="\r")
    print()
    return pd.DataFrame(rows)


def snapshot() -> int:
    n = 0
    for item in COPY:
        src = ROOT / item
        if src.is_file():
            dst = SNAP / item
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            n += 1
        elif src.is_dir():
            for f in src.rglob("*"):
                if f.is_file() and "__pycache__" not in f.parts:
                    dst = SNAP / _rel(f)
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, dst)
                    n += 1
    for f in (ROOT / "data" / "interim").glob("*/0x*/*"):
        if f.name in COPY_INTERIM:
            dst = SNAP / _rel(f)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
            n += 1
    return n


def vote_quality_v1_set() -> pd.DataFrame:
    """Zero-weight and repeated (voter, proposal) votes in the v1 analysed vote table."""
    p = ROOT / "data" / "processed" / "votes.parquet"
    if not p.exists():
        return pd.DataFrame()
    v = pd.read_parquet(p, columns=["chain", "governor", "proposal_id", "voter", "weight", "event"])
    v["zero"] = v.weight.astype(str) == "0"
    pair = v.groupby(["chain", "governor", "proposal_id", "voter"]).size()
    rep = pair[pair > 1].groupby(level=[0, 1]).agg(repeated_pairs="size", repeated_events="sum")
    g = v.groupby(["chain", "governor"]).agg(vote_events=("voter", "size"), zero_weight_events=("zero", "sum"))
    g["distinct_voter_proposal_pairs"] = pair.groupby(level=[0, 1]).size()
    g = g.join(rep).fillna({"repeated_pairs": 0, "repeated_events": 0})
    ev = v.groupby(["chain", "governor", "event"]).size().unstack(fill_value=0)
    return g.join(ev).reset_index()


def run(verify: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    man_p = OUT / "manifest_files.csv"
    if verify:
        if not man_p.exists():
            raise SystemExit("no baseline manifest: run `hn baseline` first")
        old = pd.read_csv(man_p)
        now = hash_all()
        m = old.merge(now, on="path", how="outer", suffixes=("_v1", "_now"), indicator=True)
        changed = m[(m._merge == "both") & (m.sha256_v1 != m.sha256_now)]
        missing = m[m._merge == "left_only"]
        added = m[m._merge == "right_only"]
        print(f"unchanged {int(((m._merge == 'both') & (m.sha256_v1 == m.sha256_now)).sum())}, "
              f"changed {len(changed)}, missing {len(missing)}, new {len(added)}")
        for _, r in pd.concat([changed, missing]).iterrows():
            print(f"  {r._merge:>10}  {r.path}")
        return

    if man_p.exists():
        raise SystemExit("baseline already frozen (results/baseline_v1/manifest_files.csv). "
                         "Use --verify; never overwrite a frozen baseline.")
    print("S0 · hashing files …")
    man = hash_all()
    man.to_csv(man_p, index=False)
    print("S0 · copying derived outputs to data/baselines/v1 …")
    n_copied = snapshot()
    print("S0 · measuring zero-weight and repeated votes in the v1 vote table …")
    vq = vote_quality_v1_set()
    vq.to_csv(OUT / "votes_v1_set.csv", index=False)

    top = man.path.str.split("/").str[:3].str.join("/")
    by_dir = man.assign(top=top).groupby("top").agg(files=("path", "size"), bytes=("bytes", "sum"))
    by_dir.to_csv(OUT / "manifest_by_folder.csv")
    info = {
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_dirty_files": (_git("status", "--porcelain") or "").count("\n") + bool(_git("status", "--porcelain")),
        "n_files": len(man), "bytes": int(man.bytes.sum()),
        "manifest_sha256": sha256(man_p),
        "snapshot_dir": "data/baselines/v1", "snapshot_files": n_copied,
        "raw_manifests": sorted(p for p in man.path if p.startswith("data/raw/") and p.endswith(".json")),
        "votes_v1_set": {k: int(vq[k].sum()) for k in
                         ("vote_events", "zero_weight_events", "repeated_pairs", "repeated_events")} if len(vq) else None,
    }
    (OUT / "baseline.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({k: v for k, v in info.items() if k != "raw_manifests"}, indent=1))
