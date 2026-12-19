"""Minimal setuptools hook keeping internal promo/device-flashing scripts out of the wheel."""
from setuptools import setup
from setuptools.command.build_py import build_py as _build_py

_EXCLUDED_SCRIPT_MODULES = frozenset({
    "promo_audio",
    "promo_render",
    "fastboot_ram_boot",
    "install_boot_feeder",
    "repack_bootimg",
    "verify_superpowers",
    "verify_v2_integrated",
    "verify_v3_fbe_frame_reflex",
    "verify_v5_upgrades",
})


class build_py(_build_py):
    def find_package_modules(self, package, package_dir):
        modules = super().find_package_modules(package, package_dir)
        if package == "aibridge.scripts":
            return [m for m in modules if m[1] not in _EXCLUDED_SCRIPT_MODULES]
        return modules


setup(cmdclass={"build_py": build_py})
