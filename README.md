<div align="center">

# 🌊 Lighthouse Passage

**Steer a weathered tugboat through a storm sea, past a lighthouse island and a fishing hut on stilts. It runs in your web browser, with nothing to install.**

<a href="https://pritam1246.github.io/lighthouse-passage/"><img src="https://img.shields.io/badge/▶_PLAY_IN_BROWSER-2ea44f?style=for-the-badge" alt="Play in browser" height="44"></a>
&nbsp;
<a href="https://github.com/pritam1246/lighthouse-passage/releases/latest/download/lighthouse-passage.zip"><img src="https://img.shields.io/badge/⬇_DOWNLOAD_ZIP-0969da?style=for-the-badge" alt="Download ZIP" height="44"></a>

<a href="https://pritam1246.github.io/lighthouse-passage/"><img src="docs/storm.jpg" alt="The tugboat in a moonlit storm sea, with the lighthouse behind it" width="720"></a>

</div>

---

## ▶ Play online (easiest)

1. Open **<https://pritam1246.github.io/lighthouse-passage/>** on a computer.
2. Wait for it to load. The first visit downloads about 65 MB, which can take a minute.
3. Drive with **W A S D** or the **arrow keys**. Drag with the mouse to look around.

Use a recent Chrome, Edge, Firefox or Safari. It needs a keyboard, so it works best on a laptop or desktop rather than a phone.

## ⬇ Download and play offline

1. Click **[Download ZIP](https://github.com/pritam1246/lighthouse-passage/releases/latest/download/lighthouse-passage.zip)**.
2. Unzip it. On a Mac, double-click the file; on Windows, right-click it and choose **Extract All**.
3. Open the `lighthouse-passage` folder and double-click **`index.html`**. It opens in your browser.

You still need an internet connection the first time, because the 3D engine (three.js) loads from the web.

## 🎮 Controls

| Key / mouse | What it does |
| --- | --- |
| **W A S D** or **arrow keys** | Steer and set speed |
| **Drag** | Look around |
| **Scroll** | Zoom in and out |
| **U** | Dive below the surface |
| **Space** | Freeze the moment |
| **H** | Hide or show the side panel |

In the side panel you can switch between **Calm** and **Storm**, try the **Moonlit** and **Dusk** skies, press **Splash now**, or **Visit the hut** to jump next to the fishing hut.

## 📸 Screenshots

| Dusk | Underwater |
| --- | --- |
| <img src="docs/dusk.jpg" alt="The tugboat beside the lighthouse at dusk on calm water" width="360"> | <img src="docs/underwater.jpg" alt="Looking up at the hull from below the surface" width="360"> |

## 🗺 Other scenes

Earlier stages of the project, also playable online:

| Scene | Link |
| --- | --- |
| Tugboat, lighthouse island and fishing hut (main) | [Play](https://pritam1246.github.io/lighthouse-passage/) |
| Tugboat in open water | [Play](https://pritam1246.github.io/lighthouse-passage/open-water-tug.html) |
| Storm sea, splashes and underwater view (simple boat) | [Play](https://pritam1246.github.io/lighthouse-passage/open-water.html) |
| The first calm-water study | [Play](https://pritam1246.github.io/lighthouse-passage/calm-sea.html) |

## ❓ Trouble?

- **Stuck on "Still loading"**: check your internet connection and refresh. Very old browsers or computers without WebGL 2 can't run it.
- **Slow or choppy**: close other tabs, or untick **Glow (bloom)** and **Sky reflection** in the side panel.
- **Black screen after unzipping**: make sure you opened `index.html` from inside the unzipped folder, not from inside the ZIP preview.

<details>
<summary><b>For developers: how it works and how to rebuild the models</b></summary>

### How it works

- Gerstner waves, a foam map that follows the boat, planar reflections and a refraction pass
- Spray, bow sheets and bubbles as particle and shader effects (not a fluid simulation)
- Procedural sky; underwater view with total internal reflection and depth absorption
- The Blender models' procedural materials baked to textures, then embedded as base64 GLB in `tugboat-model.js`, `lighthouse-model.js` and `hut-model.js`
- Extra weathering on the hut drawn in the shader: wood grain, a wet algae band with barnacles where the waves reach, and salt crust

### Run from a local server

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

### Rebuilding the models

The scripts in `tools/` bake and export from the original `.blend` files, which are not included. They never save the source file. Each writes a `.glb` beside the script:

```bash
blender -b --factory-startup --disable-autoexec YourBoat.blend -P tools/export_tug.py
```

The pages load the `.glb` as a base64 string (`window.TUG_GLB`, `window.LIGHT_GLB` or `window.HUT_GLB`) from the matching `*-model.js` file.

</details>
