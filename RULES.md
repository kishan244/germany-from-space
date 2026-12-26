# Rules, written before looking

Committed before any picture of the new sites was read. The numbers are in `rules.toml`.
A rule changed after looking is listed at the bottom with the reason, and the first result stays in the report.

## Already seen

A first trial on 25 December 2026 had looked at these, so they prove nothing here:

- Duisburg-Schwelgern furnace 1 was dark in 3 of 3 pictures during its 2021 repair, and hot in 77 of 108 others.
- A2 near Oelde: middle value 440 finds on 40 workdays, 203 on 7 Sundays (a simple colour threshold, not the method used here).
- HKM furnace A, off since 20 September 2026, was not clearly seen.

## Heat

- A pixel is hot when B12 is over 3000 and over 1.15 times B11.
- A furnace is hot in a picture when any pixel within 100 m of its position is hot.
  A works watched as a box is hot when any pixel in the box is hot.
- A picture counts for a spot only when less than 10% of the 1 km box around it is cloud, shadow or snow.
  A box site uses its own box.
- **Alarm:** 3 clear pictures in a row without a hot pixel. It ends at the next hot picture.
- **Hit:** an alarm overlaps a published stoppage.
- **Miss:** a published stoppage with 3 or more clear pictures and no alarm.
- **Cloud gap:** a published stoppage with fewer than 3 clear pictures. It is neither hit nor miss.
- **False alarm:** an alarm that overlaps no published stoppage. An unpublished stop would look the same,
  so this count is an upper bound.
- Weekly value per site: the share of its furnace spots that were hot in the week's clear pictures.
  A week without a clear picture is a gap, never a zero.

## Lorries

- Method: Fisser and others 2022 (S2TD), their trained random forest and object rules, motorway only.
- A picture counts for a stretch when less than 5% of its road pixels are cloud, shadow, snow or missing.
- Weekly value: each stretch's finds divided by that stretch's middle workday value of 2023 (no later data leaks into it), averaged over the
  pictures of the week.
- **False finds:** the same method with the road mask moved 400 m sideways, and the finds on Sundays,
  when most lorries may not drive.
- **Same-day test:** correlation with the unadjusted daily truck toll index, workdays only, because the
  weekday pattern alone would look like skill.
- **Sunday test:** a stretch passes when its middle Sunday value is under 60% of its middle workday value.

## Against the official figures

- Lorries: monthly mean of the unadjusted toll index. Heat: monthly crude steel in Germany, and as a
  second target the oxygen steel part, which is what blast furnaces feed.
- **Simple guess:** this month equals last month.
- **Satellite guess:** last month plus b times the change of the satellite value, with b fitted only on
  earlier months (at least 12 of them).
- The satellite guess beats the simple guess only if its mean absolute error over the same months is lower.

## Added after looking

No rule above was changed. These were added once the first results were in, and are marked as such in
`reports/scores.md`:

- Beside each heat hit, how often the alarm fires in a period of the same length with no published stop.
- The lorry correlation again without holiday-like workdays (toll index under 100).
- Heat alarm lengths other than 3.
- The monthly lorry comparison again with workday pictures only, because Saturdays and Sundays have less traffic.
- How the page words and draws the results (the numbers are in `gfs/site.py`): a hit counts as "Found" when
  under 10% of other periods also raise the alarm, "Found, weakly" under 50% and "Proves nothing" from there;
  the headline week needs 3 road pictures; a chart month needs 5 road pictures or 10 clear furnace looks; a
  week's square is red from 75% hot looks and yellow from 40%. The scores above do not use any of these.

A first scoring left Sundays out of the combined lorry value, against the weekly rule above. Its result was
7.21 points against 7.09 for the simple guess (simple closer). The code now follows the rule.
