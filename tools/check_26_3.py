"""Load the release ZIPs with Java 26.3's vanilla GameTest runner in a fresh directory."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

PROBE = Path(__file__).resolve().parents[1] / "tests/probe_26_3.mcfunction"
EXPECTED = "begin load start repair signal_100 helicopter single_settle restart abort loot_tags end".split()


def classpath(version):
    jar = version / (version.name + ".jar")
    with ZipFile(jar) as archive:
        if json.loads(archive.read("version.json"))["id"] != "26.3":
            raise ValueError("Expected Minecraft Java Edition 26.3")
    config = json.loads((version / (version.name + ".json")).read_bytes())
    library = version.parents[1] / "libraries"
    paths = [jar]
    for dep in config["libraries"]:
        artifact = dep.get("downloads", {}).get("artifact", {}).get("path")
        if artifact and (library / artifact).is_file():
            paths.append(library / artifact)
    return os.pathsep.join(p.as_posix() for p in paths)


def probe(directory):
    # This pack is created only inside the temporary GameTest folder, never in release ZIPs.
    target = directory / "IE26Probe"
    tags = target / "data/minecraft/tags/function"
    functions = target / "data/ie_check/function"
    tags.mkdir(parents=True)
    functions.mkdir(parents=True)
    (target / "pack.mcmeta").write_text(
        '{"pack":{"description":"IE26 probe","min_format":121,"max_format":121}}', "utf8")
    (tags / "tick.json").write_text('{"values":["ie_check:tick"]}', "utf8")
    (functions / "tick.mcfunction").write_text(
        "execute unless data storage ie_check:verify ran run function ie_check:run\n", "utf8")
    shutil.copyfile(PROBE, functions / "run.mcfunction")


def run(java, version, packs):
    names = ["IslandEscape-26.3.zip", "FastMotion-26.3.zip", "dc-26.3.zip"]
    with tempfile.TemporaryDirectory(prefix="ie26-gametest-") as temp:
        work = Path(temp)
        fresh = work / "packs"
        probe(fresh)
        for name in names:
            shutil.copyfile(packs / name, fresh / name)
        advancement_ids = set()
        for name in names:
            with ZipFile(fresh / name) as archive:
                for member in archive.namelist():
                    if "/advancement/" in member and member.endswith(".json"):
                        advancement_ids.add(member.split("data/", 1)[-1])
        advances = len(advancement_ids)
        (work / "options.txt").write_text(
            '-Xmx1600m\n-Dfile.encoding=UTF-8\n-Duser.language=en\n-Duser.country=US\n'
            '--enable-native-access=ALL-UNNAMED\n-cp "' + classpath(version) + '"\n', "utf8")
        # --universe replaces its destination. Only ever pass a fresh, private path.
        result = subprocess.run([
            str(java), "@options.txt", "net.minecraft.gametest.Main",
            "--universe", "empty", "--packs", str(fresh), "--tests", "minecraft:always_pass",
        ], cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        log = result.stdout.decode("utf8", "replace").replace("\r", "")
        events = re.findall(r"\[IE26\] (\w+)", log)
        loaded = all(f"Included zip pack {name}" in log for name in names)
        if (result.returncode or not loaded or not advances or f"Loaded {advances} advancements" not in log
                or "/ERROR]" in log or "/FATAL]" in log or events != EXPECTED):
            print(log)
            raise SystemExit(f"26.3 GameTest failed. Events: {events}")
        for line in log.splitlines():
            if "/WARN]" in line or line.startswith("WARNING:"):
                print(line)
        print(f"26.3 GameTest: {advances} advancements. Verified events: {' -> '.join(events)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--java", type=Path, required=True, help="Java 25 executable")
    p.add_argument("--version-dir", type=Path, required=True, help="Installed versions/<id> directory")
    p.add_argument("--packs", type=Path, required=True, help="Directory of all three 26.3 release ZIPs")
    args = p.parse_args()
    run(args.java.resolve(), args.version_dir.resolve(), args.packs.resolve())
