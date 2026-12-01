# Step 02: Place BP_NameLevel in the persistent level (L_Main) with the list of sublevels to load.
#
# How it works in game (verified against BP_MainCharacter / reference map /Game/4D/LEVEL/00_MAIN4D):
#   BeginPlay -> StartLoadLevel -> GetAllActorsOfClass(BP_NameLevel)[0]
#   -> Load Stream Level for each name in the "Levels Name" variable (Name array, short names: "STRUC", "ARCH"...).
#   => Each persistent level has EXACTLY 1 BP_NameLevel, and "Levels Name" must contain every
#      Blueprint-streamed sublevel, including L_Light (if missing, that sublevel is never loaded).
#
# Default is DRY-RUN: open L_Main, read the sublevel list, print the plan, change nothing.
# Only places/updates the actor and saves L_Main when the --apply flag is given.
#
#   py "<path>/scripts/step_02_create_bp_level.py"            -> dry-run
#   py "<path>/scripts/step_02_create_bp_level.py" --apply    -> execute
#   python scripts/step_02_create_bp_level.py                 -> config check only (outside UE)
#
# Rules:
# - Template, variable name, and label come from config/blueprint_mapping.json (bp_level_*).
# - No BP_NameLevel in L_Main yet -> create 1 actor at the origin.
# - 1 actor exists -> keep the existing name order, only append missing sublevels.
#   A name in the list that matches no sublevel -> STOP (never auto-delete).
# - More than 1 actor, or a BP_NameLevel inside a sublevel -> STOP (the game only reads the first actor).
# - L_Main World Settings: GameMode Override = blueprint_mapping.main_game_mode (BP_Main_GameMode).
#   Currently None -> set it. Already correct -> skip. A different GameMode -> STOP (do not overwrite).
# - Nothing changed -> do not save. Only L_Main is saved.
# - Stop if any level has unsaved changes.

import datetime
import json
import os
import sys

STEP = "step_02_create_bp_level"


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
        text = "[S02] " + msg
        {"ERROR": self.ue.log_error, "WARN": self.ue.log_warning}.get(level, self.ue.log)(text)

    def info(self, msg):
        self._write("INFO", msg)

    def warn(self, msg):
        self._write("WARN", msg)

    def error(self, msg):
        self._write("ERROR", msg)

    def close(self):
        self._f.close()


def _load_json(name):
    with open(os.path.join(ROOT, "config", name), "r", encoding="utf-8") as f:
        return json.load(f)


def load_settings():
    cfg = _load_json("project_config.json")
    bp = _load_json("blueprint_mapping.json")
    template = bp.get("bp_level_template")
    prop = bp.get("bp_level_property")
    label = bp.get("bp_level_label") or "BP_NameLevel"
    if not template or not str(template).startswith("/Game"):
        raise StepError("blueprint_mapping.bp_level_template is not set or invalid: %r" % template)
    if not prop:
        raise StepError("blueprint_mapping.bp_level_property is not set")
    level_root = (cfg.get("level_root") or "").rstrip("/")
    main_level = cfg.get("main_level")
    if not level_root.startswith("/Game") or not main_level:
        raise StepError("project_config.level_root / main_level is not set")
    template = template.split(".")[0]
    game_mode = bp.get("main_game_mode")
    if game_mode:
        game_mode = game_mode.split(".")[0]
        if not game_mode.startswith("/Game"):
            raise StepError("blueprint_mapping.main_game_mode is invalid: %r" % game_mode)
    return {
        "game_mode": game_mode,
        "game_mode_class": ("%s.%s_C" % (game_mode, game_mode.rsplit("/", 1)[-1])) if game_mode else None,
        "template": template,
        "class_path": "%s.%s_C" % (template, template.rsplit("/", 1)[-1]),
        "property": prop,
        "label": label,
        "main_path": "%s/%s" % (level_root, main_level),
    }


# ---------------------------------------------------------------- Unreal helpers

def _pkg(level):
    # ULevel -> "/Game/Maps/L_Light"
    return level.get_outer().get_path_name().split(".")[0]


