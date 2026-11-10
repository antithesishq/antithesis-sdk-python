"""Locating the platform-produced assertion catalog for this process.

On the Antithesis platform, instrumentation writes one subdirectory per
instrumented app/service under a common parent directory (named by the
``ANTITHESIS_ASSERTION_CATALOG`` environment variable), each holding that
app's ``assertion_catalog.json`` and/or coverage symbol table. These helpers
decide which subdirectory belongs to the running process.
"""

import os
from inspect import currentframe
from typing import Optional


def _get_subdirs(dir_path: str) -> list:
    if not os.path.isdir(dir_path):
        return []
    walk_results = next(os.walk(dir_path))
    return walk_results[1]  # directories at index=1, files at index=2


def _recorded_instrumentation_module() -> Optional[str]:
    try:
        from antithesis._internal.coverage import get_instrumentation_module

        return get_instrumentation_module()
    except Exception:
        return None


def _marker_module_from_caller() -> Optional[str]:
    """The module named by the `# antithesis-module:` marker of the nearest frame
    outside the antithesis package -- i.e. the code that imported the SDK. Read
    statically from that module's file, so it works even though that module is still
    mid-import (its own module-level marker global would not be set yet)."""
    try:
        from antithesis._internal.coverage import resolve_module_from_marker
    except Exception:
        return None
    pkg_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # .../antithesis
    frame = currentframe()  # own frame is inside pkg_dir, so the loop skips it
    while frame is not None:
        filename = frame.f_code.co_filename
        try:
            outside = bool(filename) and not os.path.abspath(filename).startswith(pkg_dir)
        except OSError:
            outside = False
        if outside:
            module = resolve_module_from_marker(filename)
            if module is not None:
                return module
        frame = frame.f_back
    return None


def select_instrumentation_folder(from_path: str) -> Optional[str]:
    """Locate this program's instrumentation subdir under `from_path`. The subdir
    may hold an `assertion_catalog.json`, a coverage symbol table, or both (either
    phase can be disabled at build time), so callers check for the artifact they
    need. Returns None when the subdir cannot be determined."""
    module = _recorded_instrumentation_module()
    if module is not None:
        if os.path.isdir(os.path.join(from_path, module)):
            return module
        return None  # identity known but its subdir isn't here -> nothing to load

    # No recorded identity: use the importing module's marker if its subdir is present.
    marker = _marker_module_from_caller()
    if marker is not None and os.path.isdir(os.path.join(from_path, marker)):
        return marker

    # No marker (e.g. the SDK was first imported by uninstrumented code): a lone
    # subdir is unambiguous. With several, there is no way to tell which is ours.
    subdirs = _get_subdirs(from_path)
    return subdirs[0] if len(subdirs) == 1 else None
