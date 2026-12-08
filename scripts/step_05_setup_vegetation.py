# Step 05: Replace the low-poly SketchUp trees with new trees.
#
# Rule (confirmed with the user 2026-12-08, config/vegetation_mapping.json):
# - Tree group = a plain `Actor` whose label matches group_name_regex (default "(^|_)TREE(_|$)": TREE, TREE_2,
#   TREE_DEMO_EX, TREE_PROPOSED, TREE_CONTEXT, TREE_EXIS ...). Its old trees = direct children that are
#   StaticMeshActors with no children of their own. Anything else under the group is left alone and listed.
# - EXISTING groups (label contains one of existing_keywords, default "EXIS"):
#     one foliage instance of existing_foliage_type at each old tree position (same level, random yaw and
#     scale foliage_scale_min..max, fixed random_seed), then the old tree actors are deleted. The group actor is kept.
# - All OTHER tree groups (demolition, proposed, context ...):
#     the old tree actors are deleted and one tree_blueprint actor is spawned at each old position
#     (rotation yaw tree_yaw, uniform world scale tree_scale), attached under the same group (keep world),
#     same outliner folder. The group actor (and so its 4D parent) is kept.
# - Levels: every sublevel of the main level except the lighting level.
#
# Runs as DRY-RUN by default (lists groups and old trees, changes nothing). Only changes / saves with --apply.
#   py "<path>/scripts/step_05_setup_vegetation.py"                     -> dry-run
#   py "<path>/scripts/step_05_setup_vegetation.py" --apply --only TREE_DEMO_EX  -> one group only
#   py "<path>/scripts/step_05_setup_vegetation.py" --apply             -> all groups
#   python scripts/step_05_setup_vegetation.py                          -> config check only (outside UE)
# Stops if any level has unsaved changes, and stops WITHOUT saving the level on any mismatch.
# Only the levels that were changed are saved.

import datetime
import json
import os
import random
import re
import sys

STEP = "step_05_setup_vegetation"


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
        text = "[S05] " + msg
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
    veg = _load_json("vegetation_mapping.json")
    level_root = (cfg.get("level_root") or "").rstrip("/")
    main_level, light_level = cfg.get("main_level"), cfg.get("light_level")
    if not level_root.startswith("/Game") or not main_level:
        raise StepError("project_config.level_root / main_level is not set")
    bp = (veg.get("tree_blueprint") or "").split(".")[0]
    ft = (veg.get("existing_foliage_type") or "").split(".")[0]
    for key, val in (("tree_blueprint", bp), ("existing_foliage_type", ft)):
        if not val.startswith("/Game"):
            raise StepError("vegetation_mapping.%s is not set or invalid: %r" % (key, val))
    try:
        rx = re.compile(veg.get("group_name_regex") or r"(^|_)TREE(_|$)", re.IGNORECASE)
    except re.error as e:
        raise StepError("vegetation_mapping.group_name_regex is invalid: %s" % e)
    smin, smax = float(veg.get("foliage_scale_min", 1.0)), float(veg.get("foliage_scale_max", 1.0))
    if smin <= 0 or smax < smin:
        raise StepError("foliage_scale_min / foliage_scale_max are invalid: %s / %s" % (smin, smax))
    scale = float(veg.get("tree_scale", 1.0))
    if scale <= 0:
        raise StepError("tree_scale must be > 0")
    return {
        "main_path": "%s/%s" % (level_root, main_level),
        "light_name": light_level,
        "group_rx": rx,
        "existing_keywords": [k.upper() for k in (veg.get("existing_keywords") or ["EXIS"])],
        "bp": bp,
        "bp_class_path": "%s.%s_C" % (bp, bp.rsplit("/", 1)[-1]),
        "tree_scale": scale,
        "tree_yaw": float(veg.get("tree_yaw", 0.0)),
        "foliage_type": ft,
        "fol_min": smin,
        "fol_max": smax,
        "fol_yaw": bool(veg.get("foliage_random_yaw", True)),
        "seed": int(veg.get("random_seed", 5)),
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


def _mesh_name(a):
    try:
        m = a.static_mesh_component.static_mesh
        return m.get_name() if m else None
    except Exception:
        return None


def scan_level(unreal, s):
    # -> list of groups {actor, label, kind, trees[], other[]}
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    groups = []
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() != "Actor":
            continue
        label = a.get_actor_label()
        if not s["group_rx"].search(label):
            continue
        kind = "existing" if any(k in label.upper() for k in s["existing_keywords"]) else "blueprint"
        trees, other = [], []
        for c in a.get_attached_actors():
            if c.get_class().get_name() == "StaticMeshActor" and not c.get_attached_actors():
                trees.append(c)
            else:
                other.append(c)
        groups.append({"actor": a, "label": label, "kind": kind, "trees": trees, "other": other})
    groups.sort(key=lambda g: g["label"])
    return groups


def _counts(trees):
    out = {}
    for t in trees:
        k = _mesh_name(t) or "?"
        out[k] = out.get(k, 0) + 1
    return out


def foliage_instance_count(unreal, world, mesh_path):
    # Instances of this mesh in all InstancedFoliageActors of the open level.
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    n = 0
    for a in eas.get_all_level_actors():
        if a.get_class().get_name() != "InstancedFoliageActor":
            continue
        for comp in a.get_components_by_class(unreal.FoliageInstancedStaticMeshComponent):
            m = comp.static_mesh
            if m and m.get_path_name().split(".")[0] == mesh_path:
                n += comp.get_instance_count()
    return n


def do_existing(unreal, world, g, s, ft, log):
    mesh = ft.get_editor_property("mesh")
    mesh_path = mesh.get_path_name().split(".")[0]
    rng = random.Random("%d:%s" % (s["seed"], g["label"]))
    xfs = []
    for t in sorted(g["trees"], key=lambda x: x.get_actor_label()):
        loc = t.get_actor_location()
        yaw = rng.uniform(0.0, 360.0) if s["fol_yaw"] else 0.0
        sc = rng.uniform(s["fol_min"], s["fol_max"])
        xfs.append(unreal.Transform(loc, unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw), unreal.Vector(sc, sc, sc)))
    before = foliage_instance_count(unreal, world, mesh_path)
    unreal.InstancedFoliageActor.add_instances(world, ft, xfs)
    after = foliage_instance_count(unreal, world, mesh_path)
    if after - before != len(xfs):
        raise StepError("%s: expected %d new foliage instances in this level, found %d (before %d, after %d). "
                        "Reload the level WITHOUT saving." % (g["label"], len(xfs), after - before, before, after))
    log.info("   %s: added %d foliage instances of %s (level now has %d)" % (g["label"], len(xfs), mesh.get_name(), after))
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for t in g["trees"]:
        if not eas.destroy_actor(t):
            raise StepError("%s: could not delete %s. Reload the level WITHOUT saving." % (g["label"], t.get_actor_label()))
    log.info("   %s: deleted %d old tree actors" % (g["label"], len(g["trees"])))
    return {"label": g["label"], "foliage_added": len(xfs), "deleted": len(g["trees"])}