def _get_names(actor, prop):
    for key in (prop, prop.replace(" ", "_").lower()):
        try:
            return [str(n) for n in actor.get_editor_property(key)], key
        except Exception:
            continue
    raise StepError("Could not read variable '%s' on %s" % (prop, actor.get_name()))


def _set_names(unreal, actor, key, names):
    actor.set_editor_property(key, [unreal.Name(n) for n in names])
    got = [str(n) for n in actor.get_editor_property(key)]
    if got != names:
        raise StepError("Failed to set '%s' (read back: %s)" % (key, got))


def check_no_unsaved_maps(unreal):
    fn = getattr(unreal.EditorLoadingAndSavingUtils, "get_dirty_map_packages", None)
    if fn is None:
        return
    dirty = [p.get_name() for p in fn()]
    if dirty:
        raise StepError("Unsaved levels: %s. Save or discard the changes, then run again." % ", ".join(dirty))


def inspect(unreal, s, log):
    eal = unreal.EditorAssetLibrary
    if not eal.does_asset_exist(s["main_path"]):
        raise StepError("%s not found. Run Step 01 first." % s["main_path"])
    if not eal.does_asset_exist(s["template"]):
        raise StepError("Template %s not found" % s["template"])
    bp_class = unreal.load_class(None, s["class_path"])
    if bp_class is None:
        raise StepError("Could not load class %s" % s["class_path"])

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    world = ues.get_editor_world()
    current = world.get_path_name().split(".")[0] if world else None
    if current != s["main_path"]:
        check_no_unsaved_maps(unreal)
        if not les.load_level(s["main_path"]):
            raise StepError("Could not open %s" % s["main_path"])
        world = ues.get_editor_world()
    log.info("Opened %s" % s["main_path"])

    main_lower = s["main_path"].lower()
    sublevels = []
    for lvl in unreal.EditorLevelUtils.get_levels(world):
        p = _pkg(lvl)
        if p.lower() != main_lower:
            sublevels.append(p.rsplit("/", 1)[-1])
    if not sublevels:
        raise StepError("%s has no sublevels (has Step 01 been run?)" % s["main_path"])

    in_main, elsewhere = [], []
    # bp_class is an unreal.Class (BlueprintGeneratedClass), not a Python type -> isinstance cannot be used.
    is_child = unreal.MathLibrary.class_is_child_of
    for a in eas.get_all_level_actors():
        if is_child(a.get_class(), bp_class):
            (in_main if _pkg(a.get_level()).lower() == main_lower else elsewhere).append(a)
    if elsewhere:
        raise StepError("Found %s in sublevel(s): %s. The game only reads the first actor -> delete/move it manually to %s." % (
            s["label"], ", ".join("%s (%s)" % (a.get_actor_label(), _pkg(a.get_level())) for a in elsewhere),
            s["main_path"]))
    if len(in_main) > 1:
        raise StepError("%s has %d %s actors, only 1 is allowed: %s" % (
            s["main_path"], len(in_main), s["label"], ", ".join(a.get_actor_label() for a in in_main)))
    return world, bp_class, sublevels, (in_main[0] if in_main else None)


def inspect_game_mode(unreal, world, s):
    # Returns (world_settings, class to set, or None if already correct / not configured).
    if not s["game_mode"]:
        return None, None
    gm_class = unreal.load_class(None, s["game_mode_class"])
    if gm_class is None:
        raise StepError("Could not load GameMode %s" % s["game_mode_class"])
    if not unreal.MathLibrary.class_is_child_of(gm_class, unreal.GameModeBase.static_class()):
        raise StepError("%s is not a GameMode" % s["game_mode"])
    ws = world.get_world_settings()
    current = ws.get_editor_property("default_game_mode")
    if current is None:
        return ws, gm_class
    if current.get_path_name() == gm_class.get_path_name():
        return ws, None
    raise StepError("World Settings of %s uses GameMode %s, not %s. Not overwriting; change it manually or confirm." % (
        s["main_path"], current.get_path_name(), s["game_mode"]))


