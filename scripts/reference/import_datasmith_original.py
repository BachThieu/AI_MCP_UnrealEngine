import unreal

DS_FILE = r"D:\Rac\Datasmith\251 Station Street  SK8_170325_Explode.udatasmith"
LEVEL_PATH = "/Game/Maps/StationStreet251"
DEST_FOLDER = "/Game/Datasmith"
TEMPLATE = "/Engine/Maps/Templates/Template_Default"

log = unreal.log

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.EditorAssetLibrary

# 1. Datasmith folder
if not eas.does_directory_exist(DEST_FOLDER):
    eas.make_directory(DEST_FOLDER)

# 2. New level (or open it if it already exists)
if eas.does_asset_exist(LEVEL_PATH):
    les.load_level(LEVEL_PATH)
else:
    if not les.new_level_from_template(LEVEL_PATH, TEMPLATE):
        les.new_level(LEVEL_PATH)
les.save_current_level()
log("[DS] Level ready: " + LEVEL_PATH)

# 3. Import Datasmith directly into this level
scene = unreal.DatasmithSceneElement.construct_datasmith_scene_from_file(DS_FILE)
if scene is None:
    unreal.log_error("[DS] Could not open " + DS_FILE)
else:
    opts = scene.get_options(unreal.DatasmithImportOptions)
    if opts:
        opts.base_options.scene_handling = unreal.DatasmithImportScene.CURRENT_LEVEL
    result = scene.import_scene(DEST_FOLDER)
    scene.destroy_scene()
    if result.import_succeed:
        les.save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        log("[DS] DONE: %d meshes, %d actors" % (len(result.imported_meshes), len(result.imported_actors)))
    else:
        unreal.log_error("[DS] Import failed")
