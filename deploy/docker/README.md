# Image dependency maintenance

`constraints.txt` selects the tested text inference stack. `requirements.txt`
freezes the shared Python 3.12 Linux dependencies. Dockerfile installs the exact
PyTorch wheel from a single explicit backend index first, then installs the shared
snapshot under the constraints. PyTorch's CUDA wheel pins its NVIDIA dependencies.
Do not add torchvision or torchaudio unless a supported model actually requires them;
if added, pin matching versions and the same backend as PyTorch.

To refresh the shared snapshot with uv (without modifying the local venv):

```sh
uv pip compile pyproject.toml \
  --constraint deploy/docker/constraints.txt \
  --python-version 3.12 --python-platform linux \
  --extra-index-url https://download.pytorch.org/whl/cpu \
  --index-strategy unsafe-best-match \
  --no-annotate --no-header --output-file /tmp/embedder-requirements.txt
sed '/^torch==/d' /tmp/embedder-requirements.txt > deploy/docker/requirements.txt
```

The extra index is used only during resolution; release builds obtain torch
explicitly from its selected backend index and other packages from PyPI.
Review the diff, build both CPU architectures and CUDA amd64, check imports,
then run actual model inference on CPU and on supported NVIDIA hardware.
A successful CUDA cross-build only verifies packages/imports, not GPU execution.
Do not update the CUDA/PyTorch baseline based only on a newer version number:
check the GPU architectures compiled into the wheel and test the supported cards.

Release tag policy: `VERSION-cpu`, `VERSION-cu126`; moving aliases `cpu`, `cu126`,
and `latest` (CPU). One CPU manifest contains linux/amd64 and linux/arm64.
No MPS Linux image, no implicit backend fallback, no bundled model weights.

GitHub publishing needs `DOCKERHUB_TOKEN`; use a repository-scoped push token when
available. Do not store credentials in this directory or the build context.
