# Video of the blast: credits, and why no frames are here

The brief's section "What a lower cloud would change" gives a height for the visible cloud
measured from news video. The video and its frames belong to the people and organizations
below. They publish none of it under a license that lets others copy it, so no frame is in
this repository. This file credits each clip and says where to watch it.
`cloud_height_video.json` holds the positions read from the one measured clip. A reviewer
can then open the same clip and check them.

We watched the clips on Nov. 29, 2026, on KCRG's website (Gray Local Media).

| Clip | Credit | Where | Used for |
|---|---|---|---|
| Drone footage shows detonation of lead azide in Iowa (37 seconds) | Associated Press, as KCRG credits it: "(Source: Associated Press)" | https://www.kcrg.com/video/2026/11/25/drone-footage-shows-detonation-lead-azide-iowa/ | The measurement. Frames 15 and 30 seconds into the clip; the blast first shows about 4 seconds in. |
| Lead azide detonation | A KCRG viewer, not named; KCRG says the video is from "about a mile away" | https://www.kcrg.com/video/2026/11/25/lead-azide-detonation-3/ | Watched, not measured: nothing in view has a known size. |
| Live coverage and a second clip of the blast, in the article "Army detonates lead azide stockpile at Iowa ammunition plant" | KCRG and KWQC | https://www.kcrg.com/2026/11/25/happening-today-army-detonate-lead-azide-iowa-ammunition-plant/ | Watched, not measured. |

## How the height was read

1. The clip shows two white clouds side by side. We assume that they stand over the two
   magazines that the models release from (`source.json`), which are about 251 m apart.
   The distance between the clouds' feet in the frame, 245 pixels, then gives at most
   about 1.02 m per pixel. The scale is exactly that if the camera looked square across
   the line between the magazines. It is less if the camera looked along that line at an
   angle.
2. Each cloud's height is its top minus its foot in pixels, times that scale.
3. Because the scale is an upper limit, each height is an upper limit too, as far as the
   camera's angle goes. Two things work the other way. Trees hide the clouds' feet, which
   may be 10 to 20 m lower than we read them. And we read each position by eye to about
   5 pixels (5 m).

This measurement can't tell where the drone was, how far it looked down, and whether the
clip is continuous. The picture's zoom changes about 9 seconds in, so the seconds after
the blast assume that nothing was cut. The white cloud is what can be seen, which is not
the same thing as the lead.
