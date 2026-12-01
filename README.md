# Unreal AI Automation

1. Put the .udatasmith file and its accompanying asset folder in input/datasmith/.
2. Put the CSV in input/datatable/.
3. Fill in config/project_config.json and the mappings.
4. Open Unreal Editor and enable the Python Editor Script Plugin and Datasmith Importer.
5. Open Codex/Claude in this folder and ask it to check the inputs and prepare the pipeline.

This is a framework, not yet a fully automatic pipeline. The original scripts are kept unchanged in scripts/reference; they have hard-coded paths and save packages, so they are not run automatically. Steps 01–06 need real scripts to be implemented or completed, tested in UE, and registered in the registry. MCP is not yet configured.
