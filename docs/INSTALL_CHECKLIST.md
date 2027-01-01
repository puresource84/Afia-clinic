# Afia Clinic: install checklist (one clinic)

Use this on every install, in order. It takes about 2 working days
spread over the first week. Tick each line in the clinic's file.

## Before the visit

- [ ] The clinic PC: Windows 10 or 11, 8 GB memory, SSD with 256 GB or
      more, stays on during clinic hours, plugged into a UPS if possible.
- [ ] A USB disk or a second drive for the second backup copy.
- [ ] The clinic's patient list exported from the old system as Excel
      (.xlsx) or CSV, with a first row of column titles.
- [ ] Their treatment price list, dentists' names and working hours,
      and the clinic name, address and phone for the invoice header.
- [ ] A clinic code agreed with the owner (for example BSR-EASYDENT).

## Day 1: install (2 to 3 hours)

- [ ] Run `install.ps1` (Windows) or `install.sh` (Linux/Docker) from the
      release branch. Keep the generated master password in the clinic's
      file, not on the clinic PC desktop.
- [ ] Create the database with Country: Iraq and Language: Arabic, so the
      clinic works in Iraqi dinars and the screens open in Arabic.
- [ ] Install Afia Clinic (the licence manager and Afia Clinic Operations
      come with it). The 30-day trial starts now.
- [ ] Copy `itcs_license_manager/secret_config.py` for this server from
      the ITCS PC, then set the clinic code on the licence record.
- [ ] Backup password: add `afia_backup_password = <a long random
      password>` to the Odoo config file and restart Odoo. Every backup is
      then saved as an encrypted `.zip.enc`. Keep the password in ITCS's
      password manager and on the clinic's sealed handover sheet: without
      it no backup can be restored.
- [ ] Configuration > System > Backup Settings: set the second copy folder
      to the USB disk, keep 14 days, press "Save and back up now", and
      check that the file appears on both drives.
- [ ] Company: clinic name, logo, address, phone. Check an invoice prints
      with them, in Arabic.
- [ ] Journals: one Cash journal and one Bank (card machine) journal.
- [ ] Dentists (Configuration > Dentists) with their working hours (Time
      Shifts), then staff users with the right role: Receptionist,
      Hygienist, Dentist, or Dentist who also manages the clinic.
- [ ] Chairs (Configuration > Chairs): one line per dental chair, then
      each dentist's usual chair on the dentist form.
- [ ] Imaging devices (Configuration > Imaging Devices): for each X-ray
      sensor, panoramic unit or intraoral camera, set its software to save
      or export new images to one folder, enter that folder and the chair
      it serves, take a test image and press "Read the folder now". On
      Docker, the folder is docker/imaging on the clinic PC and
      /mnt/imaging/... inside Afia. Ask the clinic to name exported files
      with the Afia patient number (PAT-00012) where the software allows it.
- [ ] Treatments: enter the clinic's own prices in dinars.
- [ ] Patients > Import Patients: import the patient list. Read the
      result and fix any skipped rows in the sheet, then import again
      (patients already in Afia are skipped).
- [ ] From another PC or a tablet on the clinic network, open Afia in the
      browser at the clinic PC's address.

## Day 2: training at the clinic (2 hours)

- [ ] Front desk (1 hour): register a patient and fill the medical
      history, book, confirm, mark Arrived, Take Payment in cash and by
      card, a partial payment, the Unpaid Visits list, the daily cash close.
- [ ] Dentists (1 hour): an X-ray taken in the chair appearing on the
      patient, the Unfiled Images list, the tooth chart, allergy alert, treatment plan
      and quote, consent, clinical note, prescription, X-ray attachment,
      visit discount, marking the visit Done.
- [ ] Owner: the reports and the daily cash close print.

## Week 2: check visit

- [ ] Backups: the Backups list shows one every night, and the USB copy
      is there.
- [ ] Questions from staff; adjust prices and shifts.
- [ ] Set recall reminders (Telegram) if the clinic wants them.

## Before the trial ends (day 25)

- [ ] Agree the plan (dentist count) and period (1, 6 or 12 months).
- [ ] Generate the key on the ITCS PC for the clinic code and dentist
      count, apply it, and check the licence shows the new end date.

## Security before the first real patient

- [ ] The Odoo config has `list_db = False` and a long random
      `admin_passwd` (the Windows installer sets both; check them).
- [ ] The admin login has its own strong password, and the admin and
      every dentist turn on two-step sign-in (their profile > Account
      Security).
- [ ] Port 8069 is not forwarded on the clinic router. If other PCs use
      Afia, Windows Firewall allows 8069 only from the clinic's own network.
      Any access from outside the clinic goes over HTTPS (for example a
      Cloudflare Tunnel), with `proxy_mode = True`.
- [ ] Every staff member has their own login with one clinic role. Nobody
      at the clinic gets Odoo's Settings (technical administrator) right.
- [ ] Sign in once as the receptionist and check that X-ray reports and
      clinical notes do not open.
- [ ] BitLocker is on for the clinic PC disk, and Windows has a screen lock.
- [ ] A backup file ends in `.zip.enc`, and one test restore worked.

## Restoring a backup

1. Copy the newest backup from the USB disk to the new or repaired PC.
   If it ends in `.zip.enc`, open it first with
   `python tools/afia_backup_decrypt.py <file>.zip.enc` and the backup
   password; this writes the `.zip`.
2. Open `http://localhost:8069/web/database/manager` (turn `list_db` on
   in the Odoo config for the restore, then off again).
3. Restore Database, choose the zip, keep the same database name, and
   answer "This database was moved".
4. Copy `secret_config.py` back into `itcs_license_manager/` and restart.

## Upgrading a clinic to a new Afia release

1. Back up first: Configuration > System > Backups > Back up now, and
   copy the zip to the USB disk.
2. Replace the `modules` folder with the new release (keep
   `itcs_license_manager/secret_config.py`).
3. Upgrade every module, not only Afia Clinic, so changes in the
   underlying Afia modules (Arabic, new questions, fixes) load too:
   - Docker: `docker compose run --rm odoo odoo -d <database> -u all --stop-after-init`
   - Windows service: stop Odoo, run `odoo-bin -c <config> -d <database> -u all --stop-after-init`, start Odoo.
4. Open Afia, book and pay one test visit, then delete it.
