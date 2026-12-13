"""Build the local slide deck with the Node presentation runtime."""
import os
import subprocess
import tempfile
from pathlib import Path
from shutil import copyfile

root=Path(__file__).resolve().parents[1]
deps=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies"
node=Path(os.getenv("RUNTIME_NODE",deps/"node/bin/node"))
packages=Path(os.getenv("RUNTIME_NODE_MODULES",deps/"node/node_modules"))
skills=sorted((Path.home()/".codex/plugins/cache/openai-primary-runtime/presentations").glob("*/skills/presentations"))
skill=os.getenv("SKILL_DIR",str(skills[-1]) if skills else "")
if not skill or not node.exists():
    raise SystemExit("Set SKILL_DIR, RUNTIME_NODE and RUNTIME_NODE_MODULES to rebuild the presentation.")
os.environ["RUNTIME_NODE_MODULES"]=str(packages)
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d).resolve()
    (tmp/"node_modules").symlink_to(packages)
    script=tmp/"deck.mjs"
    copyfile(root/"tools/deck.mjs",script)
    subprocess.run([node,"--check",script],check=True)
    subprocess.run([node,script,tmp,skill,os.getenv("RUNTIME_PYTHON",str(deps/"python/bin/python3"))],cwd=root,check=True)
    copyfile(tmp/"out/deck.pptx",root/"docs/EmbodiedArena.pptx")
    subprocess.run([os.getenv("RUNTIME_PYTHON",str(deps/"python/bin/python3")),root/"tools/show.py",tmp],cwd=root,check=True)