def plan_names(existing, sublevels):
    sub_lower = {n.lower(): n for n in sublevels}
    unknown = [n for n in existing if n.lower() not in sub_lower]
    if unknown:
        raise StepError("Levels Name contains names that are not sublevels of L_Main: %s. Fix manually or confirm deletion." %
                        ", ".join(unknown))
    have = {n.lower() for n in existing}
    added = [n for n in sublevels if n.lower() not in have]
    return list(existing) + added, added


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
        log.info("Template %s, variable '%s', persistent %s" % (s["template"], s["property"], s["main_path"]))

        if unreal is None:
            if apply:
                raise StepError("--apply only works inside Unreal Editor")
            summary["status"] = "config-ok"
            log.info("Config is valid. Run inside Unreal Editor to check the level.")
            return summary

        world, bp_class, sublevels, actor = inspect(unreal, s, log)
        log.info("Sublevels in %s: %s" % (s["main_path"], ", ".join(sublevels)))

        if actor is None:
            existing, key = [], None
            log.info("No %s yet -> will create a new one at (0,0,0)" % s["label"])
        else:
            existing, key = _get_names(actor, s["property"])
            log.info("Found %s (%s), current %s: %s" % (
                actor.get_actor_label(), actor.get_name(), s["property"], existing or "[]"))

        names, added = plan_names(existing, sublevels)
        summary["plan"] = {"sublevels": sublevels, "existing": existing, "final": names, "added": added,
                           "create_actor": actor is None}
        log.info("Plan %s = %s (added: %s)" % (s["property"], names, ", ".join(added) or "none"))

        ws, gm_to_set = inspect_game_mode(unreal, world, s)
        summary["plan"]["set_game_mode"] = s["game_mode"] if gm_to_set else None
        if not s["game_mode"]:
            log.warn("blueprint_mapping.main_game_mode is not set -> skipping GameMode Override")
        elif gm_to_set:
            log.info("Plan World Settings GameMode Override: None -> %s" % s["game_mode"])
        else:
            log.info("World Settings GameMode Override is already %s" % s["game_mode"])

        names_changed = actor is None or bool(added)
        if not names_changed and gm_to_set is None:
            summary["status"] = "ok-unchanged"
            log.info("No changes.")
            return summary

        if not apply:
            summary["status"] = "dry-run-ok"
            log.info("Dry-run complete. Run again with --apply to execute.")
            return summary

        check_no_unsaved_maps(unreal)
        if actor is None:
            les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
            set_current = getattr(les, "set_current_level_by_name", None)
            if set_current is not None:
                set_current(s["main_path"].rsplit("/", 1)[-1])
            eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
            actor = eas.spawn_actor_from_class(bp_class, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
            if actor is None:
                raise StepError("Could not create %s" % s["label"])
            if _pkg(actor.get_level()).lower() != s["main_path"].lower():
                where = _pkg(actor.get_level())
                eas.destroy_actor(actor)
                raise StepError("Actor was created in %s instead of %s (destroyed). Make L_Main the current level, then run again."
                                % (where, s["main_path"]))
            actor.set_actor_label(s["label"])
            _, key = _get_names(actor, s["property"])
            log.info("Created %s in %s" % (s["label"], s["main_path"]))

        if names_changed:
            _set_names(unreal, actor, key, names)
        if gm_to_set is not None:
            ws.set_editor_property("default_game_mode", gm_to_set)
            got = ws.get_editor_property("default_game_mode")
            if got is None or got.get_path_name() != gm_to_set.get_path_name():
                raise StepError("Failed to set GameMode Override")
            log.info("Set GameMode Override = %s" % s["game_mode"])
        if not unreal.EditorLoadingAndSavingUtils.save_map(world, s["main_path"]):
            raise StepError("Could not save %s" % s["main_path"])
        summary["status"] = "ok"
        log.info("Done: %s.%s = %s, GameMode = %s, saved %s" % (
            s["label"], s["property"], names, s["game_mode"], s["main_path"]))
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
