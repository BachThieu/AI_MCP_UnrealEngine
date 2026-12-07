# Step 06: Create the Level Sequence + camera, then render it with Movie Render Queue.
#
# Rules (confirmed with the user 2026-12-04):
# - Config: config/sequence_config.json (sequence_path, fps, duration, map, render_config, cameras).
# - Creates a NEW Level Sequence (never overwrites: if sequence_path exists -> STOP).
# - Each camera = a spawnable CineCameraActor (exists only in the sequence, nothing is placed in a level),
#   still (one key) at the configured location/rotation, autofocus off. One Camera Cut track over the whole range
#   (cameras share the range in order).
# - Render: Movie Render Queue job (sequence, map, config = render_config, e.g. /Game/4D/PRESET, NOT PRESET_2K),
#   executor = local PIE (same as "Render (Local)"). Output goes where the config says (Saved/Render).
# - Only the new sequence asset is saved. Stops if the open map has unsaved changes.
#
#   py "<path>/scripts/step_06_setup_sequence.py"                   -> dry-run (prints the plan)
#   py "<path>/scripts/step_06_setup_sequence.py" --apply           -> create + save the sequence
#   py "<path>/scripts/step_06_setup_sequence.py" --render          -> start the render of the existing sequence
#   python scripts/step_06_setup_sequence.py                        -> config check only (outside UE)
# The render runs in the background in the editor: check the log (LogMovieRenderPipeline) / output folder.

import datetime
import json
import os
import sys

STEP = "step_06_setup_sequence"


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
        {"ERROR": self.ue.log_error, "WARN": self.ue.log_warning}.get(level, self.ue.log)("[S06] " + msg)

    def info(self, msg):
        self._write("INFO", msg)

    def warn(self, msg):
        self._write("WARN", msg)

    def error(self, msg):
        self._write("ERROR", msg)

    def close(self):
        self._f.close()


def load_settings():
    with open(os.path.join(ROOT, "config", "sequence_config.json"), "r", encoding="utf-8") as f:
        cfg = json.load(f)
    seq = (cfg.get("sequence_path") or "").split(".")[0]
    if not seq.startswith("/Game/"):
        raise StepError("sequence_config.sequence_path is not set or invalid: %r" % seq)
    fps = cfg.get("fps")
    dur = cfg.get("duration")
    if not isinstance(fps, int) or fps <= 0 or not isinstance(dur, int) or dur <= 0:
        raise StepError("sequence_config.fps and duration must be positive integers (frames)")
    for key in ("map", "render_config"):
        if not str(cfg.get(key) or "").startswith("/Game/"):
            raise StepError("sequence_config.%s is not set or invalid" % key)
    cams = cfg.get("cameras") or []
    if not cams:
        raise StepError("sequence_config.cameras is empty")
    for c in cams:
        loc, rot = c.get("location"), c.get("rotation") or {}
        if not c.get("name") or not isinstance(loc, list) or len(loc) != 3 or not all(k in rot for k in ("pitch", "yaw", "roll")):
            raise StepError("Invalid camera entry: %r" % c)
    return {"sequence": seq, "fps": fps, "duration": dur, "map": cfg["map"].split(".")[0],
            "render_config": cfg["render_config"].split(".")[0], "cameras": cams}


def print_plan(s, log):
    log.info("Plan:")
    log.info("  Sequence %s  %d fps, frames 0-%d (%.1f s)" % (s["sequence"], s["fps"], s["duration"], float(s["duration"]) / s["fps"]))
    n = len(s["cameras"])
    for i, c in enumerate(s["cameras"]):
        a, b = s["duration"] * i // n, s["duration"] * (i + 1) // n
        r = c["rotation"]
        log.info("  Camera %s (spawnable CineCamera, still) loc %s rot pitch %.2f yaw %.2f roll %.2f, cut frames %d-%d" % (
            c["name"], c["location"], r["pitch"], r["yaw"], r["roll"], a, b))
    log.info("  Render: map %s, config %s, executor local PIE" % (s["map"], s["render_config"]))


# ---------------------------------------------------------------- Unreal

def _dirty(unreal):
    return [p.get_name() for p in unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages()]


