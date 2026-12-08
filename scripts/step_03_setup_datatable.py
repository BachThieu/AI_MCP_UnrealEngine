# Step 03: Set BP_MainCharacter StartDay / EndDay from the schedule in the Data Table.
#
# Rule (memory/step3-startday-endday.md, confirmed 2026-12-01):
#   StartDay = earliest start date of all rows  - buffer_days (10)
#   EndDay   = latest FINISH date of all rows   + buffer_days (10)
#   Dates are strings in D/M/YYYY format (e.g. 27/02/2027, 1/2/2029). Calendar days.
#
# The CSV is imported into the Data Table by Step 01, so inside Unreal this step reads the Data Table
# (config.datatable.asset_path), not the CSV.
#
# Default is DRY-RUN: read the dates, print the plan, change nothing.
# Only sets the two variables, compiles and saves BP_MainCharacter when the --apply flag is given.
#
#   py "<path>/scripts/step_03_setup_datatable.py"            -> dry-run (inside UE, reads DT_Data)
#   py "<path>/scripts/step_03_setup_datatable.py" --apply    -> execute
#   python scripts/step_03_setup_datatable.py                 -> check with the CSV only (outside UE)
#
# Rules:
# - Config: project_config.json -> datatable (asset_path, start_column, end_column) and
#   bp_master (asset_or_actor, start_property, end_property, buffer_days).
# - Column names are matched without case (CSV header "StartDay" = struct member "startDay").
# - Empty dates are skipped. Dates that cannot be read are skipped and listed as warnings.
#   No valid start or no valid finish date at all -> STOP.
# - Only StartDay and EndDay are changed. Data Table, GameMode and other variables are not touched.
# - Values already correct -> nothing changed, nothing saved.
# - Also reports the schedule length in days and the suggested video length for Step 06
#   (seconds_per_day, default 0.1 s/day, at the fps in sequence_config.json). The client is asked before rendering.

import csv
import datetime
import io
import json
import os
import re
import sys

STEP = "step_03_setup_datatable"
DATE_RE = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})")
DEFAULT_SECONDS_PER_DAY = 0.1
DEFAULT_FPS = 30
MAX_LISTED = 20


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
        self.stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = os.path.join(ROOT, "logs", "%s_%s.log" % (STEP, self.stamp))
        self.ue = unreal_mod
        self._f = open(self.path, "w", encoding="utf-8")

    def _write(self, level, msg):
        line = "[%s] [%s] %s" % (datetime.datetime.now().strftime("%H:%M:%S"), level, msg)
        self._f.write(line + "\n")
        self._f.flush()
        if self.ue is None:
            print(line)
            return
        text = "[S03] " + msg
        {"ERROR": self.ue.log_error, "WARN": self.ue.log_warning}.get(level, self.ue.log)(text)

    def info(self, msg):
        self._write("INFO", msg)

    def warn(self, msg):
        self._write("WARN", msg)

    def error(self, msg):
        self._write("ERROR", msg)

    def close(self):
        self._f.close()