def do_blueprint(unreal, g, s, bp_class, log):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    group = g["actor"]
    groot = group.root_component
    gmob = groot.get_editor_property("mobility") if groot else None
    keep = unreal.AttachmentRule.KEEP_WORLD
    trees = sorted(g["trees"], key=lambda x: x.get_actor_label())
    spots = [(t.get_actor_location(), str(t.get_folder_path())) for t in trees]
    for t in trees:
        if not eas.destroy_actor(t):
            raise StepError("%s: could not delete %s. Reload the level WITHOUT saving." % (g["label"], t.get_actor_label()))
    spawned = []
    for i, (loc, folder) in enumerate(spots, 1):
        a = eas.spawn_actor_from_class(bp_class, loc, unreal.Rotator(roll=0.0, pitch=0.0, yaw=s["tree_yaw"]))
        if a is None:
            raise StepError("%s: could not spawn %s. Reload the level WITHOUT saving." % (g["label"], s["bp"]))
        a.set_actor_label("%s_BP_%02d" % (g["label"], i))
        a.set_actor_scale3d(unreal.Vector(s["tree_scale"], s["tree_scale"], s["tree_scale"]))
        r = a.root_component
        if r is not None and gmob is not None and gmob != unreal.ComponentMobility.STATIC \
                and r.get_editor_property("mobility") == unreal.ComponentMobility.STATIC:
            r.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.attach_to_actor(group, "None", keep, keep, keep, False)
        if folder and folder != "None":
            a.set_folder_path(folder)
        p = a.get_attach_parent_actor()
        if p is None or p.get_name() != group.get_name():
            raise StepError("%s: could not attach %s to the group. Reload the level WITHOUT saving." % (
                g["label"], a.get_actor_label()))
        nl = a.get_actor_location()
        if abs(nl.x - loc.x) > 0.5 or abs(nl.y - loc.y) > 0.5 or abs(nl.z - loc.z) > 0.5:
            raise StepError("%s: %s moved after attach. Reload the level WITHOUT saving." % (g["label"], a.get_actor_label()))
        spawned.append(a.get_actor_label())
    log.info("   %s: deleted %d old trees, placed %d x %s (scale %.2f) under the group" % (
        g["label"], len(trees), len(spawned), s["bp"].rsplit("/", 1)[-1], s["tree_scale"]))
    return {"label": g["label"], "deleted": len(trees), "placed": len(spawned)}


