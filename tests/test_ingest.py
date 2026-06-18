"""Runnable check for the file-ingestion logic. `python tests/test_ingest.py`."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from mc import ingest


def main() -> int:
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "README.md"), "w") as f:
            f.write("# Atlas\nA billing API. Working on the retry endpoint.")
        with open(os.path.join(d, "main.py"), "w") as f:
            f.write("def retry(invoice_id):\n    ...\n")
        with open(os.path.join(d, "logo.bin"), "wb") as f:
            f.write(b"\x00\x01\x02\x03")
        nm = os.path.join(d, "node_modules")
        os.mkdir(nm)
        with open(os.path.join(nm, "lib.js"), "w") as f:
            f.write("module.exports = {}\n")

        ctx = ingest.build_context(d)
        paths = {fe.path for fe in ctx.files}

        assert "README.md" in paths, paths
        assert "main.py" in paths, paths
        assert "logo.bin" not in paths, "binary file should be skipped"
        assert not any("node_modules" in p for p in paths), "node_modules should be skipped"
        assert "# Atlas" in ctx.blob
        assert "retry" in ctx.blob

    print("test_ingest: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
