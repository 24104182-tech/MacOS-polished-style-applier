"""Picom rule helper for Task View and Control Center glass surfaces."""

from __future__ import annotations

TASK_VIEW_RULE = (
    '  { match = "class_g = \'kalios-task-view\' || class_g = \'KaliOS-Task-View\'"; '
    'shadow = false; corner-radius = 0; blur-background = true; fade = true; },'
)
CONTROL_CENTER_RULE = (
    '  { match = "class_g = \'kalios-control-center\' || class_g = \'KaliOS-Control-Center\'"; '
    'shadow = false; corner-radius = 0; blur-background = true; fade = true; },'
)
