from . import auto_load
from . import ensure_modules
ensure_modules.ensure_modules()


bl_info = {
    "name": "MMD Uber Tools Collection",
    "author": "ShiinaManatsu",
    "description": "MMD pipline tools collection",
    "blender": (5, 0, 0),
    "version": (0, 4, 1),
    "location": "",
    "warning": "",
    "category": "Generic"
}

auto_load.init()


def register():
    auto_load.register()


def unregister():
    auto_load.unregister()


if __name__ == "__main__":
    register()
