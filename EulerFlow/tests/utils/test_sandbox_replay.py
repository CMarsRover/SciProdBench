# SPDX-FileCopyrightText: 2026 MiromindAI
#
# SPDX-License-Identifier: Apache-2.0

"""Tests for sandbox debug replay (.ipynb) and keep-alive cleanup.

Covers:
* ``build_replay_notebooks`` turns recorded ops jsonl into a valid nbformat v4
  notebook — python + command cells, stream/result/image/error outputs,
  monotonic execution_count, inline image/png preserved.
* ``cleanup_task_sandboxes(keep_alive=True)`` skips container removal and leaves
  the registry intact, returning host-port hints.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from miroflow.utils.sandbox_replay import build_notebook, build_replay_notebooks


SAMPLE_OPS = [
    {
        "execution_count": 1,
        "kind": "python",
        "source": "print('hi')\nx = 41 + 1\nx",
        "outputs": [
            {"type": "stream", "name": "stdout", "text": "hi\n"},
            {"type": "execute_result", "data": {"text/plain": "42"}},
        ],
        "exit_code": 0,
    },
    {
        "execution_count": 2,
        "kind": "python",
        "source": "import matplotlib.pyplot as plt; plt.plot([1,2,3]); plt.show()",
        "outputs": [
            {
                "type": "display_data",
                "data": {"image/png": "aW1hZ2VkYXRh", "text/plain": "<Figure>"},
            }
        ],
        "exit_code": 0,
    },
    {
        "execution_count": 3,
        "kind": "command",
        "source": "ls -1 /home/user",
        "outputs": [{"type": "stream", "name": "stdout", "text": "task_0\n"}],
        "exit_code": 0,
    },
    {
        "execution_count": 4,
        "kind": "python",
        "source": "1 / 0",
        "outputs": [
            {
                "type": "error",
                "ename": "ZeroDivisionError",
                "evalue": "division by zero",
                "traceback": ["Traceback...", "ZeroDivisionError: division by zero"],
            }
        ],
        "exit_code": 1,
    },
]


def test_build_notebook_structure():
    nb = build_notebook(SAMPLE_OPS, "sbx_test")

    assert nb["nbformat"] == 4
    # 1 markdown header + 4 op cells
    assert len(nb["cells"]) == 5
    assert nb["cells"][0]["cell_type"] == "markdown"
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code_cells) == 4

    # execution_count carried through, in order
    assert [c["execution_count"] for c in code_cells] == [1, 2, 3, 4]

    # command cell is rendered runnable with a bang prefix
    cmd_cell = code_cells[2]
    assert cmd_cell["source"].startswith("!ls -1")

    # stream + execute_result on the first cell
    out_types_1 = [o["output_type"] for o in code_cells[0]["outputs"]]
    assert out_types_1 == ["stream", "execute_result"]

    # inline image preserved in display_data
    img_out = code_cells[1]["outputs"][0]
    assert img_out["output_type"] == "display_data"
    assert "image/png" in img_out["data"]

    # error output mapped faithfully
    err_out = code_cells[3]["outputs"][0]
    assert err_out["output_type"] == "error"
    assert err_out["ename"] == "ZeroDivisionError"
    assert err_out["traceback"]


def test_savefig_artifact_embedded_inline(tmp_path: Path):
    """A figure saved with savefig (no inline image at run time) is embedded
    from the copied artifact so it renders in the replay."""
    from miroflow.utils.sandbox_replay import index_artifact_images

    artifacts = tmp_path / "artifacts" / "task_1"
    artifacts.mkdir(parents=True)
    png = artifacts / "pi_convergence.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n fake-png-bytes")

    ops = [
        {
            "execution_count": 1,
            "kind": "python",
            # savefig uses a variable, but the literal filename is still in source
            "source": "png_path = outdir / 'pi_convergence.png'\nplt.savefig(png_path)",
            "outputs": [{"type": "stream", "name": "stdout", "text": "done\n"}],
            "exit_code": 0,
        }
    ]
    img_index = index_artifact_images(tmp_path / "artifacts")
    nb = build_notebook(ops, "sbx_x", img_index)

    cell = [c for c in nb["cells"] if c["cell_type"] == "code"][0]
    img_outs = [
        o
        for o in cell["outputs"]
        if o["output_type"] == "display_data" and "image/png" in o.get("data", {})
    ]
    assert len(img_outs) == 1
    # base64 of the fake bytes is present
    import base64

    assert img_outs[0]["data"]["image/png"] == base64.b64encode(
        png.read_bytes()
    ).decode("ascii")


def test_inline_image_not_duplicated_by_embed(tmp_path: Path):
    """If a cell already emitted an inline image (plt.show path), the savefig
    embed must not add a duplicate."""
    from miroflow.utils.sandbox_replay import index_artifact_images

    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "fig.png").write_bytes(b"x")

    ops = [
        {
            "execution_count": 1,
            "kind": "python",
            "source": "plt.savefig('fig.png'); plt.show()",
            "outputs": [
                {"type": "display_data", "data": {"image/png": "already"}}
            ],
            "exit_code": 0,
        }
    ]
    nb = build_notebook(ops, "sbx_x", index_artifact_images(artifacts))
    cell = [c for c in nb["cells"] if c["cell_type"] == "code"][0]
    img_outs = [
        o for o in cell["outputs"] if "image/png" in (o.get("data") or {})
    ]
    assert len(img_outs) == 1
    assert img_outs[0]["data"]["image/png"] == "already"


def test_build_notebook_is_valid_nbformat_if_available():
    """If nbformat happens to be installed, the notebook must validate."""
    nbformat = pytest.importorskip("nbformat")
    nb = build_notebook(SAMPLE_OPS, "sbx_test")
    nbformat.validate(nbformat.from_dict(nb))


def test_build_replay_notebooks_writes_per_sandbox(tmp_path: Path):
    ops_dir = tmp_path / "ops"
    ops_dir.mkdir()
    (ops_dir / "sbx_a.jsonl").write_text(
        "\n".join(json.dumps(op) for op in SAMPLE_OPS), encoding="utf-8"
    )
    # sbx_b has no ops file → skipped silently
    dest = tmp_path / "artifacts"

    written = build_replay_notebooks(ops_dir, ["sbx_a", "sbx_b"], dest)

    assert len(written) == 1
    nb_path = dest / "sbx_a.replay.ipynb"
    assert nb_path == written[0]
    assert nb_path.exists()
    parsed = json.loads(nb_path.read_text(encoding="utf-8"))
    assert parsed["metadata"]["sandbox_id"] == "sbx_a"
    assert len([c for c in parsed["cells"] if c["cell_type"] == "code"]) == 4


def test_build_replay_notebooks_no_ops_dir(tmp_path: Path):
    written = build_replay_notebooks(tmp_path / "missing", ["sbx_a"], tmp_path / "out")
    assert written == []


def test_keep_alive_skips_destroy_and_prune(tmp_path: Path, monkeypatch):
    from miroflow.utils import sandbox_cleanup

    registry_path = tmp_path / "sandboxes" / "registry.json"
    registry_path.parent.mkdir(parents=True)
    registry_path.write_text(
        json.dumps(
            {
                "sbx_keep": {
                    "sandbox_id": "sbx_keep",
                    "container_name": "sbx_keep",
                    "host_port": 49170,
                }
            }
        ),
        encoding="utf-8",
    )

    # No real docker: containers report not-alive so copy is skipped; destroy
    # must never be invoked on the keep-alive path.
    monkeypatch.setattr(sandbox_cleanup, "_container_alive", lambda c: False)
    destroyed: list[str] = []
    monkeypatch.setattr(
        sandbox_cleanup,
        "_destroy_container",
        lambda c: destroyed.append(c) or True,
    )

    summary = sandbox_cleanup.cleanup_task_sandboxes(
        plan_file=tmp_path / "plan.json",  # missing → no plan-sourced ids
        output_dir=tmp_path / "out",
        report_path=None,
        registry_path=registry_path,
        keep_alive=True,
        debug=False,
    )

    assert destroyed == []  # nothing torn down
    assert summary["destroyed"] == []
    assert summary["kept_alive"] == [
        {"sandbox_id": "sbx_keep", "host_port": 49170, "container_name": "sbx_keep"}
    ]
    # registry left intact (not pruned)
    assert "sbx_keep" in json.loads(registry_path.read_text(encoding="utf-8"))


def test_default_path_destroys(tmp_path: Path, monkeypatch):
    from miroflow.utils import sandbox_cleanup

    registry_path = tmp_path / "sandboxes" / "registry.json"
    registry_path.parent.mkdir(parents=True)
    registry_path.write_text(
        json.dumps({"sbx_gone": {"sandbox_id": "sbx_gone", "host_port": 1}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(sandbox_cleanup, "_container_alive", lambda c: False)
    destroyed: list[str] = []
    monkeypatch.setattr(
        sandbox_cleanup,
        "_destroy_container",
        lambda c: destroyed.append(c) or True,
    )

    summary = sandbox_cleanup.cleanup_task_sandboxes(
        plan_file=tmp_path / "plan.json",
        output_dir=tmp_path / "out",
        report_path=None,
        registry_path=registry_path,
        keep_alive=False,
        debug=False,
    )

    assert destroyed == ["sbx_gone"]
    assert summary["destroyed"] == ["sbx_gone"]
    # registry pruned
    assert json.loads(registry_path.read_text(encoding="utf-8")) == {}