def _load_json(name, required=True):
    path = os.path.join(ROOT, "config", name)
    if not required and not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_settings():
    cfg = _load_json("project_config.json")
    seq = _load_json("sequence_config.json", required=False)
    dt = cfg.get("datatable") or {}
    bm = cfg.get("bp_master") or {}
    table = (dt.get("asset_path") or "").split(".")[0]
    bp = (bm.get("asset_or_actor") or "").split(".")[0]
    if not table.startswith("/Game"):
        raise StepError("project_config.datatable.asset_path is not set or invalid: %r" % table)
    if not bp.startswith("/Game"):
        raise StepError("project_config.bp_master.asset_or_actor is not set or invalid: %r" % bp)
    for key, val in (("datatable.start_column", dt.get("start_column")), ("datatable.end_column", dt.get("end_column")),
                     ("bp_master.start_property", bm.get("start_property")),
                     ("bp_master.end_property", bm.get("end_property"))):
        if not val:
            raise StepError("project_config.%s is not set" % key)
    fmt = dt.get("date_format") or "D/M/YYYY"
    if fmt.upper() != "D/M/YYYY":
        raise StepError("Only date_format D/M/YYYY is supported (config has %r)" % fmt)
    buffer_days = bm.get("buffer_days", 10)
    if not isinstance(buffer_days, int) or buffer_days < 0:
        raise StepError("bp_master.buffer_days must be a whole number >= 0 (config has %r)" % buffer_days)
    return {
        "table": table,
        "start_column": dt["start_column"],
        "end_column": dt["end_column"],
        "bp": bp,
        "bp_class": "%s.%s_C" % (bp, bp.rsplit("/", 1)[-1]),
        "start_property": bm["start_property"],
        "end_property": bm["end_property"],
        "buffer_days": buffer_days,
        "csv_file": cfg.get("csv_file"),
        "fps": seq.get("fps") or DEFAULT_FPS,
        "seconds_per_day": seq.get("seconds_per_day") or DEFAULT_SECONDS_PER_DAY,
    }


# ---------------------------------------------------------------- date logic (no Unreal needed)

def parse_date(text):
    # "27/02/2027" -> date(2027, 2, 27); "" -> None; unreadable -> raises ValueError
    t = (text or "").strip().strip('"').strip()
    if not t:
        return None
    m = DATE_RE.match(t)
    if not m:
        raise ValueError(t)
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return datetime.date(y, mo, d)  # raises ValueError for 31/02 etc.


def compute(rows, s, log):
    # rows: list of (row_name, start_text, finish_text)
    starts, finishes, bad = [], [], []
    for name, st, fi in rows:
        for col, text, bucket in ((s["start_column"], st, starts), (s["end_column"], fi, finishes)):
            try:
                d = parse_date(text)
            except ValueError:
                bad.append("%s %s=%r" % (name, col, text))
                continue
            if d is not None:
                bucket.append((d, name))
    if bad:
        log.warn("%d unreadable date(s) skipped: %s%s" % (
            len(bad), "; ".join(bad[:MAX_LISTED]), " ..." if len(bad) > MAX_LISTED else ""))
    if not starts:
        raise StepError("No valid %s date in %d rows" % (s["start_column"], len(rows)))
    if not finishes:
        raise StepError("No valid %s date in %d rows" % (s["end_column"], len(rows)))

    first = min(d for d, _ in starts)
    last = max(d for d, _ in finishes)
    first_rows = [n for d, n in starts if d == first]
    last_rows = [n for d, n in finishes if d == last]
    start_day = first - datetime.timedelta(days=s["buffer_days"])
    end_day = last + datetime.timedelta(days=s["buffer_days"])
    if end_day <= start_day:
        raise StepError("EndDay %s is not after StartDay %s" % (end_day, start_day))
    days = (end_day - start_day).days
    seconds = round(days * s["seconds_per_day"], 3)
    return {
        "rows": len(rows),
        "valid_start_dates": len(starts),
        "valid_finish_dates": len(finishes),
        "unreadable_dates": len(bad),
        "earliest_start": first.isoformat(),
        "earliest_start_rows": first_rows[:MAX_LISTED],
        "latest_finish": last.isoformat(),
        "latest_finish_rows": last_rows[:MAX_LISTED],
        "start_day": start_day.isoformat(),
        "end_day": end_day.isoformat(),
        "schedule_days": days,
        "suggested_video": {"seconds_per_day": s["seconds_per_day"], "fps": s["fps"],
                            "seconds": seconds, "frames": int(round(seconds * s["fps"]))},
    }


def _find_column(columns, wanted, where):
    # Exact match (case ignored) first; then match a user-defined struct's internal name,
    # e.g. "StartDay_9_2DC3FFF3406E4207D7789989A864A71A" -> "StartDay".
    low = {c.lower(): c for c in columns}
    if wanted.lower() in low:
        return low[wanted.lower()]
    stripped = [c for c in columns if re.sub(r"_\d+_[0-9A-Fa-f]{32}$", "", c).lower() == wanted.lower()]
    if len(stripped) == 1:
        return stripped[0]
    raise StepError("Column '%s' not found in %s (columns: %s)" % (wanted, where, ", ".join(columns)))


