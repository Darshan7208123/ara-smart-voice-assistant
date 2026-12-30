from typing import Dict, Any
import psutil

class SystemMonitor:
    """Live Windows hardware and resource monitoring engine using psutil."""

    def get_metrics(self) -> Dict[str, Any]:
        """Collect current CPU, RAM, Disk, and Battery metrics."""
        cpu = psutil.cpu_percent(interval=None)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")
        battery = psutil.sensors_battery()

        bat_percent = battery.percent if battery else 100
        is_charging = battery.power_plugged if battery else True

        # Resource threshold warnings
        warnings = []
        if cpu > 90.0:
            warnings.append("High CPU utilization detected.")
        if ram.percent > 92.0:
            warnings.append("High RAM usage detected.")
        if disk.percent > 90.0:
            warnings.append("Low disk space on drive C:.")
        if battery and bat_percent < 20 and not is_charging:
            warnings.append("Battery low (<20%). Please connect power adapter.")

        return {
            "cpu_percent": round(cpu),
            "ram_percent": round(ram.percent),
            "ram_used_gb": round(ram.used / (1024**3), 1),
            "ram_total_gb": round(ram.total / (1024**3), 1),
            "disk_percent": round(disk.percent),
            "disk_free_gb": round(disk.free / (1024**3), 1),
            "battery_percent": round(bat_percent),
            "is_charging": is_charging,
            "has_battery": battery is not None,
            "warnings": warnings
        }

system_monitor = SystemMonitor()
