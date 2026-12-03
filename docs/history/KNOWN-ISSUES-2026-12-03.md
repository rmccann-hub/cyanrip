# Known issues: the closed item moved on 2026-12-03, as it stood then

Moved here from `docs/KNOWN-ISSUES.md` at `ce0be453`, word for word below this
header, under that file's rule that an item leaves only when it is fixed and a
test pins it, to a dated file under `docs/history/`. Its own text says it
"moves to history once `.37` is released": `.37` was published on beta at
`a815ed3` on 2026-12-03 (ledger row 52). It is history and is not maintained;
an item that turns out not to be closed goes back.

| Item | Closed by | Pinned by |
|---|---|---|
| paranoia's identify message could start a line from the `-d` path or the drive's INQUIRY strings (US-1) | `8cbc37f4`, released in `.37` | `sc_identify_message_keeps_a_value_in_its_line` (the path; the INQUIRY half is shown by nothing, HW-14) |

### paranoia's identify message can still start a line, from the `-d` path or the drive's INQUIRY strings

**What is left of *A value the log echoes could start a line of its own***,
fixed in `.28` (`46cec2a1`, held by `tests/logescape.c` and
`log_values_cannot_forge_a_line`) and moved to
`docs/history/KNOWN-ISSUES-2026-11-16.md` on 2026-11-16. One newline is still
kept: paranoia's own messages are written a line at a time, and they name the
`-d` path and the drive's INQUIRY strings, so a newline in either still starts
a line there. Ours to escape when the rig can show it; Platterpus would read
the escaped form as the drive's own text (our round 38 lap 3 S19 (b), their
lap 4 S13; `docs/OPEN-ITEMS.md` US-1 and HW-14).

**Fixed for `.37`** (US-1, our round 44 lap 3 S13), and moves to history once
`.37` is released. A newline inside either value now stays in its line,
escaped `<U+000A>`, and only the newlines between values end a line.
`crip_log_library_text()` in `src/cyanrip_main.c` is given both values from
where paranoia holds them: `cdio_get_arg(cdio, "source")`, which paranoia
prints after `Checking`, and its drive's `drive_model`, which it prints after
`CDROM sensed:` (libcdio-paranoia 10.2+2.0.2,
`lib/cdda_interface/scan_devices.c:199-200` and `:320-321`). The path is held
on an image by `sc_identify_message_keeps_a_value_in_its_line`, revert-proved.
The INQUIRY half is the same code given paranoia's own string, and nothing
shows it: no image names a drive, and no drive's INQUIRY can be made to carry
a newline, which is why HW-14 closed on 2026-11-25.