def read_csv_rows(s):
    # Outside Unreal only: same CSV choice as Step 01 (config.csv_file, else the only .csv in input/datatable).
    if s["csv_file"]:
        path = s["csv_file"] if os.path.isabs(s["csv_file"]) else os.path.join(ROOT, s["csv_file"])
    else:
        dt_dir = os.path.join(ROOT, "input", "datatable")
        found = sorted(f for f in os.listdir(dt_dir) if f.lower().endswith(".csv")) if os.path.isdir(dt_dir) else []
        if not found:
            raise StepError("No .csv file in %s (or set config.csv_file)" % dt_dir)
        if len(found) > 1:
            raise StepError("Multiple .csv files in %s: %s. Set config.csv_file to choose one." % (dt_dir, ", ".join(found)))
        path = os.path.join(dt_dir, found[0])
    if not os.path.isfile(path):
        raise StepError("CSV not found: %s" % path)
    raw = open(path, "rb").read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    data = list(csv.reader(io.StringIO(text)))
    if len(data) < 2:
        raise StepError("CSV has no data: %s" % path)
    header = data[0]
    si = header.index(_find_column(header, s["start_column"], "the CSV header"))
    ei = header.index(_find_column(header, s["end_column"], "the CSV header"))
    rows = []
    for r in data[1:]:
        if not any(c.strip() for c in r):
            continue
        rows.append((r[0], r[si] if si < len(r) else "", r[ei] if ei < len(r) else ""))
    return path, rows


# ---------------------------------------------------------------- Unreal helpers

def read_table_rows(unreal, s):
    table = unreal.load_asset(s["table"])
    if table is None or not isinstance(table, unreal.DataTable):
        raise StepError("Data Table %s not found (run Step 01 first)" % s["table"])
    lib = unreal.DataTableFunctionLibrary
    names = [str(n) for n in lib.get_data_table_row_names(table)]
    if not names:
        raise StepError("Data Table %s is empty (run Step 01 first)" % s["table"])
    columns = [str(c) for c in lib.get_data_table_column_names(table)]
    sc = _find_column(columns, s["start_column"], s["table"])
    ec = _find_column(columns, s["end_column"], s["table"])
    starts = [str(v) for v in lib.get_data_table_column_as_string(table, sc)]
    ends = [str(v) for v in lib.get_data_table_column_as_string(table, ec)]
    if len(starts) != len(names) or len(ends) != len(names):
        raise StepError("Column length does not match row count (%d rows, %d / %d values)" % (
            len(names), len(starts), len(ends)))
    return list(zip(names, starts, ends))


def _ymd(unreal, value):
    if value is None:
        return None
    ml = unreal.MathLibrary
    return (ml.get_year(value), ml.get_month(value), ml.get_day(value))


def _get_prop(cdo, name):
    for key in (name, name.lower(), re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()):
        try:
            return cdo.get_editor_property(key), key
        except Exception:
            continue
    raise StepError("Variable '%s' not found on %s" % (name, cdo.get_class().get_name()))


def load_bp(unreal, s):
    if not unreal.EditorAssetLibrary.does_asset_exist(s["bp"]):
        raise StepError("Blueprint %s not found" % s["bp"])
    bp_asset = unreal.load_asset(s["bp"])
    cls = unreal.load_class(None, s["bp_class"])
    if bp_asset is None or cls is None:
        raise StepError("Could not load %s" % s["bp_class"])
    return bp_asset, cls


