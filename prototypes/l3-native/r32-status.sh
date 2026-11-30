#!/bin/sh
# Read the installed VR700 R3.2 XR services and the sockets named by their current session.
set -eu

systemctl show --property=Id,ActiveState,SubState xr-vr700.service xr-vr700-tracking.service
python3 - <<'PY'
import json
from pathlib import Path

session = json.loads(Path("/run/xr-vr700-session/session.json").read_text())
print("head_pose_socket=" + str(Path(session["public_socket"]).is_socket()).lower())
print("controller_pose_socket=" + str(Path(session["controller_pose_socket"]).is_socket()).lower())
PY
