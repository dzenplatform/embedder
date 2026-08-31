from dzen_embedder.deployment import render_systemd_unit


def test_systemd_unit_contract() -> None:
    unit = render_systemd_unit(
        user="deploy",
        group="deploy",
        working_directory="/srv/embedder",
        python="/srv/embedder/venv/bin/python",
        model_id="deepvk/USER-bge-m3",
        model_dir="/srv/embedder/models/embedder",
        cuda_visible_devices="0",
    )
    for required in (
        "User=deploy",
        "Group=deploy",
        "WorkingDirectory=/srv/embedder",
        "DZEN_EMBEDDER_MODEL_DIR=/srv/embedder/models/embedder",
        "CUDA_VISIBLE_DEVICES=0",
        "ExecStart=/srv/embedder/venv/bin/python -m dzen_embedder.app",
        "Restart=always",
        "TimeoutStopSec=90",
    ):
        assert required in unit
