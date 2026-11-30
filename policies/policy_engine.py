"""Policy engine: decides whether a task is allowed to run."""
import os
from typing import Tuple


class PolicyEngine:
    def _init_(self, config: dict):
        rules = config["policies"]
        self.allowed_types = set(rules["allowed_task_types"])
        self.allowed_priorities = set(rules["allowed_priorities"])
        self.blocked_paths = {os.path.normpath(p) for p in rules["blocked_paths"]}

    def validate(self, task_type: str, parameters: dict, priority: str) -> Tuple[bool, str]:
        """Return (approved, reason)."""
        if task_type not in self.allowed_types:
            return False, f"task_type '{task_type}' is not allowed"

        if priority not in self.allowed_priorities:
            return False, f"priority '{priority}' is not allowed"

        if not isinstance(parameters, dict):
            return False, "parameters must be a JSON object"

        if task_type in ("backup", "cleanup"):
            path = parameters.get("path")
            if not path:
                return False, f"'{task_type}' requires a 'path' parameter"
            ok, reason = self._check_path(path)
            if not ok:
                return False, reason

        if task_type == "deploy" and not parameters.get("app"):
            return False, "'deploy' requires an 'app' parameter"

        return True, "approved"

    def _check_path(self, path: str) -> Tuple[bool, str]:
        if not isinstance(path, str) or not os.path.isabs(path):
            return False, "path must be an absolute path"
        if ".." in path.split("/"):
            return False, "path must not contain '..'"
        if os.path.normpath(path) in self.blocked_paths:
            return False, f"path '{path}' is protected"
        return True, "ok"