def create_sequence(unreal, s, log):
    if unreal.EditorAssetLibrary.does_asset_exist(s["sequence"]):
        raise StepError("%s already exists (not overwritten). Delete/rename it or change sequence_path." % s["sequence"])
    folder, name = s["sequence"].rsplit("/", 1)
    seq = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, unreal.LevelSequence, unreal.LevelSequenceFactoryNew())
    if seq is None:
        raise StepError("Could not create %s" % s["sequence"])
    seq.set_display_rate(unreal.FrameRate(s["fps"], 1))
    seq.set_playback_start(0)
    seq.set_playback_end(s["duration"])
    log.info("Created %s (%d fps, 0-%d)" % (s["sequence"], s["fps"], s["duration"]))

    cut_track = seq.add_track(unreal.MovieSceneCameraCutTrack)
    n = len(s["cameras"])
    for i, c in enumerate(s["cameras"]):
        a, b = s["duration"] * i // n, s["duration"] * (i + 1) // n
        binding = seq.add_spawnable_from_class(unreal.CineCameraActor)
        binding.set_display_name(c["name"])
        cam = binding.get_object_template()
        comp = None
        if cam is not None:
            comp = cam.get_component_by_class(unreal.CineCameraComponent)
            if comp is None:
                try:
                    comp = cam.get_editor_property("camera_component")
                except Exception:
                    comp = None
        if comp is not None:
            fs = comp.get_editor_property("focus_settings")
            fs.set_editor_property("focus_method", unreal.CameraFocusMethod.DISABLE)
            comp.set_editor_property("focus_settings", fs)
            log.info("  %s: autofocus disabled" % c["name"])
        else:
            log.warn("  %s: camera component not reachable, focus left at default" % c["name"])

        tr = binding.add_track(unreal.MovieScene3DTransformTrack)
        sec = tr.add_section()
        sec.set_range(0, s["duration"])
        ch = sec.get_all_channels()  # Location X,Y,Z, Rotation X(roll),Y(pitch),Z(yaw), Scale X,Y,Z, ...
        loc, r = c["location"], c["rotation"]
        values = [loc[0], loc[1], loc[2], r["roll"], r["pitch"], r["yaw"]]
        for k, v in enumerate(values):
            ch[k].add_key(unreal.FrameNumber(0), float(v))

        cut = cut_track.add_section()
        cut.set_range(a, b)
        cut.set_camera_binding_id(seq.get_portable_binding_id(seq, binding))
        log.info("  + camera %s, transform key at 0, camera cut %d-%d" % (c["name"], a, b))

    if not unreal.EditorAssetLibrary.save_loaded_asset(seq, False):
        raise StepError("Could not save %s" % s["sequence"])
    log.info("Saved %s" % s["sequence"])

    # read back
    got = [b.get_display_name() for b in seq.get_bindings()]
    log.info("Read back: bindings %s, camera cut sections %d, range %d-%d" % (
        got, len(cut_track.get_sections()), seq.get_playback_start(), seq.get_playback_end()))


def start_render(unreal, s, log):
    seq = unreal.load_asset(s["sequence"])
    if seq is None:
        raise StepError("%s does not exist; run with --apply first" % s["sequence"])
    cfg = unreal.load_asset(s["render_config"])
    if cfg is None:
        raise StepError("Render config %s not found" % s["render_config"])
    qs = unreal.get_editor_subsystem(unreal.MoviePipelineQueueSubsystem)
    if qs.is_rendering():
        raise StepError("A Movie Render Queue render is already running")
    queue = qs.get_queue()
    for j in list(queue.get_jobs()):
        queue.delete_job(j)
    job = queue.allocate_new_job(unreal.MoviePipelineExecutorJob)
    job.job_name = s["sequence"].rsplit("/", 1)[1]
    job.sequence = unreal.SoftObjectPath(s["sequence"] + "." + job.job_name)
    m = s["map"]
    job.map = unreal.SoftObjectPath(m + "." + m.rsplit("/", 1)[1])
    job.set_configuration(cfg)
    log.info("Queue job %s: sequence %s, map %s, config %s" % (job.job_name, s["sequence"], m, s["render_config"]))
    global _EXECUTOR
    _EXECUTOR = qs.render_queue_with_executor(unreal.MoviePipelinePIEExecutor)
    log.info("Render started (local PIE executor). Check LogMovieRenderPipeline / output folder for progress.")


_EXECUTOR = None


def run(apply=False, render=False):
    try:
        import unreal
    except ImportError:
        unreal = None
    log = Logger(unreal)
    result = {"step": STEP, "apply": apply, "render": render, "status": "error"}
    try:
        mode = "render" if render else ("apply" if apply else "dry-run")
        log.info("Starting %s (%s), root=%s" % (STEP, mode, ROOT))
        s = load_settings()
        result["settings"] = s
        print_plan(s, log)
        if unreal is None:
            if apply or render:
                raise StepError("--apply/--render only work inside Unreal Editor")
            log.info("Config OK (outside UE). Run inside Unreal Editor.")
        else:
            exists = unreal.EditorAssetLibrary.does_asset_exist(s["sequence"])
            log.info("  Sequence exists: %s; map exists: %s; config exists: %s" % (
                exists, unreal.EditorAssetLibrary.does_asset_exist(s["map"]),
                unreal.EditorAssetLibrary.does_asset_exist(s["render_config"])))
            if apply:
                d = _dirty(unreal)
                if d:
                    raise StepError("Unsaved maps, stopping: %s" % d)
                create_sequence(unreal, s, log)
            if render:
                start_render(unreal, s, log)
            if not apply and not render:
                log.info("Dry-run finished. --apply creates the sequence, --render starts the render.")
        result["status"] = "ok"
    except StepError as e:
        log.error("STOPPED: %s" % e)
        result["error"] = str(e)
    except Exception as e:
        log.error("STOPPED (unexpected): %r" % e)
        result["error"] = repr(e)
    finally:
        out = os.path.join(ROOT, "output", "%s_%s.json" % (STEP, log.stamp))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, default=str)
        log.info("Log: %s | Result: %s" % (log.path, out))
        log.close()
    return result


if __name__ == "__main__":
    args = sys.argv[1:]
    run(apply="--apply" in args, render="--render" in args)
