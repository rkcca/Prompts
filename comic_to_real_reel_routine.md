# Comic-to-Real Reel Routine

Result: an 18-second vertical reel. A comic panel comes to life, a 3x3 comic grid fills, each pose shows as a comic panel and then plays as real footage, and it ends on a numbered "Which one?" card.

## 1. What you need

- **Picture 1:** the usual Jenelyn face close-up (identity reference).
- **Picture 2:** full-body pose, outfit and setting reference, cropped to 9:16.
- **One 15-second video** made from those two pictures.
- **Music:** a Meta Sound Collection track, added at posting.

## 2. Picture 2 base prompt

```
The 21-year-old woman stands facing the camera beside a simple black chair, wearing large dark-rimmed eyeglasses, one hand on her hip, bare fingers. She wears a fitted black knee-length dress with short sleeves and a crisp white pointed collar, with black pointed-toe high heels. Full-body shot from head to shoes, seamless plain white studio backdrop and floor, soft even studio lighting, sharp focus, vertical 9:16 color photograph.
```

## 3. Video prompt (15 seconds)

```
<Picture 1> defines facial identity — keep her face, features, and hair exactly as shown. No makeup or eyelash extensions.
<Picture 2> defines pose, outfit and setting only; facial identity comes exclusively from <Picture 1>.

Scene: Seamless plain white studio backdrop and floor, soft even lighting, one simple black chair. One continuous take, zero cuts.

Outfit: Fitted black knee-length dress with short sleeves and white pointed collar, black pointed-toe heels, dark-rimmed eyeglasses, bare fingers.

Motion (15 seconds): a 21-year-old woman moves quickly between poses and holds each one completely still.
- 0:00-0:02: Chest-up. She snaps her eyes up to the lens, pushes her glasses into place, then freezes.
- 0:02-0:04: Camera steps back to full body. Hand on hip, weight on one leg, holds still.
- 0:04-0:06: One hand takes the side of her skirt, holds still.
- 0:06-0:08: She draws the hem out slightly to one side, head tilted, holds still.
- 0:08-0:10: Camera moves in to waist-up. Shoulders turned, one hand in her hair, other at her collar, holds still.
- 0:10-0:11.5: Camera steps back. She sits on the chair, ankles crossed, hands in lap, holds still.
- 0:11.5-0:13: Camera moves in to waist-up. She takes off her glasses, rests one arm of the frame on her lower lip, holds still.
- 0:13-0:15: Camera steps back. She crouches side-on beside the chair, chin on hand, glasses dangling, holds still.

Realism: natural handheld camera, real-life footage at normal speed, natural skin texture, consistent face and hair, no slow motion, no floaty motion, no audio.
```

## 4. Edit timeline (1080x1920, 24 fps)

| Order | Length | What happens |
|---|---|---|
| 1 | 0.7 s | Comic freeze of the glasses going on (video frame at 0.5 s) |
| 2 | 1.3 s | The same frame starts moving as real footage |
| 3 | 2.5 s | Comic grid fills, one tile every 0.26 s |
| 4 | about 11.5 s | Nine poses: 0.35 s comic panel, then the real clip |
| 5 | 2 s | Numbered grid of real frames, "WHICH ONE?" on yellow |

The comic panel for each pose is made from the first frame of its real clip, so the change is seamless. Comic panels stay still.

## 5. Pose clips used from the first video (seconds)

| Pose | Start | Length |
|---|---|---|
| 1 Glasses close-up | 2.20 | 1.00 |
| 2 Side, hand on hip | 4.10 | 1.00 |
| 3 Crouch | 13.30 | 1.00 |
| 4 Standing front | 5.90 | 1.00 |
| 5 Seated | 10.15 | 0.95 |
| 6 Hand in hair | 8.20 | 1.00 |
| 7 Glasses at lips | 12.00 | 0.83 |
| 8 Adjusting glasses | 11.22 | 0.75 |
| 9 Skirt held out | 6.95 | 1.00 |

**These times belong to that one video.** For a new video, find the cuts and choose new times inside each held pose:

```
ffmpeg -i video.mp4 -vf "select='gt(scene,0.15)',showinfo" -an -f null -
```

## 6. Sunday comic style

| Part | Setting |
|---|---|
| Cutout | rembg, model `u2net_human_seg` |
| Smoothing | bilateral filter twice, then CLAHE contrast 1.8 |
| Background | flat yellow `#FFD400` |
| Midtones / darks | blue `#1E3FAE` below 125 gray, black `#0B0B12` below 60 |
| Skin | `#FFD9B8` with red `#E8323C` dots, denser in shadow |
| Skin shadow | `#B5523B` below 95 gray |
| Collar and highlights on white | `#FFFDF2` |
| Dot spacing | 14 px full screen, 6 px in grid tiles |
| Outlines | black, 3 px full screen, 1 px in grid tiles |
| Chair fix | keep dark pixels below the top 35% of the frame (poses 3, 5, 8) |

## 7. Check before posting

- **Rings:** the first video put a ring on her finger in some frames.
- **Sharpness:** that video was 672x1216 and was upscaled. Render higher if you can.
- **Chair edges:** look for rough edges in the comic panels.
- **Music:** use Meta Sound Collection, not the popular-song library.
- **Caption:** don't ask people to comment a number. Meta can treat that as engagement bait.
- **AI label:** turn it on.
