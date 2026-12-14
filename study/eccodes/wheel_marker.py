"""Run explicitly with pytest after installing an ecCodes Windows wheel."""

from importlib.metadata import distribution

from packaging.requirements import Requirement


def test_windows_wheel_runtime_marker():
    dist = distribution("eccodes")
    assert any(p.as_posix() == "eccodes/eccodes.dll" for p in dist.files or ())
    requirements = [Requirement(line) for line in dist.requires or ()]
    runtime = [req for req in requirements if req.name == "eccodeslib"]
    assert len(runtime) == 1, "expected one conditional eccodeslib requirement"
    marker = runtime[0].marker
    assert marker is not None
    assert marker.evaluate({"platform_system": "Linux", "sys_platform": "linux"})
    assert marker.evaluate({"platform_system": "Darwin", "sys_platform": "darwin"})
    assert not marker.evaluate({"platform_system": "Windows", "sys_platform": "win32"})
