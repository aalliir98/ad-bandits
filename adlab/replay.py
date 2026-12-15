"""Build a small offline teaching aid from the completed synthetic run."""
import json
from dataclasses import asdict
from pathlib import Path

from .experiment import Run


def write_replay(run: Run, path: Path, policy="Random", mode="delayed"):
    examples = {}
    for f in run.feedback:
        i = f.impression
        if not i.clicked:
            kind = "no_click"
        elif not f.installed:
            kind = "no_install"
        elif f.observed_day == i.day:
            kind = "same_day"
        elif f.observed_day - i.day >= 2:
            kind = "delayed"
        else:
            continue
        examples.setdefault(kind, asdict(f))
        if len(examples) == 4:
            break
    data = {"days": [asdict(d) for d in run.daily], "examples": list(examples.values())}
    template = Path(__file__).with_name("replay.html").read_text(encoding="utf-8")
    template = template.replace("{{policy}}", policy).replace("{{mode}}", mode)
    path.write_text(template.replace("/*DATA*/", json.dumps(data)), encoding="utf-8")
