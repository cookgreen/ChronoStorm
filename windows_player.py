"""Windows player entry point; original game assets are never bundled."""
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

def has_ra2(path):
    return path.is_dir() and any(p.is_file() and p.name.lower() == "ra2.mix" for p in path.iterdir())

def choose_args():
    import tkinter as tk
    from tkinter import filedialog, messagebox
    root = tk.Tk()
    root.withdraw()
    try:
        for folder in (ROOT / "assets" / "mix", ROOT):
            if has_ra2(folder):
                return ["--menu", "--assets", str(folder), "--edition", "ra2"]
        while True:
            choice = messagebox.askyesnocancel(
                "OpenCRS Alpha",
                "Select your own Red Alert 2 installation?\n\nYes: select the folder containing ra2.mix.\nNo: play the built-in prototype without original assets.\nCancel: exit.",
                parent=root)
            if choice is None:
                return None
            if not choice:
                return ["--demo-menu"]
            selected = filedialog.askdirectory(title="Select Red Alert 2 game folder", parent=root)
            if not selected:
                continue
            if has_ra2(Path(selected)):
                return ["--menu", "--assets", selected, "--edition", "ra2"]
            messagebox.showwarning("Missing game files", "Choose the directory containing ra2.mix. language.mix and multi.mix are recommended.", parent=root)
    finally:
        root.destroy()

def self_test():
    import pygame
    from Crypto.Cipher import Blowfish
    from parsers.lzo1x import decode_lzo1x
    from engine.core import EngineCore
    from game.retail_frontend import run_frontend
    from game.menu import run_menu
    from tkinter import Tk
    import xml.etree.ElementTree as ET
    from hashlib import sha256
    assert sha256((ROOT / "crs-logo.png").read_bytes()).hexdigest() == "c2e5d734a206870e78f1a389bb595ff39e02c1b668c807eae9356639620fb982"
    assert (ROOT / "OpenCRS.ico").is_file()
    assert (ROOT / "data" / "sidebar_sov.py").is_file()
    ET.parse(ROOT / "data" / "sidebar_sov.xml")
    from engine.rendering.native_ordered import backend,PreparedRender,render_jobs
    from engine.rendering.ordered_scene import IndexedPose
    from engine.rendering.ordered_voxel import Visibility
    from array import array
    native=backend()
    assert native is not None, "Native ordered DLL is missing or failed to load"
    probe=Visibility()
    native.replay(probe,array('I',[100|(42<<16)|(90<<24)]))
    assert probe.indices[100:102]==b'**' and probe.depth[100:102]==b'ZZ'
    hull=array('I',[0x4080|(42<<16)|(90<<24)])
    state=native.snapshot([hull])
    assert native.merge([],state)==bytes((0x80,0x40,42,0x81,0x40,42))
    palette=tuple((i,i,i) for i in range(256))
    pose=IndexedPose(native.merge([],state),b'')
    job=PreparedRender(native,([],state,b''),palette,(8,8),(4,68),True)
    assert job.finish(render_jobs(native,[job])[0])[0]==pose
    assert job.rgba==native.rgba(pose,palette,(8,8),(4,68),True,True)
    pygame.display.init()
    pygame.display.set_mode((64, 64))
    # Reproduce the Windows registry TypeError reported by a player.
    from unittest.mock import patch
    from engine import font_manager
    from game.ui.retail_skin import RetailSkin
    from game.ui.button import Button
    from game.ui.label import Label
    try:
        with patch.object(pygame.font, "SysFont", side_effect=TypeError("expected str, bytes or os.PathLike object, not int")):
            with patch.object(font_manager, "_system_fonts_failed", False):
                skin = RetailSkin()
                assert skin.font(18).render("ChronoStorm", True, (255, 255, 255)).get_width() > 0
                assert Button("test", 0, 0, 100, 30).font is not None
                assert Label("test", 0, 0, 100, 30, "Text", "left", 16).font is not None
                assert font_manager._system_fonts_failed
    finally:
        pygame.quit()
    print("OpenCRS packaged runtime and font crash regression passed.")

def run():
    os.chdir(ROOT)
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return
    if sys.argv[1:2] == ['--audit-maps']:
        from tools.map_compatibility_audit import main as audit_maps
        raise SystemExit(audit_maps(sys.argv[2:]))
    if sys.argv[1:2] == ['--ordered-backend-parity']:
        from tools.ordered_backend_parity import main as parity
        raise SystemExit(parity(sys.argv[2:]))
    if sys.argv[1:2] == ['--ordered-scene-stress']:
        from tools.ordered_scene_stress import main as scene_stress
        raise SystemExit(scene_stress(sys.argv[2:]))
    if sys.argv[1:2] == ['--ordered-runtime-audit']:
        from tools.ordered_runtime_audit import main as runtime_audit
        raise SystemExit(runtime_audit(sys.argv[2:]))
    if sys.argv[1:2] == ['--ordered-voxel-preview']:
        from tools.ordered_voxel_preview import main as ordered_preview
        raise SystemExit(ordered_preview(sys.argv[2:]))
    if sys.argv[1:2] == ['--audit-voxel-rle']:
        from tools.real_rle_audit import main as real_rle_audit
        raise SystemExit(real_rle_audit(sys.argv[2:]))
    if sys.argv[1:2] == ['--native-voxel-audit']:
        from tools.native_voxel_audit import main as native_audit
        raise SystemExit(native_audit(sys.argv[2:]))
    if sys.argv[1:2] == ['--visual-baseline']:
        from tools.visual_baseline_runner import main as baseline
        raise SystemExit(baseline(sys.argv[2:]))
    if sys.argv[1:2] == ['--voxel-lab']:
        from tools.voxel_lab import main as lab
        raise SystemExit(lab(sys.argv[2:]))
    if sys.argv[1:2] == ['--voxel-compare']:
        from tools.voxel_compare import main as compare
        raise SystemExit(compare(sys.argv[2:]))
    if sys.argv[1:2] == ['--voxel-calibrate']:
        from tools.voxel_calibration import main as calibrate
        raise SystemExit(calibrate(sys.argv[2:]))
    if not sys.argv[1:]:
        args = choose_args()
        if args is None:
            return
        sys.argv[1:] = args
    from main import main
    main()

if __name__ == "__main__":
    try:
        run()
    except Exception:
        log = ROOT / "OpenCRS-error.log"
        try:
            log.write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        traceback.print_exc()
        try:
            from tkinter import messagebox
            messagebox.showerror("OpenCRS error", "Startup failed. See OpenCRS-error.log next to the executable.")
        except Exception:
            pass
        raise SystemExit(1)
