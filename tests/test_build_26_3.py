"""Exercise the actual release ZIP, never an installed world."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tools import build_26_3 as build


class Build26Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = tempfile.TemporaryDirectory()
        cls.addClassCleanup(out.cleanup)
        cls.archive = build.export(build.ROOT, Path(out.name) / "island.zip")
        cls.z = ZipFile(cls.archive)
        cls.addClassCleanup(cls.z.close)

    def document(self, name):
        return json.loads(self.z.read("data/" + name + ".json"))

    def test_pack_is_complete_and_source_is_unchanged(self):
        paths = {p.relative_to(build.ROOT).as_posix()
                 for p in (build.ROOT / "data").rglob("*") if p.is_file()}
        self.assertEqual(paths | {"pack.mcmeta"}, set(self.z.namelist()))
        self.assertIsNone(self.z.testzip())
        meta = json.loads(self.z.read("pack.mcmeta"))
        self.assertEqual(self.z.read("pack.mcmeta"), (build.ROOT / "pack.mcmeta").read_bytes())
        self.assertIn("filter", meta)
        for key in ("min_format", "max_format"):
            self.assertEqual(meta["pack"][key], [121, 0])
        for name in paths:
            if name.endswith(".json"):
                json.loads(self.z.read(name))
            self.assertEqual(self.z.read(name), (build.ROOT / name).read_bytes(), name)

    def test_advancement_subjects_and_tag_conjunctions(self):
        def conditions(path):
            doc = self.document(path)
            return next(iter(doc["criteria"].values()))["conditions"]

        jam = conditions("skill/advancement/radio/jam/use")["player"]
        self.assertEqual(jam["type"], "minecraft:entity_properties")
        self.assertEqual(jam["predicate"]["minecraft:entity_tags"]["all_of"],
                         ["retained.radio", "infected.common"])
        cross = conditions("skill/advancement/priest/cross/use")["player"]
        self.assertEqual(cross["type"], "minecraft:all_of")
        self.assertEqual(cross["terms"][0]["entity"], "this")
        for door in ("ship", "helicopter", "sub"):
            c = conditions("escape_island/advancement/interaction/" + door + "_door_interact")
            self.assertEqual(c["entity"]["predicate"]["minecraft:entity_type"],
                             "minecraft:interaction")
        damage = conditions("escape_island/advancement/interaction/hit_by_mother")["damage"]
        self.assertEqual(damage["source_entity"],
                         {"minecraft:entity_tags": {"all_of": ["infected.mother"]}})

    def test_player_input_and_nested_looking_at(self):
        def player(name):
            doc = self.document("skill/predicate/" + name)
            self.assertEqual(doc["type"], "minecraft:entity_properties")
            return doc["predicate"]["minecraft:type_specific/player"]
        self.assertTrue(player("is_w")["input"]["forward"])
        nested = player("facing_zombie")["looking_at"]
        self.assertEqual(nested["minecraft:entity_type"], "minecraft:player")
        self.assertEqual(nested["minecraft:distance"]["absolute"]["max"], 8)

    def test_supplies_keep_weights_counts_and_custom_components(self):
        changes = []
        entries = []
        for source in (build.ROOT / "data").glob("*/loot_table/**/*.json"):
            doc = json.loads(self.z.read(source.relative_to(build.ROOT).as_posix()))
            for pool in doc["pools"]:
                if isinstance(pool["rolls"], dict):
                    self.assertEqual(pool["rolls"]["type"], "minecraft:uniform")
                for entry in pool["entries"]:
                    entries.append(entry)
                    self.assertNotIn("functions", entry)
                    for modifier in entry.get("modifier", []):
                        self.assertNotIn("function", modifier)
                        changes.append(modifier["type"])
                        if isinstance(modifier.get("count"), dict):
                            self.assertEqual(modifier["count"]["type"], "minecraft:uniform")
        self.assertEqual(len(entries), 24)
        self.assertEqual(changes.count("minecraft:set_components"), 19)
        self.assertEqual(changes.count("minecraft:set_count"), 4)

    def test_only_declared_overlay_is_exported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pack"
            for folder in ("data", "active/data", "obsolete/data"):
                target = root / folder
                target.mkdir(parents=True)
                (target / "part.json").write_text("{}", "utf8")
            fmt = {"min_format": [121, 0], "max_format": [121, 0]}
            meta = {"pack": fmt, "overlays": {"entries": [{**fmt, "directory": "active"}]}}
            (root / "pack.mcmeta").write_text(json.dumps(meta), "utf8")
            self.assertEqual(set(dict(build.files(root))),
                             {"pack.mcmeta", "data/part.json", "active/data/part.json"})

    def test_multiplayer_fixture_matches_release_format(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = build.export(build.ROOT / "tests/minecraft_probe", Path(temporary) / "probe.zip")
            with ZipFile(path) as probe:
                meta = json.loads(probe.read("pack.mcmeta"))["pack"]
                self.assertIn("data/minecraft/tags/function/load.json", probe.namelist())
                for field in ("min_format", "max_format"):
                    self.assertEqual(meta[field], [121, 0])

    def test_editor_dependencies_survive_relocation(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary) / "[26.3] 海岛"
            root = parent / "IslandEscape-datapack"
            (root / "tools").mkdir(parents=True)
            names = ("dc_v2.1.0", "FastMotion")
            for name in names:
                (parent / name).mkdir()
            script = root / "tools/configure_editor.py"
            config = root / "spyglass.json"
            shutil.copyfile(build.ROOT / "tools/configure_editor.py", script)
            shutil.copyfile(build.ROOT / "spyglass.json", config)
            tracked = json.loads(config.read_bytes())
            subprocess.run([sys.executable, str(script)], cwd=parent, check=True, capture_output=True)
            generated = json.loads(config.read_bytes())
            self.assertEqual(generated, tracked)
            self.assertEqual(generated["env"]["gameVersion"], "26.3")
            paths = [p for p in generated["env"]["dependencies"] if not p.startswith("@")]
            self.assertEqual(paths, [f"../{name}/" for name in names])

    def test_wrong_version_is_rejected_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "pack"
            (root / "data").mkdir(parents=True)
            (root / "pack.mcmeta").write_text(
                '{"pack":{"min_format":[120,0],"max_format":[121,0]}}', "utf8")
            out = Path(tmp) / "wrong.zip"
            with self.assertRaisesRegex(ValueError, "121.0"):
                build.export(root, out)
            self.assertFalse(out.exists())

    def test_export_cannot_overwrite_an_existing_zip(self):
        before = self.archive.read_bytes()
        with self.assertRaises(FileExistsError):
            build.export(build.ROOT, self.archive)
        self.assertEqual(self.archive.read_bytes(), before)
