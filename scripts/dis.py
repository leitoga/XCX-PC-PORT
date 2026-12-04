# Desensambla: dis.py <nso> <offset_hex> <n_instr>
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recomp'))
from nxrecomp.image import Image
import capstone
img = Image.from_nso(open(sys.argv[1], 'rb').read(), 0, 'm')
off, n = int(sys.argv[2], 16), int(sys.argv[3])
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
for i in md.disasm(bytes(img.mem[off:off + 4 * n]), off):
    print('%8x  %s %s' % (i.address, i.mnemonic, i.op_str))
