"""Package the native Java 26.3 data packs without converting or modifying their sources."""
import argparse
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
TARGET = [121, 0]


def files(root):
    meta = (root / "pack.mcmeta").read_bytes()
    doc = json.loads(meta)
    for section in [doc["pack"], *doc.get("overlays", {}).get("entries", [])]:
        if any(section.get(key) != TARGET for key in ("min_format", "max_format")):
            raise ValueError(f"{root} must target Java 26.3 only (121.0)")
    yield "pack.mcmeta", meta
    folders = [root / "data"]
    for entry in doc.get("overlays", {}).get("entries", []):
        name = entry["directory"]
        if name in ("", ".", "..") or Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError(f"Invalid pack overlay name {name!r}")
        folders.append(root / name / "data")
    for folder in folders:
        if not folder.is_dir() or not folder.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Missing or external data directory at {folder}")
        for path in sorted(folder.rglob("*")):
            if not path.is_file():
                continue
            if not path.resolve().is_relative_to(folder.resolve()):
                raise ValueError(f"External file {path}")
            data = path.read_bytes()
            if path.suffix == ".json":
                json.loads(data)
            yield path.relative_to(root).as_posix(), data


def export(root, destination):
    if destination.exists():
        raise FileExistsError(destination)
    if destination.suffix != ".zip" or destination.resolve().is_relative_to(root.resolve()):
        raise ValueError("Choose a .zip path outside the source data pack")
    # Finish validation before opening the destination for writing.
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in files(root):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with destination.open("xb") as stream:
        stream.write(buffer.getbuffer())
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="Output directory outside the live save")
    parser.add_argument("--fast-motion", type=Path, help="Also export this installed FastMotion copy")
    parser.add_argument("--dc", type=Path, help="Also export dc with its active overlay")
    args = parser.parse_args()
    if args.fast_motion and not (args.fast_motion / "data/motion/function/apply_scoreboard.mcfunction").is_file():
        parser.error("Expected the local FastMotion dependency")
    if args.dc and not (args.dc / "data/dc").is_dir():
        parser.error("Expected the local dc dependency")
    print(export(ROOT, args.out / "IslandEscape-26.3.zip"))
    if args.fast_motion:
        print(export(args.fast_motion, args.out / "FastMotion-26.3.zip"))
    if args.dc:
        print(export(args.dc, args.out / "dc-26.3.zip"))


if __name__ == "__main__":
    main()
