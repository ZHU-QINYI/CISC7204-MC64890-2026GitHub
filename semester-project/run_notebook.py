"""Rebuild the notebook, HTML and Python export using this Python interpreter."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import sys

import nbformat
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager
from nbclient import NotebookClient
from nbconvert import HTMLExporter, PythonExporter


ROOT = Path(__file__).resolve().parent
NOTEBOOK = ROOT / "CISC7204_Macao_Trade_Property_Project_English.ipynb"


def replace_text(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(value, encoding="utf-8")
    temporary.replace(path)


def report_cell(cell, cell_index, **_):
    if cell.cell_type == "code":
        print(f"Completed code cell {cell_index}", flush=True)


def main():
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    with TemporaryDirectory(prefix="macao_qa_", dir=ROOT) as temporary:
        scratch = Path(temporary)
        kernel = scratch / "kernels" / "macao-rebuild"
        kernel.mkdir(parents=True)
        spec = {"argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                "display_name": "Macao project rebuild", "language": "python"}
        (kernel / "kernel.json").write_text(json.dumps(spec), encoding="utf-8")
        manager = KernelManager(kernel_name="macao-rebuild",
                                kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernel.parent)]),
                                connection_file=str(scratch / "connection.json"))
        environment = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg",
                           JUPYTER_RUNTIME_DIR=str(scratch / "runtime"),
                           IPYTHONDIR=str(scratch / "ipython"), MPLCONFIGDIR=str(scratch / "matplotlib"))
        client = NotebookClient(notebook, km=manager, timeout=240, startup_timeout=60,
                                allow_errors=False, on_cell_executed=report_cell)
        client.execute(cwd=str(ROOT), env=environment, cleanup_kc=True)
    nbformat.validate(notebook)
    html, _ = HTMLExporter(template_name="lab").from_notebook_node(notebook)
    script, _ = PythonExporter().from_notebook_node(notebook)
    replace_text(NOTEBOOK.with_suffix(".html"), html)
    replace_text(NOTEBOOK.with_suffix(".py"), script)
    replace_text(NOTEBOOK, nbformat.writes(notebook))
    print("Fresh-kernel execution and exports completed.", flush=True)


if __name__ == "__main__":
    main()
