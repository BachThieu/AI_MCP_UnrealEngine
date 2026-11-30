# Step 01: Tạo cấu trúc level và import Datasmith.
#
#   L_Main (persistent, rỗng)
#    ├─ L_Light                 sublevel, chỉ chứa ánh sáng (Streaming Method: Blueprint)
#    ├─ <level Datasmith 1>     sublevel, chỉ chứa Datasmith, không có đèn (Blueprint)
#    └─ <level Datasmith 2> ...
#
# Mọi sublevel dùng Streaming Method = Blueprint (LevelStreamingDynamic), không Always Loaded,
# để load/unload bằng Blueprint (Load Stream Level / Unload Stream Level).
# Sublevel đã có trong L_Main nhưng đang Always Loaded -> chuyển sang Blueprint nếu API hỗ trợ,
# nếu không thì cảnh báo để đổi tay (Levels window > chuột phải > Change Streaming Method > Blueprint).
#
# Mặc định chạy DRY-RUN: chỉ kiểm tra input và in kế hoạch, không thay đổi gì trong Unreal.
# Chỉ tạo level / import / lưu khi có cờ --apply (hoặc run(apply=True)).
#
# Cách chạy trong Unreal Editor (Output Log, ô lệnh ở chế độ Cmd):
#   py "<đường dẫn>/scripts/step_01_import_datasmith.py"            -> dry-run
#   py "<đường dẫn>/scripts/step_01_import_datasmith.py" --apply    -> thực thi
# Kiểm tra input ngoài Unreal (không cần module unreal):
#   python scripts/step_01_import_datasmith.py
#
# Quy tắc:
# - Mọi level tạo mới đều là level rỗng, không dùng World Partition (bắt buộc để làm sublevel).
# - Mỗi file .udatasmith -> 1 level trong level_root, import vào thư mục riêng
#   <datasmith_root>/<LevelName>. Chỉ lưu thư mục đó, không lưu asset khác.
# - Tên level lấy từ config.level_mapping[<tên file>] nếu có, nếu không thì từ tên file đã làm sạch.
# - Level đã tồn tại -> không tạo lại / không import lại / không ghi đè, nhưng vẫn gắn vào L_Main.
# - Dừng ngay khi có lỗi. Dừng nếu level đang mở có thay đổi chưa lưu.
# - Không sửa/di chuyển file nguồn và thư mục asset đi kèm.
#
# Import CSV vào Data Table (chạy cùng lúc với Datasmith, trước khi tạo level):
# - CSV lấy từ config.csv_file; nếu null thì lấy file .csv duy nhất trong input/datatable.
# - Data Table (config.datatable.asset_path) phải tồn tại sẵn và dùng đúng Row Struct
#   (config.datatable.row_struct). Toàn bộ row được thay bằng nội dung CSV (giống Reimport),
#   asset giữ nguyên nên các tham chiếu không bị ảnh hưởng.
# - CSV đọc theo UTF-8; nếu không phải UTF-8 thì đọc theo Windows-1252 (Excel) để giữ ký tự
#   có dấu (É, Ç...). File CSV gốc không bị sửa.
# - Dừng nếu CSV không có row, trùng tên row, hoặc số cột không khớp header.

import csv
import datetime
import io
import json
import os
import re
import sys

STEP = "step_01_import_datasmith"

# Các actor ánh sáng tạo trong L_Light: (class, label, location, rotation[pitch, yaw, roll])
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
        raise RuntimeError("Không xác định được thư mục gốc. Đặt biến môi trường UAA_ROOT.")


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
    # Tên asset UE: chỉ chữ, số, gạch dưới.
    name = re.sub(r"[^A-Za-z0-9_]+", "_", stem.strip())
    name = re.sub(r"_+", "_", name).strip("_")
    if not name:
        raise StepError("Không tạo được tên level từ '%s'" % stem)
    if name[0].isdigit():
        name = "L_" + name
    return name


def validate_package_path(path, key):
    if not isinstance(path, str) or not path.startswith("/Game"):
        raise StepError("config.%s phải là đường dẫn bắt đầu bằng /Game (hiện tại: %r)" % (key, path))
    if re.search(r"[^A-Za-z0-9_/]", path):
        raise StepError("config.%s chứa ký tự không hợp lệ: %r" % (key, path))
    return path.rstrip("/")


def validate_level_name(name, key):
    if not isinstance(name, str) or not name or sanitize_name(name) != name:
        raise StepError("config.%s không hợp lệ: %r" % (key, name))
    return name


