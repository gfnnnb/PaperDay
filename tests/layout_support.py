"""Layout tests require both PDF tools and the optional browser toolchain."""
from importlib.util import find_spec
import unittest
import translation_skill as skill
from sources import UserError

def available():
    try:
        skill.check()
        return all(find_spec(name) is not None for name in ('PIL','pymupdf'))
    except UserError:
        return False

requires_layout = unittest.skipUnless(available(), 'Install PDF and translation tools with ./setup.sh')
