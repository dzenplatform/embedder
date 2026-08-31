from pathlib import Path


def test_systemd_unit_contract() -> None:
    unit = (Path(__file__).parents[1] / "deploy/systemd/dzen-embedder-gpu.service").read_text()
    for required in (
        "User=deploy",
        "Group=deploy",
        "WorkingDirectory=/var/www/dzen-embedder",
        "Environment=DZEN_EMBEDDER_DEVICE=cuda",
        "EnvironmentFile=/etc/dzen-embedder/embedder.env",
        "ExecStart=/var/www/dzen-embedder/venv/bin/dzen-embedder-serve",
        "Restart=always",
        "TimeoutStopSec=90",
    ):
        assert required in unit
