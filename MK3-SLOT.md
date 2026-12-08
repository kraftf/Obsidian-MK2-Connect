# MK2 in the MK3 slot (keeps the Jam)

The main project connects the MK2 where the software would connect a **Jam**. This variant uses the **MK3** place instead, so the Jam keeps working. Use it only if you have no MK3: an MK3 will not connect in the patched copy.

Provided as is, with no support. Based on [nexushouser92/Obsidian-MK2-Connect](https://github.com/nexushouser92/Obsidian-MK2-Connect) (MIT, see [LICENSE](LICENSE)).

## Tested

Intel iMac, macOS 14.8.9, Maschine 3.7.1, MK2 and Jam connected together:

- Standalone: works.
- VST3 plugin: **tested in Bitwig only.** That test used a plugin patched and signed the same way by a separate local tool. The manual commands below were rehearsed on stand-in folders, not on the installed plugin.
- AU plugin: **not tested.**
- Apple Silicon: not supported.

You need Python 3 (Xcode Command Line Tools). The original project also asks for the MK2 controller driver. If the script does not find the code it expects, it stops without changing the installed software.

Run the commands from this folder, with Maschine and every DAW closed.

## Standalone

Check first (changes nothing):

```bash
python3 -B mk3_to_mk2_mac.py check
```

Make `~/Applications/Maschine 3 MK2.app`. The installed Maschine 3 stays original.

```bash
python3 -B mk3_to_mk2_mac.py copy
```

Undo: delete that copy. After a Maschine update: delete it and run `copy` again.

## VST3 plugin

Unlike the standalone, this **replaces the installed plugin**. The original is kept in `~/Maschine-originals`.

1. Make a patched, re-signed copy:

```bash
python3 -B mk3_to_mk2_mac.py copy "/Library/Audio/Plug-Ins/VST3/Maschine 3.vst3" "$HOME/Maschine-mk2/Maschine 3.vst3"
```

2. Move the original out of the plugin folder:

```bash
mkdir "$HOME/Maschine-originals" && sudo mv "/Library/Audio/Plug-Ins/VST3/Maschine 3.vst3" "$HOME/Maschine-originals/"
```

3. Put the patched copy in its place:

```bash
sudo mv "$HOME/Maschine-mk2/Maschine 3.vst3" "/Library/Audio/Plug-Ins/VST3/" && sudo chown -R root:wheel "/Library/Audio/Plug-Ins/VST3/Maschine 3.vst3"
```

To undo (it does nothing if the saved original is not there):

```bash
test -d "$HOME/Maschine-originals/Maschine 3.vst3" && sudo mv "/Library/Audio/Plug-Ins/VST3/Maschine 3.vst3" "$HOME/Maschine-mk2/" && sudo mv "$HOME/Maschine-originals/Maschine 3.vst3" "/Library/Audio/Plug-Ins/VST3/" && rmdir "$HOME/Maschine-originals"
```

## AU plugin (not tested)

The original is kept in `~/Maschine-originals-au`.

1. Make a patched, re-signed copy:

```bash
python3 -B mk3_to_mk2_mac.py copy "/Library/Audio/Plug-Ins/Components/Maschine 3.component" "$HOME/Maschine-mk2/Maschine 3.component"
```

2. Move the original out of the plugin folder:

```bash
mkdir "$HOME/Maschine-originals-au" && sudo mv "/Library/Audio/Plug-Ins/Components/Maschine 3.component" "$HOME/Maschine-originals-au/"
```

3. Put the patched copy in its place:

```bash
sudo mv "$HOME/Maschine-mk2/Maschine 3.component" "/Library/Audio/Plug-Ins/Components/" && sudo chown -R root:wheel "/Library/Audio/Plug-Ins/Components/Maschine 3.component"
```

To undo (it does nothing if the saved original is not there):

```bash
test -d "$HOME/Maschine-originals-au/Maschine 3.component" && sudo mv "/Library/Audio/Plug-Ins/Components/Maschine 3.component" "$HOME/Maschine-mk2/" && sudo mv "$HOME/Maschine-originals-au/Maschine 3.component" "/Library/Audio/Plug-Ins/Components/" && rmdir "$HOME/Maschine-originals-au"
```

## After a Maschine update

The update installs original plugins again. Move the old `~/Maschine-originals`, `~/Maschine-originals-au` and `~/Maschine-mk2` folders away (they hold the previous version; do not put it back over the new one), then repeat the steps.
