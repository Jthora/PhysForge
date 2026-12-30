# What an aircraft project needs from us

*2026-12-29. A wish list from the Sea Duck project, a twin-engine flying boat of about 17 tonnes that would be certified under US transport rules (14 CFR Part 25).*

Those rules accept a calculation in place of a test only where experience shows that the method is reliable for that kind of structure ([25.307](https://www.ecfr.gov/current/title-14/section-25.307)). **So every honest comparison with an old experiment is worth keeping, including the misses.**

## In order of need

| | Question | Rule | Old experiments to repeat | Pass mark to agree first | Size of job |
|---|---|---|---|---|---|
| 1 | How hard does water hit the hull bottom? | 25.521 to 25.537 | NACA wedge and hull drop tests; JRS-1 landings | Peak pressure within 20%, total force within 10% | Small: a 2D wedge first |
| 2 | How much drag does a stepped hull make, up to liftoff? | Takeoff performance | NACA TN 512 and other tank tests | Drag within 10% at every speed | Medium |
| 3 | Where does the spray go? | 25.239, 25.1091 | NACA spray photographs and height tables | Spray height within 15% | Large |
| 4 | Does it start to porpoise? | 25.239 | NACA trim-limit tests | Trim limits within 1° | Large |
| 5 | Does it stay upright when flooded, in waves? | 25.755 | Ship flooding benchmarks | Rest angle within 2° | Medium |
| 6 | What does a bird do to a tail edge? | 25.631 | Published bird-impact tests | Peak force within 20%, same failure | Medium, needs a structures solver |
| 7 | Do water loads bend the hull, and does that change them? | 25.521 | Flexible wedge drop tests | Strain within 20% | Large. After 1 |

Pass marks are proposals. Fix them, and save the prediction, before opening the measured results.

**Start with number 1.** It is small, has good public data, and sets the weight of the hull.

## The record to keep for each test

Save one JSON file for each comparison, so that a later design can find it.

| Field | Example |
|---|---|
| `phenomenon` | Peak pressure on a flat-sided wedge entering water |
| `solver`, `version`, `settings_file` | OpenFOAM v2612 |
| `experiment` | Report number and link |
| `tested_range` | Angles, speeds and sizes that were compared |
| `error` | Miss at each point, with its sign |
| `grid_check` | Answers on three grids |
| `blind` | true only if the prediction was saved before the answer was seen |
| `do_not_use_for` | Shapes or speeds outside the test |
| `repeated_by` | Who else got the same result |
| `rule` | 25.533 |
| `state` | Always "research only" until an authority says otherwise |

A pass covers only the range that was tested. It is not approval of anything.
