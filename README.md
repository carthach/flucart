# flucart

**CataRT for Pure Data, ported by an AI.**

flucart is a port of CataRT's example patch `catart-mubu-simple.maxpat` from Max/MuBu to [plugdata](https://plugdata.org). The original design, interface and ideas are CataRT's, by Diemo Schwarz and the ISMM team at IRCAM. flucart reimplements them with [FluCoMa](https://www.flucoma.org) in place of MuBu: **Flu**CoMa + **CaRT**.

**This port was written by an AI** (Claude, by Anthropic), working in Claude Code at a user's request. The AI made the design decisions, wrote all the patches and code, and tested the analysis and audio engine in headless vanilla Pd. The user tested it in plugdata and guided the work. It has not been reviewed by the CataRT or FluCoMa authors and is not an official release of either. Treat it as a starting point and check its behaviour before relying on it.

## What it does

Load a folder of sounds. flucart cuts them into short segments, describes each segment by how it sounds (loudness, pitch, brightness, noisiness and so on), and lays them out on a 2D map. Moving the mouse across the map plays the nearest segments as a stream of grains. You play sounds by *timbre* rather than by file or time position.

It uses FluCoMa for analysis and nearest-neighbour search, [ELSE](https://github.com/porres/pd-else) for filtering, and [pdlua](https://github.com/agraef/pd-lua) for the timbre-space display.

## Requirements

- **plugdata** 0.9 or later. ELSE and pdlua are built in.
- **FluCoMa** for Pd, installed in plugdata's `Externals` folder. Install it with plugdata's package manager (search "FluidCorpusManipulation").

Vanilla Pd also works if FluCoMa, ELSE and pdlua are all installed and on the search path.

## Quick start

1. Open `flucart.pd`.
2. Click **demo sounds** in section 1 to load FluCoMa's example sounds, or **add folder** to load your own.
3. Wait for the status next to "1 corpus" to read **ready**.
4. Turn on **dsp** in the output section and move the mouse over the map.
5. For a continuous grain stream while the mouse is still, turn on **play** in section 5.

## The panel

| Section | What it does |
|---|---|
| **1 corpus** | Add a folder or file (wav / aiff), load the demo sounds, or clear. Shows status and progress while analysing. **save corpus… / load corpus…** store the analysis so it doesn't have to be recomputed. |
| **2 segmentation** | How sounds are cut into segments: **none** (whole files), **chop** (fixed length), **onset** (spectral change, `fluid.bufonsetslice`) or **gate** (loudness gate, `fluid.bufampgate`). Change the settings, then press **re-analyse**. |
| **3 timbre space** | Which descriptor drives the x and y axes, the colour and the size of the points (-1 = off). **robust view** scales each axis to its 2nd–98th percentile so a few outliers don't squash everything into a corner. |
| **4 selection** | **k nearest**: pick at random among the k closest segments (k > 1 gives variation). **radius**: only select segments within this distance (0 = no limit). **only while clicked**: select while the mouse button is held instead of on hover. Shows the selected file, index, start and duration. |
| **5 synthesis** | **play**: retrigger the selected segment every **period** ms. **trigger on selection**: play a grain whenever the selection changes. Grain duration (0 = whole segment), attack, release, offset into the segment, level and resampling, each with a random ± variation. **per-grain filter**: off / lowpass / highpass / bandpass / notch, with frequency and Q variation. |
| **6 output** | Volume, level meters, DSP on/off, and recording to a 24-bit wav (recorded before the volume slider). |

The map's top strip shows the axes and the colour scale. The bottom strip shows the selected segment's file and its actual descriptor values.

### Descriptors

Every segment is described by 15 values: the mean over the segment unless stated otherwise.

| # | Name | Meaning |
|---|---|---|
| 0 | Index | segment number |
| 1 | File | which sound file it comes from |
| 2 | Start | start time in its file (ms) |
| 3 | Duration | length (ms) |
| 4 | Loudness | perceived loudness (dB, `fluid.bufloudness`) |
| 5 | TruePeak | peak level (dB) |
| 6 | Pitch | pitch (MIDI note number, `fluid.bufpitch`) |
| 7 | PitchConf | pitch confidence, i.e. how periodic / tonal it is |
| 8 | Centroid | spectral centroid, i.e. brightness (MIDI note number, `fluid.bufspectralshape`) |
| 9 | Spread | spectral spread, i.e. how wide the spectrum is |
| 10 | Skewness | spectral skewness |
| 11 | Kurtosis | spectral kurtosis, i.e. how peaky the spectrum is |
| 12 | Rolloff | frequency below which 95% of the energy lies (MIDI note number) |
| 13 | Flatness | spectral flatness, i.e. noisiness (dB) |
| 14 | Crest | spectral crest (dB) |

The defaults match CataRT's: x = Centroid, y = PitchConf, colour = Pitch.

## How it works

Analysis runs in the background, so plugdata stays responsive and audio keeps playing:

1. All sound files are concatenated into one array (`fluid.concataudiofiles`).
2. Each file is segmented. The onset and gate segmenters run on their own thread (`-blocking 0`).
3. Loudness, pitch and spectral shape are computed once over the whole corpus, each in its own thread.
4. Each segment is summarised with `fluid.bufstats` (mean over its frames) and added as a point to a `fluid.dataset`.
5. The dataset is normalised (`fluid.normalize`) and written to one array per descriptor for the display. The two columns on screen go into a `fluid.kdtree`.
6. Mouse position → kdtree → nearest segment → a grain on one of 32 cloned voices.

### How it maps to the original

| CataRT / MuBu (Max) | flucart (Pd) |
|---|---|
| `mubu` corpus, readfolder | `fluid.concataudiofiles` |
| `camu.analysis` (pipo descriptors and segmentation) | `fluid.bufonsetslice`, `fluid.bufampgate`, `fluid.bufloudness`, `fluid.bufpitch`, `fluid.bufspectralshape`, `fluid.bufstats` |
| imubu scatterplot | `flucart.plot.pd_lua` (pdlua) |
| `mubu.knn` / `camu.select` | `fluid.datasetquery` + `fluid.kdtree` |
| `mubu.concat~` | `flucart.synth~` + 32 cloned `flucart.voice~` (ELSE `svfilter~` for the per-grain filter) |

### Files

| File | Role |
|---|---|
| `flucart.pd` | the front panel: open this |
| `flucart.engine.pd` | all the plumbing between panel and engine: loading files, selection info, plot control, defaults, save/load |
| `flucart.data.pd` | shared arrays, texts and FluCoMa datasets |
| `flucart.analysis.pd` | segmentation and descriptor analysis |
| `flucart.space.pd` | 2D query and nearest-neighbour selection |
| `flucart.synth~.pd` | grain triggering, output strip, recording |
| `flucart.voice~.pd` | one grain voice (cloned 32 times) |
| `flucart.plot.pd_lua` | the timbre-space display (pdlua) |
| `tools/` | Python script that generates the `.pd` files (see below) |

### Messages

The parts talk through send/receive names starting with `fc_`. You can use them from your own patches, for example:

| Send to | Message | Effect |
|---|---|---|
| `fc_xy_in` | `<x> <y>` | select at a position on the map (0–1) |
| `fc_play_gui`, `fc_period_gui`, … | `<value>` | set any panel control (the control's name + `_gui`) |
| `fc_save_to` | `<path>` | save the corpus without a dialog |
| `fc_load_from` | `<path>.flucart` | load a saved corpus without a dialog |
| `fc_analysis` | `analyse` | re-run the analysis |

Listen to `fc_select` for the selected segment index (-1 = none) and to `fc_analysed` for "analysis finished".

### Saved corpora

**save corpus…** writes three files next to each other:

- `<name>.flucart`: segment boundaries
- `<name>.flucart.files.txt`: the sound files (absolute paths) and their positions
- `<name>.flucart.descr.json`: the descriptors (a `fluid.dataset`)

Loading reads the sound files back from the same paths, so a saved corpus breaks if the sound files are moved or renamed.

## Platforms

Developed with plugdata on macOS. On Linux:

- FluCoMa's Linux binaries are **x86-64 only**. On ARM Linux (e.g. Raspberry Pi) the analysis objects won't load unless you build FluCoMa yourself.
- The FluCoMa binaries need **glibc 2.34 or newer** (Ubuntu 22.04, Debian 12, Fedora 35 or later).
- File names are case-sensitive: **add folder** picks up `.wav`, `.WAV`, `.aif` and `.aiff`.

## Limitations

- Reading the sound files at the start of a load is the one step that still blocks briefly.
- Only the first two channels of a file are played. Mono files play on both sides.
- Pd stores numbers as 32-bit floats, so in corpora longer than about 6 minutes (at 44.1 kHz) segment positions can be off by a sample or two.
- Not ported from the Max patch: drag-and-drop import, recursive folder import, external-controller input, and imubu's markers / table views.

## Editing the patches

The `.pd` files are generated by `tools/build_patches.py`. Small edits are fine to make directly in plugdata. For bigger changes, edit the script and regenerate:

```sh
python3 tools/build_patches.py        # writes into this folder
```

Regenerating overwrites the `.pd` files, including any edits made in plugdata. `flucart.plot.pd_lua` is hand-written and not generated.

## Credits

- **CataRT** and the original Max patch: Diemo Schwarz and the ISMM team, IRCAM. flucart is a derivative of their work.
- **FluCoMa**: the Fluid Corpus Manipulation project, University of Huddersfield
- **ELSE**: Alexandre Torres Porres
- **pdlua**: Claude Heiland-Allen, Albert Gräf and contributors
- **plugdata**: Timothy Schoen and contributors
- **The port itself**: written by Claude (Anthropic), an AI model, through Claude Code
