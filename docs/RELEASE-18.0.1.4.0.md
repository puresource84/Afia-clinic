# Release 18.0.1.4.0 (1 Jan 2027)

The one version that holds all Afia work to date: everything in
18.0.1.3.0 (and so 18.0.1.2.0, 18.0.1.1.0, main, 18.0 and the
18.0 consolidation), the demo screenshots, and the two features below.

## New: booking by chair (`afia_chairs`)

- Configuration > Chairs: the clinic's dental chairs (one, "Chair 1", to
  start with).
- Each dentist has a usual chair, filled in on every new booking; the
  front desk can change it.
- A chair cannot be booked twice for the same time. Urgent squeeze-ins
  are the exception, as for dentists.
- Online booking only offers a dentist's times when their usual chair is
  free.
- Chair on the appointment form, list, calendar (with a chair filter),
  search (group by chair) and the patient flow board card.

## New: X-ray and camera link (`afia_xray_bridge`)

Software integration only; each device keeps its own driver and software.

- Configuration > Imaging Devices: an X-ray sensor, panoramic/CBCT unit or
  intraoral camera, the folder its software saves or exports new images
  to, and the chair it serves.
- Every minute Afia reads those folders (JPEG, PNG, BMP, TIFF, DICOM) and
  files each image:
  1. by the patient ID in the DICOM header, or an Afia number in the file
     name (PAT-00012, PAT_00012, PAT00012);
  2. otherwise to the patient who is in that chair right now;
  3. otherwise by a file name equal to an imported chart number from the
     old system (camera counters like IMG_0001 are never used this way);
  4. otherwise to Patients > Unfiled Images, where the front desk picks the
     patient.
- X-rays become X-ray reports on the patient; images also attach to the
  day's visit. Files read move to an "imported" subfolder; nothing is
  deleted.
- Docker: `docker/imaging` on the clinic PC is `/mnt/imaging` in Afia.

Not in this version: TWAIN capture from the browser, and a DICOM viewer
(DICOM files are stored and open in the imaging software).

## Clinical notes and reception (AFIA-QA-002)

- A receptionist no longer reads patients' clinical (SOAP) notes. The
  clinic administrator can allow it for one person at a time: tick "May
  read clinical notes" on that user's form (read only). Off by default for
  every receptionist, including existing ones after the upgrade.
- The appointment form still shows the number of notes to everyone.

## Dinar prices after a currency switch (AFIA-QA-001)

- A database created in US dollars and switched to Iraq afterwards now
  gets the dinar example prices, on the switch or on the next `-u all`.

## Not included

`feature/imaging-bridge-2026-12-26` (an `afia_imaging` module) was never
pushed to GitHub, so it could not be compared or merged. If it is pushed,
compare it with `afia_xray_bridge` before keeping either.

## Verified

See the report for this release: full suite, every role in Arabic and
English, the visit cycle, and an upgrade of an 18.0.1.2.0 database.
