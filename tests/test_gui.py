from gui.app import CommandUndoHistory, process_command


def test_gui_process_command_reuses_pipeline():
    result = process_command("Create a folder called GUI Demo", dry_run=True)
    assert result["intent"] == "CREATE_FOLDER"
    assert result["params"]["name"] == "GUI Demo"
    assert result["success"]
    assert "[dry-run]" in result["message"]


def test_command_undo_history_restores_draft_without_executing_actions():
    history = CommandUndoHistory()
    history.record("")
    history.record("o")
    history.record("op")

    assert history.undo() == "op"
    assert history.undo() == "o"
    assert history.undo() == ""
    assert history.undo() is None
