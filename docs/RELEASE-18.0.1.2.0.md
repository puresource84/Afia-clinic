# Release 18.0.1.2.0 (29 Dec 2026)

Built on `release/18.0.1.1.0` (the 20 Nov audit fixes), for the Basra pilot.

## Changes

- **Licence keys ship with Afia.** `itcs_license_manager` moved from
  `iraq_pack/` to `modules/` and is a dependency of `afia_clinic`; both
  installers install it. Upgrading `afia_clinic` installs it too.
- **Unpaid visits show as owed.** A visit the dentist marks Done that has
  not been paid shows the amount owed on the visit, on the flow-board card,
  on the patient file (banner and Unpaid Visits button) and in
  Appointments > Unpaid Visits. Booking the same patient again warns about
  the earlier debt. Paying clears it. Arabic included.
- **Iraqi dinars.** `install.ps1` creates the database with Country: Iraq,
  so the company works in IQD; `install.sh` tells you to pick Iraq. A fresh
  clinic database shows whole dinars (no fils). Odoo will not change a
  currency's decimals once entries exist, so a database that already has
  dinar entries keeps three decimals.
- **30-day trial (Manhel, 1 Jan 2027).** A new install creates a trial
  licence (clinic code AFIA-TRIAL) that ends 30 days later; after 7 days of
  grace the clinic goes read-only until ITCS applies a key. Before the first
  key, ITCS sets the clinic code agreed with the clinic, because keys are
  signed for that code. Databases that already have a licence are untouched.
- **Example prices in dinars (Manhel, 1 Jan 2027).** On a clinic that works
  in IQD, the seed and demo treatments get example prices from public Basra
  ranges (check-up 20,000; scaling 25,000; filling 75,000; root canal
  200,000; extraction 50,000; whitening 400,000; veneer 450,000; implant
  2,000,000). A price the clinic has changed is never touched. Each clinic
  sets its own under Configuration > Treatments.
- **install.sh** wrote `odoo.generated.conf` as 600, which the container's
  odoo user cannot read, so no Afia module loaded. Now 644.
- **install.ps1** never installed `afia_clinic` itself; it now does.

## Verified (cloud, Docker, Odoo 18.0-20251222)

- 111/111 automated tests on a fresh database with demo data (incl. the
  trial licence and its read-only end).
- Full visit by role (receptionist books, confirms, marks Arrived; dentist
  starts and finishes; receptionist takes cash, invoice paid, card Paid):
  passed on a fresh production-style database and a demo database.
- Unpaid visit: dentist can finish and save; owed amount shows everywhere
  above.
- Licence cycle: no licence = unenforced; 1, 6 and 12 month keys; reused,
  other-clinic and forged keys refused; grace after expiry; read-only after
  7 days (reads allowed, writes refused); a new key restores it; clinic
  admin cannot see or apply keys.
- 138 menu screens opened as receptionist, dentist, hygienist and clinic
  admin: no errors.

## Open decisions

- Each clinic server needs `modules/itcs_license_manager/secret_config.py`
  (never committed); keys come from the generator on the ITCS PC.
