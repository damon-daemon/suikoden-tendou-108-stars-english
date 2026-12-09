# Suikoden: Tendō 108 Stars — English Translation

A fan translation of **Suikoden: Tendō 108 Stars** (水滸伝・天導一〇八星, Koei; PlayStation version, 1998)
into English. It is a strategy game based on the Chinese novel *Water Margin* and the sequel to
*Bandit Kings of Ancient China*: you pick one of the heroes of the novel, raise your banner at a
mountain fort, gather outlaws (the 108 Stars of Destiny), build up your forts, deal with the other
bands and fight the government's troops, until you can bring down the villains at the Song court.
The game was only released in Japan.

> **This is a full machine translation.** All of the game's text was translated from
> Japanese by an AI model, not by a human translator, and it has not been
> proofread by a fluent Japanese speaker. Expect occasional mistranslations, awkward
> phrasing and inconsistent terms. Corrections are welcome.

> **This is a beta.** All of the game's text is in English, but only the first years of
> scenario 1 (as Lu Zhishen) have been seen on screen: the new-game screens, the command menus,
> the information screens, building, marching, battles, captives, envoys, plots, feasts, the
> tournament, the Jin invasion, saving and loading, and the watch mode. Most story events, the
> other scenarios and the good endings have not been seen. Expect some text that is squeezed,
> cut short or wrapped oddly later on.