# ---------------------------------------------------------------- main

def run(apply=False, only=None):
    try:
        import unreal
    except ImportError:
        unreal = None

    log = Logger(unreal)
    summary = {"step": STEP, "mode": "apply" if apply else "dry-run", "only": only, "started": log.stamp,
               "in_unreal": unreal is not None, "status": "failed", "levels": {}}
    try:
        log.info("Starting %s (%s), root=%s" % (STEP, summary["mode"], ROOT))
        s = load_settings()
        log.info("Tree groups: label matches /%s/; existing keywords %s -> foliage %s; others -> %s (scale %.2f, yaw %.0f)"
                 % (s["group_rx"].pattern, s["existing_keywords"], s["foliage_type"], s["bp"], s["tree_scale"], s["tree_yaw"]))
        if unreal is None:
            if apply:
                raise StepError("--apply only works inside Unreal Editor")
            summary["status"] = "config-ok"
            log.info("Config is valid. Run inside Unreal Editor to scan the levels.")
            return summary

        eal = unreal.EditorAssetLibrary
        for p in (s["bp"], s["foliage_type"], s["main_path"]):
            if not eal.does_asset_exist(p):
                raise StepError("%s not found" % p)
        bp_class = unreal.load_class(None, s["bp_class_path"])
        if bp_class is None:
            raise StepError("Could not load class %s" % s["bp_class_path"])
        ft = unreal.load_asset(s["foliage_type"])
        if not isinstance(ft, unreal.FoliageType_InstancedStaticMesh) or ft.get_editor_property("mesh") is None:
            raise StepError("%s is not a static mesh FoliageType with a mesh" % s["foliage_type"])

        check_no_unsaved_maps(unreal)
        levels = list_sublevels(unreal, s)
        log.info("Levels to scan: %s" % ", ".join(l.rsplit("/", 1)[-1] for l in levels))

        totals = {"groups": 0, "old_trees": 0, "foliage": 0, "blueprint": 0}
        for path in levels:
            world = open_level(unreal, path)
            name = path.rsplit("/", 1)[-1]
            groups = scan_level(unreal, s)
            if only:
                groups = [g for g in groups if g["label"].lower() == only.lower()]
            if not groups:
                continue
            info = summary["levels"][name] = {"groups": [], "done": []}
            for g in groups:
                p = g["actor"].get_attach_parent_actor()
                gi = {"label": g["label"], "kind": g["kind"], "parent": p.get_actor_label() if p else None,
                      "old_trees": len(g["trees"]), "meshes": _counts(g["trees"]),
                      "left_alone": [c.get_actor_label() for c in g["other"]]}
                info["groups"].append(gi)
                log.info("%s / %s (parent %s): %s, %d old trees %s%s" % (
                    name, g["label"], gi["parent"],
                    "EXISTING -> foliage" if g["kind"] == "existing" else "-> blueprint tree",
                    len(g["trees"]), gi["meshes"],
                    ", left alone: %s" % ", ".join(gi["left_alone"]) if gi["left_alone"] else ""))
                totals["groups"] += 1
                totals["old_trees"] += len(g["trees"])
                totals["foliage" if g["kind"] == "existing" else "blueprint"] += len(g["trees"])
            if not apply:
                continue
            changed = False
            for g in groups:
                if not g["trees"]:
                    continue
                if g["kind"] == "existing":
                    info["done"].append(do_existing(unreal, world, g, s, ft, log))
                else:
                    info["done"].append(do_blueprint(unreal, g, s, bp_class, log))
                changed = True
            if changed:
                if not unreal.EditorLoadingAndSavingUtils.save_map(world, path):
                    raise StepError("Could not save %s" % path)
                log.info("Saved %s" % path)

        if apply:
            open_level(unreal, s["main_path"])
        summary["totals"] = totals
        summary["status"] = "ok" if apply else "dry-run-ok"
        log.info("%s: %d tree groups, %d old trees -> %d foliage instances + %d blueprint trees." % (
            "Done" if apply else "Dry-run complete (run with --apply to execute)",
            totals["groups"], totals["old_trees"], totals["foliage"], totals["blueprint"]))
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
    only_label = argv[argv.index("--only") + 1] if "--only" in argv else None
    run(apply="--apply" in argv, only=only_label)
