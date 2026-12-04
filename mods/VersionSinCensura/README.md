# Uncensored Version — inverse of the Ultra Censored Version (XCX-PC-PORT mod)

Many female gear pieces in Xenoblade Chronicles X: Definitive Edition have two models with the same name: the normal
one, and a more covered `_us` variant that only Lin wears. The Ultra Censored Version makes **every character** wear Lin's `_us`
variant. This mod does the **inverse**: it points the six model columns back to the **normal** model, so Lin (and
everyone else) use the normal piece again.

**No game files are included.** The mod is built on your machine from your own copy of the game. The launcher can
build it from the installer or the Mods tab; by hand you can also run `make_mod.py`.

## Requirements

- XCX-PC-PORT with archive splice support (`.ard/<archive>/<offset>.bin`), included from this version on.
- The game version supported by the port (Switch 2 Edition 2.0.0 dump).

## Install

- From the launcher: enable **Normal outfits (inverse)** in the installer, or use the Mods tab.
- By hand:

  1. Copy this `RopaNormal` folder into the port's `run/mods/` folder.
  2. Run it once:

     ```bash
     python3 run/mods/RopaNormal/make_mod.py
     ```

  3. Make sure `RopaDeLin` is disabled (both edit the same table). In `run/nxrt.ini`:

     ```ini
     [mods]
     disabled = RopaDeLin
     ```

  4. Start the game. The log (`run/xcx_boot.log`) shows `splice from RopaNormal served`.

## Uninstall

Delete the `run/mods/RopaNormal` folder, or run `make_mod.py --undo`, or disable it in `nxrt.ini`
(`[mods] disabled = RopaNormal`).

## How it works

The script reads the gear model table from `sts.ard`, copies the **normal** model offset (`Resource1`) into the six
model columns of the 121 pieces that had a `_us` variant, recompresses the table so it fits in its original slot, and
writes it as `.ard/sts/<offset>.bin`. The runtime lays those bytes over `sts.ard` when the game reads them. Nothing on
disk in your dump is modified.
