# Davinci Resolve Personal Library - AI

> **Note:** this is a personal project written with AI (Claude), and I haven't really checked the code, because it is only
> meant to run locally on my own PC. Use it at your own risk.
>
> **Known issue:** *Put in Resolve* doesn't work yet. Drag files to the timeline, or use *Copy name for Resolve search*, instead.

## Zoth Motion

90 drag-and-drop motion presets, 33 sound effects and a preview library for DaVinci Resolve,
including the free edition.
The presets are native Fusion templates: no plugins or Studio-only tools. A small menu script places items from the
library for you.

## Install

1. Download `ZothLibrarySetup.exe` from this repository's **Releases** page and run it. It needs no Python or admin rights.
   Windows may warn about an unknown publisher because the file isn't signed: **More info > Run anyway**.
2. If Resolve is open, save your project and restart it.
3. Open **Zoth Library** from the Start menu or with **Ctrl+Alt+Shift+Z**, also inside Resolve.

To update, run the new setup. To remove it, use Windows Settings > Apps; your folder list and your own files are kept.

## Use

Edit page > **Effects** panel. Search for `ZM`, hover a preset to preview it, then drag it on.

| Type | Drop it on | Presets |
|---|---|---|
| Transitions (22) | a cut | Push, Whip and Colour Panels (4 directions each), Zoom Through / Back, Spin (2), Colour Flash, Warm Leak, Liquid Warp, Ring Reveal, Blinds (2) |
| Effects (50) | a clip | Fade, Slide (4), Pop, Bounce, Scale Down, Spin, Blur and Flip, each as In / Out / In+Out; plus Pan (8 directions), Pan Zoom (4), Slow Zoom In / Out, Handheld, Rounded Card, Vignette |
| Titles (14) | an empty track | Letter Rise / Drop / Pop / Flip / Scatter Fade, Typewriter, Wide Tracking, Two Line Reveal, Caption Pop, Label Tag, Pill Button, 3 lower thirds |
| Generators (4) | an empty track | Soft Colour Drift, Contour Lines, Ring Burst, Accent Line |

Text, colours, distance, easing and so on are in the Inspector.

- Transitions need spare footage (handles) on both clips.
- Transitions follow their own length. On longer clips and titles, the entrance and exit keep
  their speed and only the hold stretches. Clip entrances last 15 frames.
- Slides, pops and fades leave transparency, so the track below shows through.

## Zoth Library (previews, sounds, your own folders)

Open it with **Ctrl+Alt+Shift+Z**. It is a separate window because Resolve Free does not allow script-made panels. Tick **Stay on top of Resolve** to keep it floating.

- **Put in Resolve** (or double-click an item), then **Workspace > Scripts > Zoth Library** in Resolve, places it at the
  playhead. Click the menu item again to place the same thing elsewhere.
  - video, images, sounds, titles and generators go on a free track at the playhead, adding a track if needed. Existing clips
    are not covered or moved. Imported files go in a *Zoth Library* bin.
  - effects go on the clip under the playhead (if clips are stacked, select the one you want).
  - transitions go on the cut nearest the playhead.
- The line under the button shows the result. The menu click is needed because Resolve Free does not let other programs
  edit the timeline.
- Click an item to preview it. Previews stop when the window loses focus. Tick **Autoplay on hover** to play them by pointing.
- **Motion presets:** previews come with a matching sound. Click *Copy name*, paste it into the search
  box in Resolve's Effects panel, and drag the preset on. Drag the sound button to an audio track.
- **Sound effects:** click to hear, drag to the timeline.
- **Your folders:** *+ Add folder* takes any folder and its subfolders: video, audio, images,
  `.setting` and `.drfx`. New files show up by themselves. *Remove from list* never deletes files.

Preset previews are drawn by a small stand-in renderer, so Resolve's result differs in detail.
Thumbnails and waveforms for your own files need `ffmpeg` on the PATH; playback works without it.

Pans are named for the camera: *Pan Right* looks right, so the picture slides left. Travel follows
the Zoom slider, so the edge of the frame never shows.

## Change or add presets

This part needs Python 3. Set it up once:

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r library/requirements.txt

Edit `tools/presets.py` (brand colours are on the line starting `INK, ACCENT`), then:

    python tools/build.py          # rebuild the bundle
    python tools/sfx.py            # rebuild the sounds
    python tools/preview.py        # redraw previews (add a name to redraw only some)
    python tools/check.py          # check control names against the installed Resolve (Windows)
    python tools/check_timing.py   # check the animation timing
    python tools/make_exe.py       # build release/ZothLibrarySetup.exe, then run it to update
    python library/test_app.py     # test the library app
    python library/test_link.py    # test Put in Resolve on a pretend Resolve

The menu script is `resolve/Zoth Library.lua`. After changing it, test it with `fuscript.exe resolve\test_link.lua`
(fuscript is in Resolve's program folder) and build and run the setup again. To start the app without building: `python library/app.py`.
