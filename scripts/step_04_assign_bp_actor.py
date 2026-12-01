# Step 04: Replace ID-named Datasmith actors with BP_Actor_Control, IN PLACE.
#
# Rules (confirmed with the user 2026-12-01):
# - Levels: every sublevel of the main level (L_Main) except the lighting level (L_Light).
# - Candidate actors: plain Datasmith `Actor` objects whose label starts with "<ID>_" (e.g. 18462_FCD_RMN_GF_Z3_SOUTH)
#   AND whose ID is a row name in the Data Table (DT_Data). Every StaticMeshActor (or any other class) is skipped.
#   Labels with an ID that is not in the Data Table (e.g. 2_L0_FACADE) are skipped and listed.
# - Replace = "Replace Selected Actors with" (EditorLevelLibrary.convert_actors): no spawn + delete by hand, the outliner
#   tree must stay the same (same parent, same children, same transform, same label, same folder). After each
#   replacement this is verified; the script re-attaches / re-labels if the editor did not keep something, and stops on a
#   mismatch (the level is NOT saved in that case).
# - Row Name is NOT set here: Actor_Control.SetValueFromDatatable (called from the construction script) sets it from the
#   actor label (text before the first "_"). The script only keeps the label unchanged and re-runs the construction script.
# - Config: config/blueprint_mapping.json -> bp_actor_template, project_config.json -> datatable.asset_path.
#
# Runs as DRY-RUN by default (lists matches, changes nothing). Only replaces / saves with --apply.
#   py "<path>/scripts/step_04_assign_bp_actor.py"                  -> dry-run
#   py "<path>/scripts/step_04_assign_bp_actor.py" --apply --limit 1 -> test on the first matching actor only
#   py "<path>/scripts/step_04_assign_bp_actor.py" --apply --only 18404_FCD_RMN_GF_Z4_WEST -> test on one actor by label
#   py "<path>/scripts/step_04_assign_bp_actor.py" --apply           -> replace all matches
#   python scripts/step_04_assign_bp_actor.py                        -> config check only (outside UE)
# Stops if any level has unsaved changes. Only the levels that were changed are saved.

import datetime
import json
import os
import re
import sys

STEP = "step_04_assign_bp_actor"
ID_RE = re.compile(r"^(\d+)_")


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
        text = "[S04] " + msg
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
    template = (bp.get("bp_actor_template") or "").split(".")[0]
    if not template.startswith("/Game"):
        raise StepError("blueprint_mapping.bp_actor_template is not set or invalid: %r" % bp.get("bp_actor_template"))
    level_root = (cfg.get("level_root") or "").rstrip("/")
    main_level, light_level = cfg.get("main_level"), cfg.get("light_level")
    if not level_root.startswith("/Game") or not main_level:
        raise StepError("project_config.level_root / main_level is not set")
    dt = ((cfg.get("datatable") or {}).get("asset_path") or "").split(".")[0]
    if not dt.startswith("/Game"):
        raise StepError("project_config.datatable.asset_path is not set")
    return {
        "template": template,
        "class_path": "%s.%s_C" % (template, template.rsplit("/", 1)[-1]),
        "datatable": dt,
        "main_path": "%s/%s" % (level_root, main_level),
        "light_name": light_level,
    }


# ---------------------------------------------------------------- Unreal helpers

def _pkg(level):
    return level.get_outer().get_path_name().split(".")[0]


def check_no_unsaved_maps(unreal):
    fn = getattr(unreal.EditorLoadingAndSavingUtils, "get_dirty_map_packages", None)
    if fn is None:
        return
    dirty = [p.get_name() for p in fn()]
    if dirty:
        raise StepError("Unsaved levels: %s. Save or discard the changes, then run again." % ", ".join(dirty))


def open_level(unreal, path):
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    world = ues.get_editor_world()
    if not world or world.get_path_name().split(".")[0] != path:
        if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(path):
            raise StepError("Could not open %s" % path)
        world = ues.get_editor_world()
    return world


def list_sublevels(unreal, s):
    world = open_level(unreal, s["main_path"])
    main_lower = s["main_path"].lower()
    out = []
    for lvl in unreal.EditorLevelUtils.get_levels(world):
        p = _pkg(lvl)
        name = p.rsplit("/", 1)[-1]
        if p.lower() == main_lower or name.lower() == (s["light_name"] or "").lower():
            continue
        out.append(p)
    if not out:
        raise StepError("%s has no Datasmith sublevels (has Step 01 been run?)" % s["main_path"])
    return out


