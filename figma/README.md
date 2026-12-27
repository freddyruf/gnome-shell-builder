# How the Figma template was made

Nobody drew 462 screens by hand. `capture/` opens the real programs in a hidden desktop with invented data and reads every widget: position, colours, text, icon, state. `import/` turns that into Figma components, variables and screens, and compares the result with the screenshots.

You need these scripts only to correct the template or to move it to another version of Ubuntu. To redraw your desktop, duplicate the file and use Figma.

## Reading Ubuntu

The computer must run the Ubuntu to be drawn. Besides what the code template asks for, the scripts need `sudo apt install python3-gi python3-cairo gir1.2-rsvg-2.0 squashfs-tools`. Captures run one at a time, and each waits until 2 GB of memory are free (`GSB_MEMORY=1500` lowers that). `fetch.sh` keeps what it downloads in `~/.cache/gsb` (`GSB_CACHE` names another folder), and the captures read it from there.

```bash
cd figma/capture
./fetch.sh                                      # downloads the apps that are missing here; installs nothing
python3 gallery.py gallery.json                 # every widget of the modern apps, in every state
python3 gallery_shell.py gallery.json           # the same for the Shell
python3 shell.py captures/shell                 # the 74 surfaces of the Shell
./all.sh "$PWD/captures"                        # Settings and the apps: opens them, presses everything
python3 ../import/library_classic.py gallery.json captures    # the widgets of the apps that use GTK 3
```

`apps.py` lists the apps, what to press and what to leave alone. `names.py` gives the screens their names.

## Building the file

```bash
cd figma/import
python3 jobs.py ../capture/gallery.json jobs                               # variables, styles, icons, components
python3 screens.py ../capture/gallery.json ../capture/captures jobs files  # the pages of the apps you name
```

Each job is a PNG picture whose pixels are the data and the program that draws them, because a script sent to Figma through its connector can be at most 100 KB.

1. Make a page called `Jobs` in the Figma file and ask the connector's `upload_assets` for one address for each job.
2. Give the addresses to `send.sh`, one per line. It answers with the hash of each picture.
3. Put the hashes in `bootstrap.js` and run it with `use_figma`, following the order of the numbers in the file names, screens last.
4. Run `remember.js`, placed after the functions of the skill's `read-figma.js`, with the names of the pages in `PAGES`. It stores the original values, which is how the skill knows what somebody changed. Do it again for every page you rebuild.
5. Delete the page `Jobs`.

`check.py` compares a picture of a page with the screenshots, screen by screen.

## Missing or approximate

**Not drawn**

- Thunderbird, App Center, Firmware Updater and Security Center: they do not use GTK, so their widgets cannot be read. Their icons are there.
- Firefox: there is a neutral "Web Browser" in its place.
- The icons on the desktop, and the Input Method tool (`im-config`).

**Drawn as pictures**

- Charts, the grid of Characters, the preview of text styles, coloured source code, and some lists of the apps that use GTK 3.
- The icons of the apps and the sample window on the desktop.
- In the dark windows these pictures come from the light window, recoloured by a script.

**Only one state**

- Camera shows only the loading screen. Logs, Night Light, Printers, Color and Tablet show what they say when there is nothing to show, because the hidden desktop has no such devices.

**Different from Ubuntu**

- Two fonts do not exist in Figma: C059 became PT Serif and DejaVu Sans became Noto Sans, in Fonts and in the Keyboard Layout Viewer.
- Popovers have no arrow, and text fields have no cursor or selection.
- Text shortened in the middle is cut at the end.
- The table of details in Software Updater is about 15 pixels off.
- A few bold titles of GTK 3 frames are regular.
