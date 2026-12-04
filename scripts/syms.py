# Busca símbolos definidos en un módulo NSO: syms.py <nso> <nombre> <patron...>  (imprime offsets en el módulo)
import os, sys, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recomp'))
from nxrecomp.image import Image
img = Image.from_nso(open(sys.argv[1], 'rb').read(), 0, sys.argv[2])
syms = [s for s in img.symbols() if s[4] and s[3]]
dem = subprocess.run(['c++filt'], input='\n'.join(s[0] for s in syms), capture_output=True, text=True).stdout.split('\n')
for s, d in zip(syms, dem):
    if all(p in d for p in sys.argv[3:]):
        print('+0x%x size 0x%x  %s' % (s[4], s[5], d))
