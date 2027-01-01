# Release 18.0.1.3.0 (1 Jan 2027)

Built on `release/18.0.1.2.0` (licence keys, unpaid visits, 30-day trial).
Goal: Afia ready to sell to Basra dental clinics.

## New: Afia Clinic Operations (`afia_clinic_ops`)

- **Nightly backup.** Every night at 23:30 Baghdad time Afia saves a zip
  of the database and its files (the same format as Odoo's own backup, so
  the standard Restore Database screen takes it), copies it to a second
  folder such as a USB disk, and removes backups older than 14 days while
  always keeping the newest 3. Works with `list_db = False`. A failed night
  is listed in red under Configuration > System > Backups; a missing USB
  disk is noted but does not fail the backup. "Back up now" for the admin.
- **Import Patients** (Patients menu): Excel (.xlsx) or CSV from the old
  system, column titles in Arabic or English, Arabic digits accepted,
  Iraqi mobile numbers matched however they are written (0770, +964770,
  00964770). Patients already in Afia are skipped, so it can be run again.
- **Daily Cash Close** (Billing menu): money in by payment method (cash,
  card), refunds, what each dentist billed, and the unpaid visits of the
  day, with a printable page and signature line.
- **Visit discount (%)** on the appointment, applied to the treatment
  lines of the invoice (medicines keep their price) and to the amount
  owed before the invoice exists.
- **Duplicate patient warning** when a new patient's mobile number is
  already on another patient's file.

## Fixes

- Answering "Yes" to a medical-history question crashed the patient form
  (the alert summary read a field that does not exist). Fixed, with a test.
- A new clinic had no medical-history questions. 16 standard dental
  questions now ship with Afia (diabetes, heart, blood thinners, bleeding,
  pregnancy, infectious disease, bisphosphonates, anaesthetic reaction…),
  each in Arabic and English.

## Arabic

About 1,175 screen texts that showed in English on an Arabic screen are
now in Arabic, across every module, including the licence and trial
messages (`itcs_license_manager` had no Arabic at all). New installs
through `install.ps1` create the database in Arabic.

## Installers

- `install.ps1` installs `afia_clinic_ops` and creates the database in
  Arabic; `install.sh` asks for Language: Arabic.
- New `docs/INSTALL_CHECKLIST.md`: one-clinic install, training and
  restore steps.

## Verified (cloud, Docker, Odoo 18.0-20251222)

- Full automated suite on a fresh database with demo data.
- Every Afia screen opened as receptionist, hygienist, dentist and clinic
  admin, in English and Arabic (294 screens), no errors.
- Full visit in English and Arabic: receptionist registers the patient
  with a medical-history "Yes", books, confirms, marks Arrived; dentist
  charts tooth 36, puts the patient in the chair, gives a 10% discount and
  finishes; receptionist takes half in cash (visit stays owed), then the
  rest (visit Paid); daily close and invoice print.
- Upgrade of a production-style 18.0.1.2.0 database (no demo data).

## Licence behaviour

Unchanged: 30-day trial on new installs, 7 days of grace, then read-only
until a key is applied.
