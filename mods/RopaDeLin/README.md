# Lin's Outfits for everyone (XCX-PC-PORT mod)

Many female gear pieces in Xenoblade Chronicles X: Definitive Edition have two models with the same name: the normal
one, and a variant (`_us`) that only Lin wears. This mod makes **every character wear Lin's variant** of those
121 pieces. Lin herself is unchanged.

**No game files are included.** The mod is built on your machine from your own copy of the game.

## Requirements

- XCX-PC-PORT with archive splice support (`.ard/<archive>/<offset>.bin`), included from this version on.
- Python 3.14+ (or older Python with `pip install pyzstd`, or the `zstd` command installed).
- The game version supported by the port (Switch 2 Edition 2.0.0 dump).

## Install

1. Copy this `RopaDeLin` folder into the port's `run/mods/` folder.
2. Run it once:

   ```bash
   python3 run/mods/RopaDeLin/make_mod.py
   ```

   It finds your romfs from `run/nxrt.ini`. If it cannot, pass the folder that holds `sts.arh` and `sts.ard`:

   ```bash
   python3 run/mods/RopaDeLin/make_mod.py /path/to/romfs
   ```

3. Start the game. The log (`run/xcx_boot.log`) shows `splice from RopaDeLin served`.

## Uninstall

Delete the `run/mods/RopaDeLin` folder, or run `make_mod.py --undo`, or disable it in `nxrt.ini` (`[mods] disabled = RopaDeLin`).

## How it works

The script reads the gear model table from `sts.ard`, points all six model columns of each piece at Lin's variant,
recompresses the table so it fits in its original slot, and writes it as `.ard/sts/<offset>.bin`. The runtime lays
those bytes over `sts.ard` when the game reads them. Nothing on disk in your dump is modified.
