import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from upload import prepare_problem, upload_prepared


def main():
    root = Path("data")
    if root.is_symlink() or not root.is_dir():
        print("FAIL missing or invalid data directory")
        return 1
    jobs = []
    seen = set()
    try:
        for folder in sorted(root.iterdir()):
            if folder.is_symlink():
                print(f"FAIL linked entry {folder}")
                return 1
            if not folder.is_dir():
                continue
            prepared = prepare_problem(folder)
            if prepared is None:
                return 1
            pid = str(prepared[0]["pid"]).strip()
            if pid in seen:
                print(f"FAIL duplicate pid={pid}")
                return 1
            seen.add(pid)
            jobs.append(prepared)
    except OSError as error:
        print(f"FAIL preflight {error}")
        return 1
    if not jobs:
        print("FAIL no problem directories")
        return 1

    load_dotenv()
    url = os.getenv("url")
    data = {"uname": os.getenv("uname"), "password": os.getenv("password")}
    if not url or not all(data.values()):
        print("FAIL missing configuration")
        return 1
    with requests.Session() as session:
        try:
            login = session.post(f"{url}/login?redirect=%2Fp", data=data, timeout=(5, 60))
        except requests.RequestException as error:
            print(f"FAIL login {type(error).__name__}")
            return 1
        if login.status_code != 200:
            print(f"FAIL login HTTP {login.status_code}")
            return 1
        for job in jobs:
            if not upload_prepared(session, url, job):
                return 1
            print(f"OK pid={job[0]['pid']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
