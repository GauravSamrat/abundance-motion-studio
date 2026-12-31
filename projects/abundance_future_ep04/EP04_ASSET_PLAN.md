# Asset plan

Sizes are suggestions. Check what exists before making anything.

| Asset | Purpose | Visual description | Size | Format | Layered | Procedural | Reuse |
|---|---|---|---|---|---|---|---|
| room_plates_16x9 | Drawing room wides, mediums, inserts | Re-render from build_scene.py with new 16:9 cameras | 2560×1440 | PNG | BG/characters separate where camera moves | yes (Blender) | reuse room, characters, seats |
| tt_dishevelled | TT after the journey | Dust, green smears, chin cut, greyer hair, pale, torn socks, no boots | variant of model | blend/PNG | - | yes (materials and geometry) | reuse TT model and rig |
| tt_poses | Stand in doorway, limp walk, sit, eat, drink, saddle, thrown, look up | Essential poses | per plate | PNG RGBA | yes | yes (tt_rig) | reuse rig |
| faces | Expressions and mouth open/closed, blink | Needed for close-ups; existing shape keys are face proportions only | per plate | PNG | yes | new keys or mesh work | no |
| door | Drawing-room door, screen-left, closed/open | Matches room wood | 3D | blend | yes | yes | no |
| dinner_props | Table, plates, mutton, salt, note, spoon, watch, leaf, flower | Small props in room style | 3D | blend | yes | yes | reuse glass |
| lab_set | Laboratory: bench, window, tools, clock | Cool daylight | 2560×1440 | PNG layers | yes | yes | reuse material system |
| machine_full | Full-size machine: brass, nickel, ivory, crystal bar, saddle, two white levers, dials | Same design as the miniature | 3D | blend | yes | yes | scale and detail demo_props.build_miniature; compare with Ep01 e01_machine.png |
| housekeeper_blur | One motion-smeared figure | No face needed | 1000×1400 | PNG RGBA | yes | yes | no |
| time_stream | Sky, sun arc, moon, skyline morph, streaks | Layered for parallax | 3840×1440 | PNG RGBA | yes | yes | check Ep02 fx_timeline as reference only |
| sphinx | White winged sphinx, bronze pedestal | Weathered marble; face calm, not frightening | 3840×2160 | PNG layers | yes | yes, with art review | no |
| lawn_hail | Lawn, flowering bushes, hail overlay | Pale gold and green | 2560×1440 | PNG layers | yes | yes | no |
| small_figure | Hand and silhouette only | Small, gentle, large eyes; no full design yet | 1200×1200 | PNG RGBA | yes | yes | no |
| brand_intro | 7 s ident | See visual direction | 1920×1080 | frames or layers | yes | yes | reuse assets/brand/logo_gold.png |
| end_card | Next-episode card | Right 55 % clear | 1920×1080 | PNG | yes | yes | reuse brand fonts |
| captions | Hindi caption sprites | Max two lines, shaped Devanagari | 1920×1080 | PNG | yes | yes | reuse Ep02 text.py approach and Tiro font |

## Existing paths
- `projects/time_machine_ch1/assets/background/build_scene.py`, `scene_config.json`
- `projects/time_machine_ch1/characters/generator/`, `characters/presets/`
- `projects/time_machine_ch1/integration/tt_rig.py`
- `projects/time_machine_ch1/production/tools/build_seated_previz.py`, `demo_props.py`
- `assets/brand/`, `assets/fonts/`
- `projects/magic_of_words_ep01_dialogue/art/`, `fonts/`

Reusable for later episodes (put in a shared series folder): brand intro, end card layout, 16:9 camera presets, door, room cameras, character variants, voice table, audio motif.
