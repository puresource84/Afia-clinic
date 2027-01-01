# Interactive dental chart (branch feature/interactive-chart)

Manhel, 2 Jan 2027: make the chart more interactive for the dentist and the
receptionist; he chose all eleven changes from the proposal. Built on
release/18.0.1.4.0; not merged into main.

Modules: `dental_charting` 18.0.2.0.0 (the chart) and the new
`afia_interactive_chart` 18.0.1.0.0 (plan from the chart, tooth notes follow
the per-user clinical-notes switch; installed with `afia_clinic`).

1. **Reception:** read-only chart (no Save or quick buttons); tooth notes
   hidden unless "May read clinical notes" is ticked on that user, also on
   the printed chart.
2. **Existing, planned, done:** every finding has a status; colour by status
   or by condition; filter All / Existing / Planned / Done.
3. **Tooth panel:** click a tooth for what is on it now, its history with
   dentist and date, X-rays and photos, its plan sessions with price, Mark
   done, Add finding and Book visit.
4. **Several findings per tooth:** a new finding only replaces earlier ones
   on the surfaces it covers; a plan never hides what is in the mouth.
5. **Plan from the chart:** Add to treatment plan puts each tooth on the
   patient's open plan (or a new one) at the treatment's price; marking the
   session done on the plan turns the tooth blue, and Mark done on the chart
   closes the session.
6. **Quick buttons:** Caries found, MO filling, Root canal, Crown,
   Extraction, Missing; the clinic admin edits them under Configuration >
   Chart Quick Buttons.
7. **Many teeth:** shift-click, or Q1 to Q4, Upper, Lower.
8. **Symbols:** X missing, thick X extracted, ring crown, line root canal,
   screw implant, bar bridge; dashed when planned.
9. **Chart on a past date:** read-only view of the mouth on any earlier day.
10. **Mixed dentition:** adult and baby teeth together.
11. **Perio:** a new perio exam skips teeth charted as missing or extracted.

The chart is drawn the same way in Arabic (not mirrored): it is the
dentist's view of the mouth.

Upgrade: `-u all`. Existing findings become "existing".

Verified: 168/168 tests on a fresh database; `-u all` on an Arabic
database and on an older USD database; role walk 310 screens in Arabic and
English; the chart screen check above for dentist and reception.
