# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/abundance india/abundance-motion-studio/scripts/studio_launcher.py'],
    pathex=['C:/abundance india/abundance-motion-studio/scripts', 'C:/abundance india/abundance-motion-studio/src'],
    binaries=[],
    datas=[('C:/abundance india/abundance-motion-studio/build/studio_seed', 'seed')],
    hiddenimports=['ad_scene_editor', 'animation', 'audio', 'audio_timeline', 'blender_preview', 'cache', 'characters', 'cinematic', 'compiler', 'creative', 'encoder', 'engine', 'graphics', 'hyperframes_adapter', 'imagegen', 'library', 'muxer', 'narration', 'plate_adapter', 'render_device', 'rig2d', 'scene_registry', 'sound_effects', 'templates', 'timeline', 'transitions', 'tts', 'validator', 'valley', 'voice_audio', 'world_build', 'scenes', 'scenes.ad_scene', 'scenes.atom', 'scenes.atom_renderer', 'scenes.atom_vertical', 'scenes.text_flow'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'pytest', 'torch', 'IPython'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AMS Studio',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AMS Studio',
)