def resolve_csv(cfg, log):
    csv_file = cfg.get("csv_file")
    if csv_file:
        path = csv_file if os.path.isabs(csv_file) else os.path.join(ROOT, csv_file)
    else:
        dt_dir = os.path.join(ROOT, "input", "datatable")
        found = sorted(f for f in os.listdir(dt_dir) if f.lower().endswith(".csv")) if os.path.isdir(dt_dir) else []
        if not found:
            raise StepError("Không có file .csv trong %s (hoặc đặt config.csv_file)" % dt_dir)
        if len(found) > 1:
            raise StepError("Có nhiều file .csv trong %s: %s. Đặt config.csv_file để chọn." % (dt_dir, ", ".join(found)))
        path = os.path.join(dt_dir, found[0])
    path = os.path.normpath(path)
    if not os.path.isfile(path):
        raise StepError("Không tìm thấy CSV: %s" % path)

    with open(path, "rb") as f:
        raw = f.read()
    try:
        text, encoding = raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        text, encoding = raw.decode("cp1252"), "cp1252"
        log.warn("CSV không phải UTF-8, đọc theo Windows-1252 (nên lưu CSV dạng 'CSV UTF-8')")

    rows = list(csv.reader(io.StringIO(text)))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise StepError("CSV không có dữ liệu: %s" % path)
    header = rows[0]
    columns = [c.strip() for c in header[1:]]
    if not all(columns):
        raise StepError("Header CSV có cột trống: %r" % header)
    names, seen = [], set()
    for i, r in enumerate(rows[1:], start=2):
        if len(r) != len(header):
            raise StepError("CSV dòng %d có %d cột, header có %d" % (i, len(r), len(header)))
        name = r[0].strip()
        if not name:
            raise StepError("CSV dòng %d thiếu tên row (cột đầu tiên)" % i)
        if name in seen:
            raise StepError("CSV trùng tên row '%s' (dòng %d)" % (name, i))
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
        raise StepError("Không tìm thấy thư mục Datasmith: %s" % ds_dir)

    level_root = validate_package_path(cfg.get("level_root"), "level_root")
    ds_root = validate_package_path(cfg.get("datasmith_root"), "datasmith_root")
    main_name = validate_level_name(cfg.get("main_level"), "main_level")
    light_name = validate_level_name(cfg.get("light_level"), "light_level")
    if main_name.lower() == light_name.lower():
        raise StepError("main_level và light_level phải khác nhau")

    mapping = cfg.get("level_mapping") or {}
    if not isinstance(mapping, dict):
        raise StepError("config.level_mapping phải là object {\"<file>.udatasmith\": \"<LevelName>\"}")

    files = sorted(f for f in os.listdir(ds_dir) if f.lower().endswith(".udatasmith"))
    if not files:
        raise StepError("Không có file .udatasmith trong %s" % ds_dir)

    for key in mapping:
        if key not in files and os.path.splitext(key)[0] + ".udatasmith" not in files:
            log.warn("level_mapping có key '%s' nhưng không có file tương ứng" % key)

    reserved = {main_name.lower(): main_name, light_name.lower(): light_name}
    items, seen = [], {}
    for fname in files:
        stem = os.path.splitext(fname)[0]
        mapped = mapping.get(fname, mapping.get(stem))
        if mapped:
            level_name = sanitize_name(mapped)
            if level_name != mapped:
                raise StepError("Tên level trong mapping không hợp lệ: '%s' (gợi ý: '%s')" % (mapped, level_name))
            source = "mapping"
        else:
            level_name = sanitize_name(stem)
            source = "tên file"
        key = level_name.lower()  # tên asset UE không phân biệt hoa thường
        if key in reserved:
            raise StepError("Level của '%s' trùng tên với %s" % (fname, reserved[key]))
        if key in seen:
            raise StepError("Trùng tên level '%s' cho '%s' và '%s'" % (level_name, seen[key], fname))
        seen[key] = fname

        full = os.path.join(ds_dir, fname)
        if os.path.getsize(full) == 0:
            raise StepError("File rỗng: %s" % fname)
        has_assets = os.path.isdir(os.path.join(ds_dir, stem + "_Assets"))
        if not has_assets:
            log.warn("Không thấy thư mục asset đi kèm '%s_Assets' cho %s (có thể thiếu texture/mesh)" % (stem, fname))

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
        raise StepError("Có level chưa lưu: %s. Lưu hoặc hủy thay đổi rồi chạy lại." % ", ".join(dirty))


def new_empty_level(unreal, path):
    les = _subsystems(unreal)[0]
    try:
        ok = les.new_level(path, False)  # is_partitioned_world=False
    except TypeError:
        ok = les.new_level(path)
    if not ok:
        raise StepError("Không tạo được level %s" % path)
    if not les.save_current_level():
        raise StepError("Không lưu được level mới %s" % path)