def scan_level(unreal, bp_class, row_ids):
    # -> (candidates, skipped[(label, reason)])
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    is_child = unreal.MathLibrary.class_is_child_of
    cands, skipped = [], []
    for a in eas.get_all_level_actors():
        cls = a.get_class()
        label = a.get_actor_label()
        m = ID_RE.match(label)
        if not m:
            continue
        if cls.get_name() != "Actor":
            if not is_child(cls, bp_class):
                skipped.append((label, "class %s (only plain Actor is replaced)" % cls.get_name()))
            continue
        if m.group(1) not in row_ids:
            skipped.append((label, "ID %s not in Data Table" % m.group(1)))
            continue
        cands.append(a)
    return cands, skipped


def _same_xf(a, b, tol=0.01):
    la, lb = a.get_actor_location(), b.get_actor_location()
    return abs(la.x - lb.x) < tol and abs(la.y - lb.y) < tol and abs(la.z - lb.z) < tol


def replace_actor(unreal, old, bp_class, log):
    label = old.get_actor_label()
    parent = old.get_attach_parent_actor()
    children = list(old.get_attached_actors())
    folder = str(old.get_folder_path())
    old_loc = old.get_actor_location()
    child_names = sorted(c.get_name() for c in children)

    # The editor drops / destroys the attached children of the actor being replaced (seen in test 2026-12-01:
    # "children changed after replace"). So detach them first (keeping their world transform), replace the actor,
    # then attach the very same child actors to the new actor.
    rule = unreal.DetachmentRule.KEEP_WORLD
    for c in children:
        c.detach_from_actor(rule, rule, rule)
    log.info("   %s: detached %d child(ren): %s" % (label, len(children), ", ".join(child_names) or "-"))

    res = unreal.EditorLevelLibrary.convert_actors([old], bp_class, "")
    if not res or res[0] is None:
        raise StepError("convert_actors returned nothing for %s. Children are detached in the open level: "
                        "reload the level WITHOUT saving." % label)
    new = res[0]
    for c in children:
        if not unreal.SystemLibrary.is_valid(c):
            raise StepError("%s: child actor was destroyed by the replace. Reload the level WITHOUT saving." % label)
        # Unreal refuses (silently) to attach a Static component to a Movable parent. BP_Actor_Control's root is
        # Movable and Datasmith mesh actors are Static -> make the child Movable first (found in test 2026-12-01).
        croot = c.root_component
        if croot is not None and new.root_component is not None:
            cm, pm = croot.get_editor_property("mobility"), new.root_component.get_editor_property("mobility")
            if cm == unreal.ComponentMobility.STATIC and pm != unreal.ComponentMobility.STATIC:
                croot.set_mobility(unreal.ComponentMobility.MOVABLE)
                log.info("   %s: child %s mobility Static -> Movable (needed to attach under %s)" % (
                    label, c.get_actor_label(), new.get_class().get_name()))
        c.attach_to_actor(new, "None", unreal.AttachmentRule.KEEP_WORLD,
                          unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
        ap = c.get_attach_parent_actor()
        if ap is None or ap.get_name() != new.get_name():
            raise StepError("%s: could not attach child %s to the new actor. Reload the level WITHOUT saving." % (
                label, c.get_actor_label()))
    if new.get_class().get_name() != bp_class.get_name():
        raise StepError("%s was converted to %s, not %s" % (label, new.get_class().get_name(), bp_class.get_name()))

    fixes = []
    if new.get_actor_label() != label:
        new.set_actor_label(label)
        fixes.append("label")
    if str(new.get_folder_path()) != folder:
        new.set_folder_path(folder)
        fixes.append("folder")
    np = new.get_attach_parent_actor()
    if (np.get_name() if np else None) != (parent.get_name() if parent else None):
        if parent is not None:
            new.attach_to_actor(parent, "None", unreal.AttachmentRule.KEEP_WORLD,
                                unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
        fixes.append("parent")
    have = {c.get_name() for c in new.get_attached_actors()}
    for c in children:
        if c.get_name() not in have:
            c.attach_to_actor(new, "None", unreal.AttachmentRule.KEEP_WORLD,
                              unreal.AttachmentRule.KEEP_WORLD, unreal.AttachmentRule.KEEP_WORLD, False)
            fixes.append("child " + c.get_name())

    # verify
    np = new.get_attach_parent_actor()
    if (np.get_name() if np else None) != (parent.get_name() if parent else None):
        raise StepError("%s: parent changed after replace" % label)
    got = sorted(c.get_name() for c in new.get_attached_actors())
    if got != child_names:
        raise StepError("%s: children changed after replace (before %s, after %s). Reload the level WITHOUT saving."
                        % (label, child_names, got))
    if not _same_xf(new, type("X", (), {"get_actor_location": lambda self: old_loc})()):
        raise StepError("%s: location changed after replace" % label)
    # The construction script already ran when the actor was created (Row Name / dates are filled in, verified in test
    # 2026-12-01). Re-run it only if this API version has the function (it is not in every UE Python build).
    rerun = getattr(new, "rerun_construction_scripts", None)
    if rerun is not None:
        rerun()
    return {"label": label, "children": len(children), "fixed": fixes}


# ---------------------------------------------------------------- main

def run(apply=False, limit=None, only=None):
    try:
        import unreal
    except ImportError:
        unreal = None

    log = Logger(unreal)
    summary = {"step": STEP, "mode": "apply" if apply else "dry-run", "limit": limit, "started": log.stamp,
               "in_unreal": unreal is not None, "status": "failed", "levels": {}}
    try:
        log.info("Starting %s (%s%s), root=%s" % (STEP, summary["mode"], ", limit %d" % limit if limit else "", ROOT))
        s = load_settings()
        log.info("Template %s, Data Table %s, main level %s" % (s["template"], s["datatable"], s["main_path"]))
        if unreal is None:
            if apply:
                raise StepError("--apply only works inside Unreal Editor")
            summary["status"] = "config-ok"
            log.info("Config is valid. Run inside Unreal Editor to scan the levels.")
            return summary

        eal = unreal.EditorAssetLibrary
        for p in (s["template"], s["datatable"], s["main_path"]):
            if not eal.does_asset_exist(p):
                raise StepError("%s not found" % p)
        bp_class = unreal.load_class(None, s["class_path"])
        if bp_class is None:
            raise StepError("Could not load class %s" % s["class_path"])
        dt = unreal.load_asset(s["datatable"])
        row_ids = {str(n) for n in unreal.DataTableFunctionLibrary.get_data_table_row_names(dt)}
        log.info("Data Table has %d rows" % len(row_ids))
        if not row_ids:
            raise StepError("Data Table %s is empty (run Step 01 / 03 first)" % s["datatable"])

        check_no_unsaved_maps(unreal)
        levels = list_sublevels(unreal, s)
        log.info("Levels to process: %s" % ", ".join(l.rsplit("/", 1)[-1] for l in levels))

        remaining = limit
        total = 0
        for path in levels:
            if remaining is not None and remaining <= 0:
                break
            world = open_level(unreal, path)
            cands, skipped = scan_level(unreal, bp_class, row_ids)
            name = path.rsplit("/", 1)[-1]
            info = {"matches": len(cands), "skipped": [list(x) for x in skipped], "replaced": []}
            summary["levels"][name] = info
            log.info("%s: %d actor(s) to replace, %d skipped" % (name, len(cands), len(skipped)))
            for lab, why in skipped:
                log.info("   skip %s: %s" % (lab, why))
            for a in cands:
                log.info("   match %s (%s)" % (a.get_actor_label(), a.get_name()))
            if only:
                cands = [a for a in cands if a.get_actor_label().lower() == only.lower()]
                log.info("   --only %s -> %d actor(s)" % (only, len(cands)))
            if not apply or not cands:
                continue

            if remaining is not None:
                cands = cands[:remaining]
            for a in cands:
                r = replace_actor(unreal, a, bp_class, log)
                info["replaced"].append(r)
                total += 1
                log.info("   replaced %s (children kept: %d%s)" % (
                    r["label"], r["children"], ", fixed: " + ", ".join(r["fixed"]) if r["fixed"] else ""))
            if remaining is not None:
                remaining -= len(cands)
            if not unreal.EditorLoadingAndSavingUtils.save_map(world, path):
                raise StepError("Could not save %s" % path)
            log.info("Saved %s" % path)

        if apply:
            open_level(unreal, s["main_path"])
        summary["replaced_total"] = total
        summary["status"] = "ok" if apply else "dry-run-ok"
        log.info("%s. Replaced %d actor(s)." % ("Done" if apply else "Dry-run complete (run with --apply to execute)", total))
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
    argv = sys.argv[1:]
    lim = None
    if "--limit" in argv:
        lim = int(argv[argv.index("--limit") + 1])
    only_label = argv[argv.index("--only") + 1] if "--only" in argv else None
    run(apply="--apply" in argv, limit=lim, only=only_label)
