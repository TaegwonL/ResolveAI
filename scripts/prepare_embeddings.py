import hashlib
import shutil
import tarfile
import tempfile
from pathlib import Path

from app.knowledge_vectors import MODEL_CACHE, MODEL_FILES, MODEL_SHA256


def prepare_model(cache: Path) -> None:
    with (cache / "onnx.tar.gz").open("rb") as archive:
        if hashlib.file_digest(archive, "sha256").hexdigest() != MODEL_SHA256:
            raise ValueError("Unexpected SHA-256 for the ONNX model archive")
    target = cache / "onnx"
    if target.is_dir() and all((target / filename).is_file() for filename in MODEL_FILES):
        return
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        staging = Path(temp) / "onnx"
        staging.mkdir()
        with tarfile.open(cache / "onnx.tar.gz", "r:gz") as archive:
            for filename in MODEL_FILES:
                member = archive.getmember(f"onnx/{filename}")
                if not member.isfile():
                    raise ValueError("Unexpected non-file member in model archive")
                with archive.extractfile(member) as source, (staging / filename).open("xb") as output:
                    shutil.copyfileobj(source, output)
        staging.rename(target)


if __name__ == "__main__":
    prepare_model(MODEL_CACHE)
    print("Verified local MiniLM model is ready.")
