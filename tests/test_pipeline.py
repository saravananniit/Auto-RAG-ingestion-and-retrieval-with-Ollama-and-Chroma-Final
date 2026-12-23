from auto_rag.ingestion import pipeline


def actions():
    db = pipeline.manifest()
    try:
        return db.execute("SELECT action, added, kept, removed FROM runs ORDER BY id").fetchall()
    finally:
        db.close()


def test_new_modified_unchanged_deleted(workspace):
    data, col = workspace
    doc = data / "policy.md"
    doc.write_text("## A\n\nalpha\n\n## B\n\nbeta\n")

    assert pipeline.sync() == 0
    assert col.count() == 2

    assert pipeline.sync() == 0  # nothing changed, nothing logged
    assert actions() == [("new", 2, 0, 0)]

    doc.write_text("## A\n\nalpha\n\n## B\n\ngamma\n")
    pipeline.sync()
    assert actions()[-1] == ("modified", 1, 1, 1)

    doc.unlink()
    pipeline.sync()
    assert col.count() == 0
    assert actions()[-1] == ("deleted", 0, 0, 2)


def test_embedding_failure_keeps_old_chunks(workspace, monkeypatch):
    data, col = workspace
    doc = data / "a.txt"
    doc.write_text("original")
    pipeline.sync()

    def broken(texts):
        raise ConnectionError("Ollama is down")

    monkeypatch.setattr(pipeline, "embed", broken)
    doc.write_text("changed")
    assert pipeline.sync() == 1
    assert col.get()["documents"] == ["original"]


def test_unsupported_and_temp_files_are_ignored(workspace):
    data, _ = workspace
    for name in ("a.docx", ".hidden.txt", "~$open.txt"):
        (data / name).write_text("x")
    assert pipeline.list_files() == {}
