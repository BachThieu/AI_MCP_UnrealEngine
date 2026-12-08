# Step 01: Create the level structure and import Datasmith.
#
#   L_Main (persistent, empty)
#    ├─ L_Light                 sublevel, lighting only (Streaming Method: Blueprint)
#    ├─ <Datasmith level 1>     sublevel, Datasmith only, no lights (Blueprint)
#    └─ <Datasmith level 2> ...
#
# Every sublevel uses Streaming Method = Blueprint (LevelStreamingDynamic), not Always Loaded,
# so it can be loaded/unloaded from Blueprint (Load Stream Level / Unload Stream Level).
# Sublevels already in L_Main but set to Always Loaded -> switched to Blueprint if the API supports it,
# otherwise a warning is logged to change it by hand (Levels window > right-click > Change Streaming Method > Blueprint).
#
# Runs as DRY-RUN by default: only validates input and prints the plan, changes nothing in Unreal.
# Levels are only created / imported / saved with the --apply flag (or run(apply=True)).
#
# How to run in Unreal Editor (Output Log, command box in Cmd mode):
#   py "<path>/scripts/step_01_import_datasmith.py"            -> dry-run
#   py "<path>/scripts/step_01_import_datasmith.py" --apply    -> execute
# Validate input outside Unreal (no unreal module needed):
#   python scripts/step_01_import_datasmith.py
#
# Rules:
# - Every newly created level is empty and does not use World Partition (required for sublevels).
# - Each .udatasmith file -> 1 level in level_root, imported into its own folder
#   <datasmith_root>/<LevelName>. Only that folder is saved, no other assets.
# - Level name comes from config.level_mapping[<file name>] if present, otherwise from the sanitized file name.
# - Level already exists -> not recreated / not re-imported / not overwritten, but still linked to L_Main.
# - Stop immediately on any error. Stop if the currently open level has unsaved changes.
# - Do not modify/move the source files or their accompanying asset folders.
#
# Import CSV into Data Table (runs together with Datasmith, before levels are created):
# - CSV comes from config.csv_file; if null, the only .csv file in input/datatable is used.
# - The Data Table (config.datatable.asset_path) must already exist and use the correct Row Struct
#   (config.datatable.row_struct). All rows are replaced with the CSV content (like Reimport);
#   the asset itself is kept, so references are not affected.
# - CSV is read as UTF-8; if it is not UTF-8 it is read as Windows-1252 (Excel) to preserve accented
#   characters (É, Ç...). The original CSV file is not modified.
# - Stop if the CSV has no rows, duplicate row names, or a column count that does not match the header.

import csv
import datetime
import io
import json
import os
import re
import sys

STEP = "step_01_import_datasmith"

# Lighting actors created in L_Light: (class, label, location, rotation[pitch, yaw, roll])
LIGHT_ACTORS = [
    ("DirectionalLight", "Sun", (0, 0, 1000), (-45.0, -30.0, 0.0)),
    ("SkyLight", "SkyLight", (0, 0, 1000), (0.0, 0.0, 0.0)),
    ("SkyAtmosphere", "SkyAtmosphere", (0, 0, 0), (0.0, 0.0, 0.0)),
    ("ExponentialHeightFog", "HeightFog", (0, 0, 0), (0.0, 0.0, 0.0)),
    ("VolumetricCloud", "VolumetricCloud", (0, 0, 0), (0.0, 0.0, 0.0)),
]


def _find_root():
    env = os.environ.get("UAA_ROOT")
    if env:
        return os.path.abspath(env)
    try:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        raise RuntimeError("Could not determine the root folder. Set the UAA_ROOT environment variable.")


ROOT = _find_root()


class StepError(Exception):
    pass


class Logger(object):
    def __init__(self, unreal_mod=None):
        os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = os.path.join(ROOT, "logs", "%s_%s.log" % (STEP, stamp))
        self.stamp = stamp
        self.ue = unreal_mod
        self._f = open(self.path, "w", encoding="utf-8")

    def _write(self, level, msg):
        line = "[%s] [%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), level, msg)
        self._f.write(line + "\n")
        self._f.flush()
        text = "[S01] " + msg
        if self.ue is not None:
            if level == "ERROR":
                self.ue.log_error(text)
            elif level == "WARN":
                self.ue.log_warning(text)
            else:
                self.ue.log(text)
        else:
            print(line)

    def info(self, msg):
        self._write("INFO", msg)

    def warn(self, msg):
        self._write("WARN", msg)

    def error(self, msg):
        self._write("ERROR", msg)

    def close(self):
        self._f.close()


