import sys
import shutil
import subprocess
from typing import Dict, Any, Tuple
from core.logger import ara_logger

class InstallerAgent:
    """Verifies installed developer tools, checks versions, and prepares safe winget installation workflows."""

    def inspect_software(self, software_name: str) -> Dict[str, Any]:
        """
        Inspects if software is already installed on the system, checks version and PATH.
        Prevents redundant reinstallation.
        """
        soft = software_name.lower().strip()
        ara_logger.info(f"Inspecting system for software: '{soft}'")

        if soft in ["python", "python3"]:
            version_str = sys.version.split()[0]
            exec_path = sys.executable
            return {
                "software": "Python",
                "installed": True,
                "version": version_str,
                "path": exec_path,
                "in_path": True,
                "status": f"Python {version_str} is already installed and functional at '{exec_path}'. No reinstallation needed.",
                "requires_installation": False
            }

        elif soft in ["git"]:
            git_bin = shutil.which("git")
            if git_bin:
                try:
                    out = subprocess.check_output(["git", "--version"], text=True).strip()
                    return {
                        "software": "Git",
                        "installed": True,
                        "version": out,
                        "path": git_bin,
                        "requires_installation": False,
                        "status": f"Git is installed ({out})."
                    }
                except Exception:
                    pass
            return {
                "software": "Git",
                "installed": False,
                "version": None,
                "path": None,
                "requires_installation": True,
                "recommendation": "winget install --id Git.Git -e --source winget",
                "status": "Git is not installed or not in PATH."
            }

        elif soft in ["vscode", "vs code", "code"]:
            code_bin = shutil.which("code")
            if code_bin:
                return {
                    "software": "Visual Studio Code",
                    "installed": True,
                    "version": "Installed",
                    "path": code_bin,
                    "requires_installation": False,
                    "status": f"VS Code is installed at {code_bin}."
                }
            return {
                "software": "Visual Studio Code",
                "installed": False,
                "version": None,
                "path": None,
                "requires_installation": True,
                "recommendation": "winget install --id Microsoft.VisualStudioCode -e",
                "status": "VS Code is not in PATH."
            }

        elif soft in ["node", "nodejs"]:
            node_bin = shutil.which("node")
            if node_bin:
                out = subprocess.check_output(["node", "--version"], text=True).strip()
                return {
                    "software": "Node.js",
                    "installed": True,
                    "version": out,
                    "path": node_bin,
                    "requires_installation": False,
                    "status": f"Node.js {out} is installed."
                }
            return {
                "software": "Node.js",
                "installed": False,
                "version": None,
                "path": None,
                "requires_installation": True,
                "recommendation": "winget install --id OpenJS.NodeJS -e",
                "status": "Node.js is not installed."
            }

        else:
            found = shutil.which(soft)
            return {
                "software": software_name,
                "installed": bool(found),
                "path": found,
                "requires_installation": not bool(found),
                "status": f"Checked '{software_name}': {'Installed at ' + found if found else 'Not found in PATH.'}"
            }

    def prepare_installation_plan(self, software_name: str) -> Dict[str, Any]:
        """Generates a verified, human-approvable installation plan via winget or official source."""
        inspection = self.inspect_software(software_name)
        if not inspection["requires_installation"]:
            return {
                "proceed": False,
                "message": inspection["status"],
                "inspection": inspection
            }

        winget_bin = shutil.which("winget")
        has_winget = bool(winget_bin)

        plan = {
            "proceed": True,
            "software": software_name,
            "provider": "Windows Package Manager (winget)" if has_winget else "Official Website",
            "command": inspection.get("recommendation", f"winget install {software_name}"),
            "requires_admin": True,
            "warning": "This operation will download and run an installer on your Windows system. Explicit approval is required.",
            "inspection": inspection
        }
        return plan

installer_agent = InstallerAgent()
