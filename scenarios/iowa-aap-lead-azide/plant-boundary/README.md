# The plant's boundary, from the Department of Defense

Every map on the site outlines the Iowa Army Ammunition Plant in purple, with a "Plant
boundary (DoD)" box under the map to hide it. The outline is the plant's polygon in the
Department of Defense's **Military Installations, Ranges, and Training Areas (MIRTA)**
data set. This data set holds the boundaries of DoD sites. DoD's Defense Installations
Spatial Data Infrastructure (DISDI) Program compiles it, and it is a National Geospatial
Data Asset. It is the most authoritative public boundary of the plant that we know of.

`make_boundary.py` reads it from the copy that the U.S. Army Corps of Engineers hosts, the
["DoD Sites - Boundary" layer](https://www.arcgis.com/home/item.html?id=fc0f38c5a19a46dbacd92f2fb823ef8c)
(service: `services7.arcgis.com/n1YM8pTrFmm7L4hs/.../mirta/FeatureServer/1`; data last
edited Nov. 3, 2026). Esri's U.S. federal data copy of MIRTA
(`MIRTA_Polygons_A_view`, downloaded from DoD Sept. 5, 2025) has the same polygon, point for
point, on Nov. 29, 2026.

## What it is, and isn't

- DoD says the boundaries are "intended for planning purposes only, and do not represent the
  legal or surveyed land parcel boundaries." The map's legend says so.
- They take in land that is "federally owned or otherwise managed". The plant's outline
  covers about 21,500 acres. This is more than the 19,011 acres of the Army and EPA's
  April 2026 proposed plan for Operable Unit 11. It is also more than the 19,127 acres of
  EPA's Superfund site narrative. The scenario README's plant history gives both.
- It is context for where the grounds end. It says nothing about where lead went, and the
  site's warnings apply: don't use the map to decide if you're safe; follow official
  instructions.

## Files

| File | What |
|---|---|
| `boundary.json` | the outline as closed lines of [latitude, longitude] (rounded to about 1 m), with the name, note and link the map shows, MIRTA's site ID, and when it was edited and retrieved |
| `make_boundary.py` | downloads the plant's MIRTA polygon and writes `boundary.json` (`--check` only reports a change) |

`make_map_picker.py` hands `boundary.json` to every map (`--site-boundary`). A refresh of
it is a deliberate step, like the saved forecasts. A build with it makes the same maps on
any machine. It changes the maps' page data, not the model's numbers.