def load_config():
    path = os.path.join(ROOT, "config", "project_config.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def sanitize_name(stem):
    # UE asset name: letters, digits and underscores only.
    name = re.sub(r"[^A-Za-z0-9_]+", "_", stem.strip())
    name = re.sub(r"_+", "_", name).strip("_")
    if not name:
        raise StepError("Could not build a level name from '%s'" % stem)
    if name[0].isdigit():
        name = "L_" + name
    return name


def validate_package_path(path, key):
    if not isinstance(path, str) or not path.startswith("/Game"):
        raise StepError("config.%s must be a path starting with /Game (current: %r)" % (key, path))
    if re.search(r"[^A-Za-z0-9_/]", path):
        raise StepError("config.%s contains invalid characters: %r" % (key, path))
    return path.rstrip("/")


def validate_level_name(name, key):
    if not isinstance(name, str) or not name or sanitize_name(name) != name:
        raise StepError("config.%s is invalid: %r" % (key, name))
    return name


def resolve_csv(cfg, log):
    csv_file = cfg.get("csv_file")
    if csv_file:
        path = csv_file if os.path.isabs(csv_file) else os.path.join(ROOT, csv_file)
    else:
        dt_dir = os.path.join(ROOT, "input", "datatable")
        found = sorted(f for f in os.listdir(dt_dir) if f.lower().endswith(".csv")) if os.path.isdir(dt_dir) else []
        if not found:
            raise StepError("No .csv file in %s (or set config.csv_file)" % dt_dir)
        if len(found) > 1:
            raise StepError("Multiple .csv files in %s: %s. Set config.csv_file to choose one." % (dt_dir, ", ".join(found)))
        path = os.path.join(dt_dir, found[0])
    path = os.path.normpath(path)
    if not os.path.isfile(path):
        raise StepError("CSV not found: %s" % path)

    with open(path, "rb") as f:
        raw = f.read()
    try:
        text, encoding = raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        text, encoding = raw.decode("cp1252"), "cp1252"
        log.warn("CSV is not UTF-8, reading as Windows-1252 (save the CSV as 'CSV UTF-8' instead)")

    rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise StepError("CSV has no data: %s" % path)
    header = rows[0]
    columns = [c.strip() for c in header[1:]]
    if not all(columns):
        raise StepError("CSV header has an empty column: %r" % header)
    names, seen = [], set()
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != len(header):
            raise StepError("CSV line %d has %d columns, header has %d" % (i, len(r), len(header)))
        name = r[0].strip()
        if not name:
            raise StepError("CSV line %d is missing a row name (first column)" % i)
        if name in seen:
            raise StepError("CSV has duplicate row name '%s' (line %d)" % (name, i))
        seen.add(name)
        names.append(name)

    dt = cfg.get("datatable") or {}
    asset_path = validate_package_path(dt.get("asset_path"), "datatable.asset_path")
    row_struct = validate_package_path(dt.get("row_struct"), "datatable.row_struct")
    info = {
        "csv_path": path,
        "encoding": encoding,
        "columns": columns,
        "row_count": len(names),
        "asset_path": asset_path,
        "row_struct": row_struct,
    }
    return info, text, names


def build_plan(cfg, log):
    ds_dir = cfg.get("datasmith_dir") or "input/datasmith"
    if not os.path.isabs(ds_dir):
        ds_dir = os.path.join(ROOT, ds_dir)
    ds_dir = os.path.normpath(ds_dir)
    if not os.path.isdir(ds_dir):
        raise StepError("Datasmith folder not found: %s" % ds_dir)

    level_root = validate_package_path(cfg.get("level_root"), "level_root")
    ds_root = validate_package_path(cfg.get("datasmith_root"), "datasmith_root")
    main_name = validate_level_name(cfg.get("main_level"), "main_level")
    light_name = validate_level_name(cfg.get("light_level"), "light_level")
    if main_name.lower() == light_name.lower():
        raise StepError("main_level and light_level must be different")

    mapping = cfg.get("level_mapping") or {}
    if not isinstance(mapping, dict):
        raise StepError("config.level_mapping must be an object {\"<file>.udatasmith\": \"<LevelName>\"}")

    files = sorted(f for f in os.listdir(ds_dir) if f.lower().endswith(".udatasmith"))
    if not files:
        raise StepError("No .udatasmith files in %s" % ds_dir)

    for key in mapping:
        if key not in files and os.path.splitext(key)[0] + ".udatasmith" not in files:
            log.warn("level_mapping has key '%s' but no matching file" % key)

    reserved = {main_name.lower(): main_name, light_name.lower(): light_name}
    items, seen = [], {}
    for fname in files:
        stem = os.path.splitext(fname)[0]
        mapped = mapping.get(fname, mapping.get(stem))
        if mapped:
            level_name = sanitize_name(mapped)
            if level_name != mapped:
                raise StepError("Invalid level name in mapping: '%s' (suggestion: '%s')" % (mapped, level_name))
            source = "mapping"
        else:
            level_name = sanitize_name(stem)
            source = "file name"
        key = level_name.lower()  # UE asset names are case-insensitive
        if key in reserved:
            raise StepError("Level for '%s' has the same name as %s" % (fname, reserved[key]))
        if key in seen:
            raise StepError("Duplicate level name '%s' for '%s' and '%s'" % (level_name, seen[key], fname))
        seen[key] = fname

        full = os.path.join(ds_dir, fname)
        if os.path.getsize(full) == 0:
            raise StepError("Empty file: %s" % fname)
        has_assets = os.path.isdir(os.path.join(ds_dir, stem + "_Assets"))
        if not has_assets:
            log.warn("Accompanying asset folder '%s_Assets' not found for %s (textures/meshes may be missing)" % (stem, fname))

        items.append({
            "file": fname,
            "path": full,
            "assets_dir_found": has_assets,
            "level_name": level_name,
            "level_path": "%s/%s" % (level_root, level_name),
            "import_folder": "%s/%s" % (ds_root, level_name),
            "name_source": source,
        })
    return {
        "main_path": "%s/%s" % (level_root, main_name),
        "light_path": "%s/%s" % (level_root, light_name),
        "datasmith": items,
    }


# ---------------------------------------------------------------- Unreal helpers

def _subsystems(unreal):
    return (unreal.get_editor_subsystem(unreal.LevelEditorSubsystem),
            unreal.get_editor_subsystem(unreal.EditorActorSubsystem),
            unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem))