This repository contains the English text and the tools that build the patch.
It does **not** contain the game, any of its data, or the Japanese script — you need
your own copy of the game.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Choosing a scenario](docs/screenshots/01_scenario.png) | ![Choosing a hero](docs/screenshots/02_hero.png) | ![Opening narration](docs/screenshots/03_narration.png) |
| Choosing a scenario | Choosing a hero | Opening narration |
| ![Dialogue](docs/screenshots/04_dialogue.png) | ![Fort map and commands](docs/screenshots/05_commands.png) | ![An outlaw's sheet](docs/screenshots/06_outlaw.png) |
| Dialogue | Fort map and commands | An outlaw's sheet |
| ![Biography](docs/screenshots/07_biography.png) | ![Fort information](docs/screenshots/08_fort.png) | ![The bands of the land](docs/screenshots/09_bands.png) |
| Biography | Fort information | The bands of the land |
| ![Trading at the base](docs/screenshots/10_trade.png) | ![Battle](docs/screenshots/11_battle.png) | ![In-game help](docs/screenshots/12_help.png) |
| Trading at the base | Battle | In-game help |

## What's translated

- The whole script: dialogue (in the game's eight personality variants), narration, events,
  battle messages, the tournament and the in-game help
- All program text: menus, lists, panels, prompts, save and load messages
- All 370 people with their nicknames and biographies, and the places, items, traits and jobs
  (Chinese names in pinyin: Song Jiang, Lu Zhishen, Liangshan Marsh)
- Graphics, redrawn at build time: the stat, job, gear and prefecture event icons and the
  tournament plate
- A proportional English font (original drawings) with word wrap

Long labels are shortened where the game's boxes are too small.

## Applying the patch (players)

1. Download the release zip (`Suikoden_Tendou_108_Stars_English_v<version>.zip`) from the
   [Releases page](../../releases). It contains the patch `suikoden_en_v<version>.xdelta`, a `.cue`
   file and a README.txt.
2. You need an unmodified image of the Japanese disc (serial `SLPS-01305`) in the usual
   two-track BIN/CUE form (Redump). Only track 1 is patched:

   | Track 1 | |
   |---|---|
   | Size  | 200,844,336 bytes |
   | CRC32 | `FE377131` |
   | MD5   | `13ada46bf29700e2c995e5edd5ebdcb6` |
   | SHA-1 | `71b4083bff289acbe463fec6b5ca4925c244b42f` |

   Track 2 (CD audio, 37,810,752 bytes, CRC32 `40E86050`) is used unchanged.
3. Apply the patch to track 1 with an xdelta tool, e.g.
   [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) or the command line:

   ```
   xdelta3 -d -s "Suikoden - Tendou Hyaku Hachi-sei (Japan) (Track 1).bin" suikoden_en_v<version>.xdelta "Suikoden - Tendou Hyaku Hachi-sei (English v<version>) (Track 1).bin"
   ```

4. Put the zip's `Suikoden - Tendou Hyaku Hachi-sei (English v<version>).cue` next to the patched
   track 1 and the original track 2, and open the `.cue` in your emulator.

The patched disc has the same serial, so it uses the same memory card saves as the
Japanese game. The patch was tested in [DuckStation](https://www.duckstation.org/).

## Building from source

Requirements: Python 3.10+ with `pillow` (see `requirements.txt`), `xdelta3` (for the patch file).

```
ln -s "/path/to/Suikoden - Tendou Hyaku Hachi-sei (Japan) (Track 1).bin" suikoden_track1.bin
ln -s "/path/to/Suikoden - Tendou Hyaku Hachi-sei (Japan) (Track 2).bin" suikoden_track2.bin
python3 tools/setup.py      # checks the disc, extracts its files to extract/
python3 tools/build.py      # writes build/suikoden_en_track1.bin (+ track 2, .cue) and build/suikoden_en.xdelta
```

`script/`, `extract/` and `build/` hold data from your disc and are never committed.
`python3 tools/package.py <version>` then writes the release zip to `release/`.
No disc data is ever packaged.

## Repository layout

| Path | Contents |
|---|---|
| `tl/msg/` | English for the script files `MSG/MSG00-19.BIN`, by record |
| `tl/progstr/` | English for the strings in the game program and its overlays, by address |
| `tl/records/` | People (names, nicknames, biographies), places, items, traits, scenario texts |
| `tl/gfx.txt` | Wording of the redrawn graphics |
| `tools/setup.py`, `tools/build.py` | Check the disc and extract; build the patched disc and the patch |
| `tools/msgfile.py`, `tools/tl.py`, `tools/text.py` | Script files (blocks, overflow blocks), script English, wrapping and size checks |
| `tools/progstr.py`, `tools/fmtlimit.py`, `tools/records.py` | Program strings (repointing), format buffer checks, data records |
| `tools/vwf.py`, `tools/pixfont.py`, `tools/asm.py` | Proportional font; small MIPS assembler |
| `tools/menus.py` | Layout patches (menu boxes, table columns) |
| `tools/gfx.py`, `tools/latinfont.py` | Redrawn graphics and their lettering |
| `tools/iso.py` | Disc image |
| `tools/package.py` | Makes the release zip |
| `tools/dev/`, `tools/emu/` | Development helpers (disassembly, DuckStation automation) |
| `docs/screenshots/` | README screenshots |

## Known issues

- The title logo and the movies stay in Japanese.
- Hero and fort names longer than 11 letters are cut short in the save slot line.
- The icon plates are three-letter abbreviations: MGT / SKL / WIT / BDY (Might, Skill, Wits,
  Body), HON / MER / VAL (Honor, Mercy, Valor), LOY (Loyalty), WPN / DEF / HRS (weapon, armor,
  steed) and the prefecture events ILL, YLD, RAIN, DRY, BST, EDT, LOC, WND (plague, bumper
  crop, long rains, drought, wild beasts, imperial edict, locusts, whirlwind).
- A few rare screens have not been seen in play (some plots, some battle menus, most
  endings). Their text may overflow in places.
- Long names can touch the edge of their box.

Tested in DuckStation only. Bug reports with a screenshot and where it happened are welcome.

## Credits

- Translation and hacking: [damon-daemon](https://github.com/damon-daemon)
- Suikoden: Tendō 108 Stars © Koei Tecmo. This is an unofficial fan project, not affiliated with or
  endorsed by Koei Tecmo. Please support the official releases.

## License

The tools, fonts, documentation and English translation text in this repository
are released under the [MIT License](LICENSE). This covers only original work in
this repository: the game itself and all of its content (code, Japanese text,
graphics, audio) are copyright Koei Tecmo and are not included or licensed here.
