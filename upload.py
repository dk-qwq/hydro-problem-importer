import mimetypes
import os
from pathlib import Path

import requests
from parse import get_problem_info


def prepare_problem(problem_path):
    root = Path(problem_path)
    folder = root / "testdata"
    try:
        if root.is_symlink() or not root.is_dir() or folder.is_symlink() or not folder.is_dir():
            raise ValueError("expected a local problem directory and testdata directory")
        info = get_problem_info(str(root) + os.sep)
        if not info or not all(str(info[k] or "").strip() for k in ("pid", "title", "content")):
            raise ValueError("missing pid, title or statement")
        files = sorted(folder.iterdir())
        if not files:
            raise ValueError("empty testdata")
        for path in files:
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"expected a regular file: {path.name}")
            with path.open("rb") as source:
                source.read(1)  # Check access without buffering the entire dataset.
        return info, files
    except (OSError, ValueError) as error:
        print(f"FAIL preflight {root}: {error}")
        return None


def upload_prepared(session, url, prepared):
    info, files = prepared
    pid = info["pid"]
    stage = "create"
    confirmed = 0
    try:
        response = session.post(f"{url}/problem/create", data=info, timeout=(5, 60))
        if response.status_code != 200:
            print(f"FAIL pid={pid} create HTTP {response.status_code}")
            return False
        for path in files:
            stage = f"upload {path.name}"
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            with path.open("rb") as source:
                response = session.post(
                    f"{url}/p/{pid}/files",
                    data={"filename": path.name, "type": "testdata", "operation": "upload_file"},
                    files={"file": (path.name, source, mime)},
                    timeout=(5, 60),
                )
            if response.status_code != 200:
                print(f"FAIL pid={pid} {stage} HTTP {response.status_code} prior_200={confirmed}/{len(files)}")
                return False
            confirmed += 1
    except (requests.RequestException, OSError) as error:
        print(f"FAIL pid={pid} {stage} {type(error).__name__} prior_200={confirmed}/{len(files)}; verify remote state")
        return False
    return True


def upload_problem(session: requests.Session, url: str, problem_path: str) -> bool:
    prepared = prepare_problem(problem_path)
    return prepared is not None and upload_prepared(session, url, prepared)
