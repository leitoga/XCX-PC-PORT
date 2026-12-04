# SPDX-License-Identifier: GPL-3.0-or-later
"""Xenoblade Chronicles X: Definitive Edition - Nintendo Switch 2 Edition (title 0400453019AA8001, v2.0.0).

Prueba de viabilidad: misma disposición de módulos que el XC2 (ruta de 4 módulos, todos NSO0).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from nxrecomp.config import GameConfig, ModuleSpec          # noqa: E402


class Config(GameConfig):
    name = 'xcxns2'
    title_id = '0400453019AA8001'
    version = 'NS2 Edition 2.0.0'
    build_id = 'CECD404955035A51747C746CFA652E10D3EBBBB2'
    modules = [
        ModuleSpec('main', 0x7100000000, 'main'),
        ModuleSpec('sdk', 0x7500000000, 'sdk'),
        ModuleSpec('subsdk0', 0x7600000000, 'subsdk0'),
        ModuleSpec('rtld', 0x7700000000, 'rtld'),
    ]
    overrides = {}
    # rtld 0x0: la entrada del proceso. rtld 0x16b0: el mismo punto que el XC2 tiene en 0x1470 (b.eq tras el prólogo).
    extra_entries = {'rtld': [0x0, 0x16b0]}
    patches = None
