from . import auto_load
import os

PACKAGE_PATH = os.path.dirname(__file__)
PACKAGE_NAME = __package__

auto_load.init()


def register():
    auto_load.register()


def unregister():
    auto_load.unregister()


if __name__ == "__main__":
    register()
