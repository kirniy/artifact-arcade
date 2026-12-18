#!/bin/bash
# Preserve camera/API keys/quest-entry settings; switch branding to КОШМАР ПЕРЕД РОЖДЕСТВОМ (hybrid Vertex AI + frame).
set -euo pipefail
REPO_DIR="${ARTIFACT_REMOTE_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
ENV_FILE="${ARTIFACT_ENV_FILE:-${REPO_DIR}/.env}"
[[ $# == 0 || ( $# == 1 && "$1" == --restart ) ]] || { echo 'Usage: activate-nightmare-photobooth.sh [--restart]' >&2; exit 2; }
cd "$REPO_DIR"
PYTHON_BIN="${VNVNC_PYTHON:-${REPO_DIR}/.venv/bin/python}"
[[ -x "$PYTHON_BIN" ]] || PYTHON_BIN=python3
PYTHONPATH=src "$PYTHON_BIN" - "$ENV_FILE" <<'PY'
import hashlib, json, os, subprocess, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path
from artifact.ai.client import VALID_IMAGE_GENERATION_MODELS
from artifact.modes.photobooth import PHOTOBOOTH_MENU_REGISTRY
from artifact.modes.photobooth_themes import THEMES

def require(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(msg)

root = Path.cwd()
theme = THEMES['nightmare']
manifest = json.loads((root / 'assets/idle/nightmare/manifest.json').read_text())
for filename, digest in manifest['files'].items():
    require(hashlib.sha256((root / filename).read_bytes()).hexdigest() == digest, f'NIGHTMARE asset changed: {filename}')
require(PHOTOBOOTH_MENU_REGISTRY.get('nightmare') == theme.id, 'NIGHTMARE missing from menu registry')
emblem = root / 'assets/images' / theme.logo_filename
require(hashlib.sha256(emblem.read_bytes()).hexdigest() == theme.required_reference_sha256, 'NIGHTMARE emblem hash mismatch')
video = root / 'assets/idle/nightmare/video' / theme.idle_video_filename
probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)]))
require(len(probe['streams']) == 1, 'NIGHTMARE idle video must have exactly 1 stream')
s = probe['streams'][0]
require(
    (s['width'], s['height'], s['codec_name'], s['pix_fmt'], s['avg_frame_rate']) == (128, 128, 'h264', 'yuv420p', '24000/1001'),
    f'Unexpected NIGHTMARE video stream params: {s}',
)
require(abs(float(probe['format']['duration']) - 30.113417) < 0.25, 'Unexpected NIGHTMARE video duration')
subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', str(video), '-f', 'null', '-'], check=True)

image_model = os.environ.get('NIGHTMARE_IMAGE_MODEL', 'gemini-3.1-flash-lite-image').strip() or 'gemini-3.1-flash-lite-image'
require(image_model in VALID_IMAGE_GENERATION_MODELS, f'Unsupported NIGHTMARE_IMAGE_MODEL: {image_model!r}')

env = Path(sys.argv[1])
text = env.read_text()
env_map = {}
for line in text.splitlines():
    if '=' in line and not line.lstrip().startswith('#'):
        k, _, v = line.partition('=')
        env_map[k.strip()] = v.strip()

has_vertex_key = any(item.strip().startswith('vertex:') for item in env_map.get('GEMINI_API_KEYS', '').split(',') if item.strip())
has_vertex_project = bool(env_map.get('GOOGLE_CLOUD_PROJECT') or os.environ.get('GOOGLE_CLOUD_PROJECT'))
if not (has_vertex_key or has_vertex_project):
    print('WARNING: .env has no vertex:PROJECT:LOCATION:KEY in GEMINI_API_KEYS or GOOGLE_CLOUD_PROJECT; AI calls will fall back to local portrait until Vertex keys are configured.', file=sys.stderr)

updates = {
    'PHOTOBOOTH_THEME': 'nightmare',
    'PHOTOBOOTH_MENU_MODES': 'nightmare',
    'PHOTOBOOTH_DEFAULT_THEME': 'nightmare',
    'PHOTOBOOTH_AI_ENABLED': 'true',
    'PHOTOBOOTH_LOCAL_PORTRAIT_ENABLED': 'true',
    'ARTIFACT_IMAGE_PROVIDER': 'vertex',
    'ARTIFACT_GEMINI_PROVIDER': 'vertex',
    'GEMINI_IMAGE_MODEL': image_model,
    'PHOTOBOOTH_PRINT_FORTUNES': 'false',
    'ARTIFACT_LEGACY_QUEST_PRINT_ENABLED': 'false',
    'ARTIFACT_CLUB_THEME_SCHEDULE': 'nightmare-2026',
    'ARTIFACT_WEEKLY_THEME_SCHEDULE_ENABLED': '1',
}
lines = [line for line in text.splitlines() if line.partition('=')[0].strip() not in updates]
lines.extend(f'{k}={v}' for k, v in updates.items())
new = '\n'.join(lines) + '\n'
if new == text:
    print(f'NIGHTMARE already configured (model={image_model}); no changes')
    sys.exit(0)
backup = env.with_name(env.name + '.before-nightmare-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
with backup.open('xb') as out:
    os.chmod(backup, env.stat().st_mode & 0o777)
    out.write(text.encode())
fd, tmp = tempfile.mkstemp(prefix='.env-nightmare-', dir=env.parent)
try:
    os.fchmod(fd, env.stat().st_mode & 0o777)
    with os.fdopen(fd, 'w') as out:
        out.write(new)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, env)
finally:
    if os.path.exists(tmp):
        os.unlink(tmp)
print(f'NIGHTMARE configured (model={image_model}); backup: {backup}')
PY
if [[ "${1:-}" == --restart ]]; then
  ARTIFACT_RESTART_SERVICES=artifact ARTIFACT_MARK_RESTART_PENDING=1 "$REPO_DIR/scripts/restart-artifact-if-idle.sh"
fi