def read_bp_values(unreal, cls, s):
    cdo = unreal.get_default_object(cls)
    start, start_key = _get_prop(cdo, s["start_property"])
    end, end_key = _get_prop(cdo, s["end_property"])
    for name, v in ((s["start_property"], start), (s["end_property"], end)):
        if not isinstance(v, unreal.DateTime):
            raise StepError("%s is %s, expected DateTime" % (name, type(v).__name__))
    return cdo, (start_key, _ymd(unreal, start)), (end_key, _ymd(unreal, end))


def _fmt(ymd):
    return "%04d.%02d.%02d" % ymd if ymd else "None"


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
        s = load_settings()
        summary["settings"] = s
        log.info("Data Table %s (columns %s / %s) -> %s.%s / %s, buffer %d days" % (
            s["table"], s["start_column"], s["end_column"], s["bp"], s["start_property"], s["end_property"],
            s["buffer_days"]))

        if unreal is None:
            if apply:
                raise StepError("--apply only works inside Unreal Editor")
            path, rows = read_csv_rows(s)
            log.info("Outside Unreal: reading the CSV %s (%d rows)" % (path, len(rows)))
        else:
            rows = read_table_rows(unreal, s)
            log.info("Read %d rows from %s" % (len(rows), s["table"]))

        r = compute(rows, s, log)
        summary["result"] = r
        log.info("Earliest %s: %s (rows %s)" % (s["start_column"], r["earliest_start"], ", ".join(r["earliest_start_rows"])))
        log.info("Latest %s: %s (rows %s)" % (s["end_column"], r["latest_finish"], ", ".join(r["latest_finish_rows"])))
        log.info("Plan %s = %s, %s = %s (%d days)" % (
            s["start_property"], r["start_day"].replace("-", "."), s["end_property"], r["end_day"].replace("-", "."),
            r["schedule_days"]))
        v = r["suggested_video"]
        log.info("Suggested video for Step 06: %d days x %s s/day = %s s = %d frames at %s fps (ask the client first)" % (
            r["schedule_days"], v["seconds_per_day"], v["seconds"], v["frames"], v["fps"]))

        if unreal is None:
            summary["status"] = "csv-check-ok"
            log.info("CSV check complete. Run inside Unreal Editor to read DT_Data and set the Blueprint.")
            return summary

        want_start = tuple(int(x) for x in r["start_day"].split("-"))
        want_end = tuple(int(x) for x in r["end_day"].split("-"))
        bp_asset, cls = load_bp(unreal, s)
        cdo, (sk, cur_start), (ek, cur_end) = read_bp_values(unreal, cls, s)
        log.info("Current %s = %s, %s = %s" % (s["start_property"], _fmt(cur_start), s["end_property"], _fmt(cur_end)))
        summary["current"] = {"start": _fmt(cur_start), "end": _fmt(cur_end)}

        if cur_start == want_start and cur_end == want_end:
            summary["status"] = "ok-unchanged"
            log.info("Values are already correct. No changes.")
            return summary

        if not apply:
            summary["status"] = "dry-run-ok"
            log.info("Dry-run complete. Run again with --apply to execute.")
            return summary

        cdo.set_editor_property(sk, unreal.DateTime(*want_start))
        cdo.set_editor_property(ek, unreal.DateTime(*want_end))
        unreal.BlueprintEditorLibrary.compile_blueprint(bp_asset)
        cls = unreal.load_class(None, s["bp_class"])
        _, (_, got_start), (_, got_end) = read_bp_values(unreal, cls, s)
        if got_start != want_start or got_end != want_end:
            raise StepError("Read back after compile: %s / %s, expected %s / %s (not saved)" % (
                _fmt(got_start), _fmt(got_end), _fmt(want_start), _fmt(want_end)))
        if not unreal.EditorAssetLibrary.save_asset(s["bp"], only_if_is_dirty=False):
            raise StepError("Could not save %s" % s["bp"])
        summary["status"] = "ok"
        log.info("Done: %s.%s = %s, %s = %s, compiled and saved" % (
            s["bp"].rsplit("/", 1)[-1], s["start_property"], _fmt(got_start), s["end_property"], _fmt(got_end)))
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
