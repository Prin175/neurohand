# NeuroHand EEG headband

A 3D-printable headband that holds three EEG electrodes at **C3, Cz and C4**, the places
NeuroHand reads. Made for the NPG Lite (or any 3-channel EEG board) with standard **10 mm gold
cup electrodes**.

![Headband on a head model](images/headband_3d_view.png)

## How it works

In the international **10-20 system**, C3, Cz and C4 all lie on one line that goes over the top
of the head from ear to ear. Measured along the scalp from the left ear to the right ear:

| Electrode | Position | Brain area |
|---|---|---|
| **C3** | 30 % | left motor area (right hand) |
| **Cz** | 50 % (top of the head) | middle |
| **C4** | 70 % | right motor area (left hand) |

So one curved band, worn like headphones, puts all three electrodes in the right place.

- **Electrode holders** twist-lock into slots in the band. Each slot lets the holder slide about
  ±4 % so you can match the exact 10-20 position on each person.
- **Notches** on both edges of the band mark every 5 %. The deep notches are C3, Cz and C4.
- The band is **3 mm narrower than the head on each side**, so it springs inward a little, like
  headphones, and presses C3 and C4 onto the scalp.
- A **chin strap** through the slots at both ends holds the band down and presses Cz.
- A small **bump on the outside** next to Cz shows which side is the front.
- **Gel** goes in through a hole in the top of each holder with a blunt syringe, without taking
  the band off.

![Front view](images/headband_front.png) ![Side view](images/headband_side.png)

## Parts to print

| File | How many | Size |
|---|---|---|
| `stl/band_S.stl`, `band_M.stl` or `band_L.stl` | 1 (your size) | about 171 × 114 × 22 mm (M) |
| `stl/electrode_holder.stl` | 3 (print 5: 2 spares) | 18 × 16 × 19 mm |

**Choose the size:** with a soft tape measure, measure from the front of one ear (the small flap,
called the tragus) over the very top of the head to the same spot on the other ear.

| Measurement | Size |
|---|---|
| under 340 mm | S (made for 331 mm) |
| 340–360 mm | M (made for 350 mm) |
| over 360 mm | L (made for 370 mm) |

![Print layout](images/print_layout.png)

**Print settings**

- **Band:** PETG is best because it bends without cracking (PLA works but can snap). 0.2 mm layers,
  4 walls, 30 % infill. Print it lying flat as in the picture (22 mm tall), no supports. A brim helps
  it stay down. Fits a 220 × 220 mm bed.
- **Holders:** PETG or PLA, 0.12–0.16 mm layers, 100 % infill, standing upright, no supports. The
  top tab overhangs about 5 mm; if its underside droops, sand it flat.
- **Print one holder first** and test it in the band. The slot is 6.0 mm and the stem 5.6 mm. If
  your printer prints tight, sand the stem lightly.

## Other things you need

- 3 × 10 mm gold cup EEG electrodes (C3, Cz, C4), plus the reference and ground electrodes that
  came with your EEG kit
- EEG gel or paste, and a blunt-tip syringe
- About 40 cm of 12 mm elastic with a buckle or Velcro (chin strap)
- Small zip ties or tape to run the wires along the band

## Putting it on

1. **Electrodes into holders:** push each cup electrode into the bottom of a holder (cup facing down)
   and lead its wire out through the side slot.
2. **Holders into the band:** turn a holder so its top tab lines up with a slot, push the tab
   through, then **turn it 90°** to lock. Do this at C3, Cz and C4.
3. **Wires:** run them along the outside of the band to the EEG board. Keep them short and still,
   because moving wires add noise.
4. **Wear it:** front bump forward, band over the top of the head from ear to ear. Thread the elastic
   through both end slots and fasten it under the chin, snug but comfortable.
5. **Fine-tune:** slide each holder so it sits at the person's measured 30 %, 50 % and 70 % points.
   The deep notches are a good start.
6. **Gel:** part the hair under each holder if you can, then squeeze gel through the top hole until
   it touches the scalp.
7. **Reference and ground:** place them as your EEG kit's guide says (usually earlobe and the bone
   behind the ear).
8. **Check the signal:** start the bridge and open NeuroHand. C3, Cz and C4 should all show
   **good**. If one is poor, add gel or move the hair under it.

**Channel order for NeuroHand:** channel 1 = C3, channel 2 = Cz, channel 3 = C4 (the bridge's
default). If you wire them differently, use `--pick`.

## Change the design

Everything is made by `headband.py`, so you can change sizes and rebuild the STL files:

```
python headband.py            # all sizes
python headband.py --size M   # one size
```

Head size, band width and thickness, holder height, electrode diameter, slot length and clamping
force are all settings at the top of the file. It needs numpy, scipy and scikit-image.

## Safety

- Use the laptop **on battery** during recordings, never plugged into the wall.
- No sharp edges should touch the scalp. Sand any rough spots, especially the holder bottoms.
- Stop if it hurts, presses too hard, or the skin gets irritated.
- Clean the electrodes and holders after each person.

Research prototype, not a medical device.
