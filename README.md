# Lighthouse Passage

A browser scene built with three.js: a weathered tugboat in a storm sea, circling a lighthouse island.

## Run it

Download or clone the repository and serve the folder:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000> in a desktop browser with WebGL 2. An internet connection is needed, because three.js loads from a CDN.

## Controls

| Input | Action |
| --- | --- |
| W A S D or arrows | Drive |
| Drag / scroll | Look / zoom |
| U | Dive below the surface |
| Space | Freeze the frame |
| H | Hide the controls |

## Pages

| File | Contents |
| --- | --- |
| `index.html` | Tugboat and lighthouse island (needs both model files) |
| `open-water-tug.html` | Tugboat in open water (needs `tugboat-model.js`) |
| `open-water.html` | Storm sea, splashes and underwater view with a simple boat |
| `calm-sea.html` | The first calm-water study |

## How it works

- Gerstner waves, a foam map that follows the boat, planar reflections and a refraction pass
- Spray, bow sheets and bubbles as particle and shader effects (not a fluid simulation)
- Procedural sky; underwater view with total internal reflection and depth absorption
- The Blender models' procedural materials baked to textures, then embedded as base64 GLB

## Rebuilding the models

The scripts in `tools/` bake and export from the original `.blend` files, which are not included. They never save the source file. Each writes a `.glb` beside the script:

```bash
blender -b --factory-startup --disable-autoexec YourBoat.blend -P tools/export_tug.py
```

The pages load the `.glb` as a base64 string (`window.TUG_GLB` or `window.LIGHT_GLB`) in the matching `*-model.js` file.