def create_light_level(unreal, path, log):
    les, eas_sub, _ = _subsystems(unreal)
    new_empty_level(unreal, path)
    for cls_name, label, loc, rot in LIGHT_ACTORS:
        cls = getattr(unreal, cls_name)
        actor = eas_sub.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(*rot))
        if actor is None:
            raise StepError("Không tạo được %s trong %s" % (cls_name, path))
        actor.set_actor_label(label)
        if cls_name == "SkyLight":
            try:
                actor.get_component_by_class(unreal.SkyLightComponent).set_editor_property("real_time_capture", True)
            except Exception as e:
                log.warn("Không bật được Real Time Capture cho SkyLight: %s" % e)
        if cls_name == "DirectionalLight":
            try:
                actor.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("atmosphere_sun_light", True)
            except Exception as e:
                log.warn("Không bật được Atmosphere Sun Light: %s" % e)
    if not les.save_current_level():
        raise StepError("Không lưu được %s" % path)
    log.info("Đã tạo %s với %d actor ánh sáng" % (path, len(LIGHT_ACTORS)))


def create_datasmith_level(unreal, item, log):
    les = _subsystems(unreal)[0]
    eas = unreal.EditorAssetLibrary
    dest = item["import_folder"]
    level_path = item["level_path"]

    if eas.does_directory_exist(dest) and eas.list_assets(dest, recursive=True):
        raise StepError("Thư mục import %s đã có asset, không ghi đè" % dest)
    if not eas.does_directory_exist(dest) and not eas.make_directory(dest):
        raise StepError("Không tạo được thư mục %s" % dest)

    new_empty_level(unreal, level_path)
    log.info("Đã tạo level rỗng %s" % level_path)

    scene = unreal.DatasmithSceneElement.construct_datasmith_scene_from_file(item["path"])
    if scene is None:
        raise StepError("Không mở được Datasmith: %s" % item["path"])
    try:
        opts = scene.get_options(unreal.DatasmithImportOptions)
        if opts:
            opts.base_options.scene_handling = unreal.DatasmithImportScene.CURRENT_LEVEL
        else:
            log.warn("Không đọc được DatasmithImportOptions, dùng tùy chọn mặc định")
        result = scene.import_scene(dest)
    finally:
        scene.destroy_scene()

    if result is None or not result.import_succeed:
        raise StepError("Import thất bại: %s (level %s đã được tạo, đang để trống)" % (item["file"], level_path))

    n_meshes = len(result.imported_meshes)
    n_actors = len(result.imported_actors)
    if not les.save_current_level():
        raise StepError("Import xong nhưng không lưu được level %s" % level_path)
    if not eas.save_directory(dest, only_if_is_dirty=True, recursive=True):
        raise StepError("Import xong nhưng không lưu được asset trong %s" % dest)
    log.info("DONE %s -> %s: %d meshes, %d actors (asset: %s)" % (item["file"], level_path, n_meshes, n_actors, dest))
    return {"meshes": n_meshes, "actors": n_actors}


def import_datatable(unreal, info, text, names, log):
    eas = unreal.EditorAssetLibrary
    if not eas.does_asset_exist(info["asset_path"]):
        raise StepError("Không tìm thấy Data Table %s (cần tạo sẵn với Row Struct %s)" % (
            info["asset_path"], info["row_struct"]))
    table = eas.load_asset(info["asset_path"])
    if not isinstance(table, unreal.DataTable):
        raise StepError("%s không phải DataTable" % info["asset_path"])
    struct = eas.load_asset(info["row_struct"])
    if struct is None:
        raise StepError("Không tải được Row Struct %s" % info["row_struct"])
    try:
        current = table.get_editor_property("row_struct")
    except Exception:
        current = None
    if current is not None and current.get_path_name() != struct.get_path_name():
        raise StepError("Data Table %s dùng Row Struct %s, không phải %s" % (
            info["asset_path"], current.get_path_name(), struct.get_path_name()))

    lib = unreal.DataTableFunctionLibrary
    try:
        ok = lib.fill_data_table_from_csv_string(table, text, struct)
    except TypeError:
        ok = lib.fill_data_table_from_csv_string(table, text)
    if not ok:
        log.warn("Unreal báo vấn đề khi import CSV (xem Output Log, category LogDataTable)")

    got = [str(n) for n in lib.get_data_table_row_names(table)]
    if got != names:
        missing = [n for n in names if n not in set(got)]
        raise StepError("Data Table sau import có %d row, CSV có %d row (thiếu: %s). Chưa lưu." % (
            len(got), len(names), ", ".join(missing[:10])))
    if not eas.save_loaded_asset(table, only_if_is_dirty=False):
        raise StepError("Import CSV xong nhưng không lưu được %s" % info["asset_path"])
    log.info("DONE CSV %s -> %s: %d row" % (os.path.basename(info["csv_path"]), info["asset_path"], len(got)))
    return {"rows": len(got), "warnings": not ok}