def check_no_unsaved_maps(unreal):
    fn = getattr(unreal.EditorLoadingAndSavingUtils, "get_dirty_map_packages", None)
    if fn is None:
        return
    dirty = [p.get_name() for p in fn()]
    if dirty:
        raise StepError("There are unsaved levels: %s. Save or discard the changes, then run again." % ", ".join(dirty))


def new_empty_level(unreal, path):
    les = _subsystems(unreal)[0]
    try:
        ok = les.new_level(path, False)  # is_partitioned_world=False
    except TypeError:
        ok = les.new_level(path)
    if not ok:
        raise StepError("Could not create level %s" % path)
    if not les.save_current_level():
        raise StepError("Could not save new level %s" % path)


def create_light_level(unreal, path, log):
    les, eas_sub, _ = _subsystems(unreal)
    new_empty_level(unreal, path)
    for cls_name, label, loc, rot in LIGHT_ACTORS:
        cls = getattr(unreal, cls_name)
        # LIGHT_ACTORS rotation is (pitch, yaw, roll); unreal.Rotator's positional order is (roll, pitch, yaw).
        actor = eas_sub.spawn_actor_from_class(cls, unreal.Vector(*loc),
                                               unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
        if actor is None:
            raise StepError("Could not create %s in %s" % (cls_name, path))
        actor.set_actor_label(label)
        if cls_name == "SkyLight":
            try:
                actor.get_component_by_class(unreal.SkyLightComponent).set_editor_property("real_time_capture", True)
            except Exception as e:
                log.warn("Could not enable Real Time Capture for SkyLight: %s" % e)
        if cls_name == "DirectionalLight":
            try:
                actor.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("atmosphere_sun_light", True)
            except Exception as e:
                log.warn("Could not enable Atmosphere Sun Light: %s" % e)
    if not les.save_current_level():
        raise StepError("Could not save %s" % path)
    log.info("Created %s with %d lighting actors" % (path, len(LIGHT_ACTORS)))


def create_datasmith_level(unreal, item, log):
    les = _subsystems(unreal)[0]
    eas = unreal.EditorAssetLibrary
    dest = item["import_folder"]
    level_path = item["level_path"]

    if eas.does_directory_exist(dest) and eas.list_assets(dest, recursive=True):
        raise StepError("Import folder %s already contains assets, not overwriting" % dest)
    if not eas.does_directory_exist(dest) and not eas.make_directory(dest):
        raise StepError("Could not create folder %s" % dest)

    new_empty_level(unreal, level_path)
    log.info("Created empty level %s" % level_path)

    scene = unreal.DatasmithSceneElement.construct_datasmith_scene_from_file(item["path"])
    if scene is None:
        raise StepError("Could not open Datasmith: %s" % item["path"])
    try:
        opts = scene.get_options(unreal.DatasmithImportOptions)
        if opts:
            opts.base_options.scene_handling = unreal.DatasmithImportScene.CURRENT_LEVEL
        else:
            log.warn("Could not read DatasmithImportOptions, using default options")
        result = scene.import_scene(dest)
    finally:
        scene.destroy_scene()

    if result is None or not result.import_succeed:
        raise StepError("Import failed: %s (level %s was created and left empty)" % (item["file"], level_path))

    n_meshes = len(result.imported_meshes)
    n_actors = len(result.imported_actors)
    if not les.save_current_level():
        raise StepError("Import finished but could not save level %s" % level_path)
    if not eas.save_directory(dest, only_if_is_dirty=True, recursive=True):
        raise StepError("Import finished but could not save assets in %s" % dest)
    log.info("DONE %s -> %s: %d meshes, %d actors (asset: %s)" % (item["file"], level_path, n_meshes, n_actors, dest))
    return {"meshes": n_meshes, "actors": n_actors}


def import_datatable(unreal, info, text, names, log):
    eas = unreal.EditorAssetLibrary
    if not eas.does_asset_exist(info["asset_path"]):
        raise StepError("Data Table %s not found (it must be created beforehand with Row Struct %s)" % (
            info["asset_path"], info["row_struct"]))
    table = eas.load_asset(info["asset_path"])
    if not isinstance(table, unreal.DataTable):
        raise StepError("%s is not a DataTable" % info["asset_path"])
    struct = eas.load_asset(info["row_struct"])
    if struct is None:
        raise StepError("Could not load Row Struct %s" % info["row_struct"])
    try:
        current = table.get_editor_property("row_struct")
    except Exception:
        current = None
    if current is not None and current.get_path_name() != struct.get_path_name():
        raise StepError("Data Table %s uses Row Struct %s, not %s" % (
            info["asset_path"], current.get_path_name(), struct.get_path_name()))

    lib = unreal.DataTableFunctionLibrary
    try:
        ok = lib.fill_data_table_from_csv_string(table, text, struct)
    except TypeError:
        ok = lib.fill_data_table_from_csv_string(table, text)
    if not ok:
        log.warn("Unreal reported problems while importing the CSV (see Output Log, category LogDataTable)")

    got = [str(n) for n in lib.get_data_table_row_names(table)]
    if got != names:
        missing = [n for n in names if n not in set(got)]
        raise StepError("Data Table has %d rows after import, CSV has %d rows (missing: %s). Not saved." % (
            len(got), len(names), ", ".join(missing[:10])))
    if not eas.save_loaded_asset(table, only_if_is_dirty=False):
        raise StepError("CSV import finished but could not save %s" % info["asset_path"])
    log.info("DONE CSV %s -> %s: %d row" % (os.path.basename(info["csv_path"]), info["asset_path"], len(got)))
    return {"rows": len(got), "warnings": not ok}


def link_sublevels(unreal, main_path, sub_paths, create_main, log):
    les, _, ues = _subsystems(unreal)
    if create_main:
        new_empty_level(unreal, main_path)
        log.info("Created empty level %s" % main_path)
    else:
        if not les.load_level(main_path):
            raise StepError("Could not open %s" % main_path)

    world = ues.get_editor_world()
    existing = set()
    for lvl in unreal.EditorLevelUtils.get_levels(world):
        existing.add(lvl.get_outer().get_path_name().split(".")[0].lower())

    stream_cls = unreal.LevelStreamingDynamic  # = "Blueprint" in the Levels window
    set_cls = getattr(unreal.EditorLevelUtils, "set_streaming_class_for_level", None)
    added, converted, manual = [], [], []
    for sub in sub_paths:
        if sub.lower() in existing:
            streaming = unreal.GameplayStatics.get_streaming_level(world, sub)
            if streaming is None or isinstance(streaming, stream_cls):
                log.info("  %s is already a sublevel (Blueprint) of %s" % (sub, main_path))
                continue
            if set_cls is not None:
                set_cls(streaming, stream_cls)
                converted.append(sub)
                log.info("  ~ %s: %s -> Blueprint" % (sub, streaming.get_class().get_name()))
            else:
                manual.append(sub)
                log.warn("  %s is %s and the Python API cannot change it. Change by hand: Levels > right-click > "
                         "Change Streaming Method > Blueprint" % (sub, streaming.get_class().get_name()))
            continue
        streaming = unreal.EditorLevelUtils.add_level_to_world(world, sub, stream_cls)
        if streaming is None:
            raise StepError("Could not add %s to %s" % (sub, main_path))
        added.append(sub)
        log.info("  + %s (Blueprint)" % sub)

    if not unreal.EditorLoadingAndSavingUtils.save_map(world, main_path):
        raise StepError("Could not save %s" % main_path)
    log.info("Saved %s: added %d sublevels, switched %d to Blueprint, %d need manual change" % (
        main_path, len(added), len(converted), len(manual)))
    return added


# ---------------------------------------------------------------- main

def run(apply=False):
    try:
        import unreal
    except ImportError:
        unreal = None

    log = Logger(unreal)
    summary = {"step": STEP, "mode": "apply" if apply else "dry-run", "started": log.stamp,
               "in_unreal": unreal is not None, "status": "failed"}
    try:
        log.info("Starting %s (%s), root=%s" % (STEP, summary["mode"], ROOT))
        cfg = load_config()
        plan = build_plan(cfg, log)
        dt_info, csv_text, csv_names = resolve_csv(cfg, log)
        plan["datatable"] = dt_info
        summary["plan"] = plan

        exists = {}
        if unreal is not None:
            eas = unreal.EditorAssetLibrary
            for p in [plan["main_path"], plan["light_path"]] + [i["level_path"] for i in plan["datasmith"]]:
                exists[p] = bool(eas.does_asset_exist(p))

        def state(p):
            if p not in exists:
                return "not checked (outside UE)"
            return "ALREADY EXISTS -> keep as is" if exists[p] else "will be created"

        log.info("Plan:")
        log.info("  %s  (persistent) [%s]" % (plan["main_path"], state(plan["main_path"])))
        log.info("   ├─ %s  (lighting) [%s]" % (plan["light_path"], state(plan["light_path"])))
        for i in plan["datasmith"]:
            log.info("   ├─ %s  <- %s [%s] (%s)" % (i["level_path"], i["file"], i["name_source"], state(i["level_path"])))
        log.info("  Data Table %s <- %s (%d rows, %d columns, %s) [replace all rows]" % (
            dt_info["asset_path"], os.path.basename(dt_info["csv_path"]), dt_info["row_count"],
            len(dt_info["columns"]), dt_info["encoding"]))

        if not apply:
            summary["status"] = "dry-run-ok"
            log.info("Dry-run finished. Run again with --apply in Unreal Editor to execute.")
            return summary

        if unreal is None:
            raise StepError("--apply only works inside Unreal Editor (unreal module not available)")

        check_no_unsaved_maps(unreal)
        results = {}

        dt_result = import_datatable(unreal, dt_info, csv_text, csv_names, log)
        results[dt_info["asset_path"]] = "imported %d rows" % dt_result["rows"]

        if exists[plan["light_path"]]:
            log.warn("Keeping %s as is (already exists)" % plan["light_path"])
            results[plan["light_path"]] = "skipped_exists"
        else:
            create_light_level(unreal, plan["light_path"], log)
            results[plan["light_path"]] = "created"

        for item in plan["datasmith"]:
            if exists[item["level_path"]]:
                log.warn("Skipping import of %s: level %s already exists" % (item["file"], item["level_path"]))
                item["result"] = "skipped_exists"
            else:
                item.update(create_datasmith_level(unreal, item, log))
                item["result"] = "imported"
            results[item["level_path"]] = item["result"]

        subs = [plan["light_path"]] + [i["level_path"] for i in plan["datasmith"]]
        added = link_sublevels(unreal, plan["main_path"], subs, not exists[plan["main_path"]], log)
        results[plan["main_path"]] = "linked %d" % len(added)

        summary["results"] = results
        summary["status"] = "ok"
        log.info("Completed: %d imported, %d skipped, %d new sublevels in %s" % (
            sum(1 for i in plan["datasmith"] if i.get("result") == "imported"),
            sum(1 for i in plan["datasmith"] if i.get("result") == "skipped_exists"),
            len(added), plan["main_path"]))
        return summary
    except Exception as e:
        summary["error"] = str(e)
        log.error("STOPPED: %s" % e)
        return summary
    finally:
        out_dir = os.path.join(ROOT, "output")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "%s_%s.json" % (STEP, log.stamp))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        log.info("Log: %s | Result: %s" % (log.path, out))
        log.close()


if __name__ == "__main__":
    run(apply="--apply" in sys.argv[1:])