def link_sublevels(unreal, main_path, sub_paths, create_main, log):
    les, _, ues = _subsystems(unreal)
    if create_main:
        new_empty_level(unreal, main_path)
        log.info("Đã tạo level rỗng %s" % main_path)
    else:
        if not les.load_level(main_path):
            raise StepError("Không mở được %s" % main_path)

    world = ues.get_editor_world()
    existing = set()
    for lvl in unreal.EditorLevelUtils.get_levels(world):
        existing.add(lvl.get_outer().get_path_name().split(".")[0].lower())

    stream_cls = unreal.LevelStreamingDynamic  # = "Blueprint" trong Levels window
    set_cls = getattr(unreal.EditorLevelUtils, "set_streaming_class_for_level", None)
    added, converted, manual = [], [], []
    for sub in sub_paths:
        if sub.lower() in existing:
            streaming = unreal.GameplayStatics.get_streaming_level(world, sub)
            if streaming is None or isinstance(streaming, stream_cls):
                log.info("  %s đã là sublevel (Blueprint) của %s" % (sub, main_path))
                continue
            if set_cls is not None:
                set_cls(streaming, stream_cls)
                converted.append(sub)
                log.info("  ~ %s: %s -> Blueprint" % (sub, streaming.get_class().get_name()))
            else:
                manual.append(sub)
                log.warn("  %s đang là %s, API Python không đổi được. Đổi tay: Levels > chuột phải > "
                         "Change Streaming Method > Blueprint" % (sub, streaming.get_class().get_name()))
            continue
        streaming = unreal.EditorLevelUtils.add_level_to_world(world, sub, stream_cls)
        if streaming is None:
            raise StepError("Không gắn được %s vào %s" % (sub, main_path))
        added.append(sub)
        log.info("  + %s (Blueprint)" % sub)

    if not unreal.EditorLoadingAndSavingUtils.save_map(world, main_path):
        raise StepError("Không lưu được %s" % main_path)
    log.info("Đã lưu %s: thêm %d sublevel, chuyển %d sang Blueprint, %d cần đổi tay" % (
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
        log.info("Bắt đầu %s (%s), root=%s" % (STEP, summary["mode"], ROOT))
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
                return "chưa kiểm tra (ngoài UE)"
            return "ĐÃ TỒN TẠI -> giữ nguyên" if exists[p] else "sẽ tạo mới"

        log.info("Kế hoạch:")
        log.info("  %s  (persistent) [%s]" % (plan["main_path"], state(plan["main_path"])))
        log.info("   ├─ %s  (ánh sáng) [%s]" % (plan["light_path"], state(plan["light_path"])))
        for i in plan["datasmith"]:
            log.info("   ├─ %s  <- %s [%s] (%s)" % (i["level_path"], i["file"], i["name_source"], state(i["level_path"])))
        log.info("  Data Table %s <- %s (%d row, %d cột, %s) [thay toàn bộ row]" % (
            dt_info["asset_path"], os.path.basename(dt_info["csv_path"]), dt_info["row_count"],
            len(dt_info["columns"]), dt_info["encoding"]))

        if not apply:
            summary["status"] = "dry-run-ok"
            log.info("Dry-run xong. Chạy lại với --apply trong Unreal Editor để thực thi.")
            return summary

        if unreal is None:
            raise StepError("--apply chỉ chạy được trong Unreal Editor (không có module unreal)")

        check_no_unsaved_maps(unreal)
        results = {}

        dt_result = import_datatable(unreal, dt_info, csv_text, csv_names, log)
        results[dt_info["asset_path"]] = "imported %d rows" % dt_result["rows"]

        if exists[plan["light_path"]]:
            log.warn("Giữ nguyên %s (đã tồn tại)" % plan["light_path"])
            results[plan["light_path"]] = "skipped_exists"
        else:
            create_light_level(unreal, plan["light_path"], log)
            results[plan["light_path"]] = "created"

        for item in plan["datasmith"]:
            if exists[item["level_path"]]:
                log.warn("Bỏ qua import %s: level %s đã tồn tại" % (item["file"], item["level_path"]))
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
        log.info("Hoàn tất: %d import, %d bỏ qua, %d sublevel mới trong %s" % (
            sum(1 for i in plan["datasmith"] if i.get("result") == "imported"),
            sum(1 for i in plan["datasmith"] if i.get("result") == "skipped_exists"),
            len(added), plan["main_path"]))
        return summary
    except Exception as e:
        summary["error"] = str(e)
        log.error("DỪNG: %s" % e)
        return summary
    finally:
        out_dir = os.path.join(ROOT, "output")
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "%s_%s.json" % (STEP, log.stamp))
        with open(out, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        log.info("Log: %s | Kết quả: %s" % (log.path, out))
        log.close()


if __name__ == "__main__":
    run(apply="--apply" in sys.argv[1:])
