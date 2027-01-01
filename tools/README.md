# Static checks

Run both before any packaging or release. They are fast and catch the
failure classes that cost eight Odoo runs during the 18.0 consolidation.

```
python3 tools/layercheck.py  modules
python3 tools/importcheck.py modules
```

- **layercheck.py** — for every module, resolves its dependency closure and
  flags any model used via `env['...']` or any `type="object"` button method
  that is defined outside it. Catches a file placed in a module that loads
  before the module providing what it needs.
- **importcheck.py** — verifies every `from odoo.addons.X.Y import Z` and
  `from .Y import Z` resolves: the file exists *and* actually defines the
  imported name. Catches imports left behind when a file is renamed.

Neither replaces running the suite. Both passed clean on builds that the
Odoo run then rejected — they are a fast pre-filter, not the gate.
The gate is `docs/TEST_REPORT_*.md`.

# Licence keys (ITCS only)

`afia_license_keys.py` makes and checks Afia licence keys, fixed-date or
activation (length only). It reads `LICENSE_SECRET` from a private
`secret_config.py` given by `--secret-file` or `AFIA_LICENSE_SECRET_FILE`;
the secret is never committed. Run it with no arguments for help.

# Dental chart screen check

`chart_widget_check.js` mounts the real chart widget in jsdom, once as a
dentist and once as reception, clicks a tooth, opens the panel, adds a
finding, uses a quick button, plans Q3, switches to mixed teeth and the past
date view, and prints what each role sees. The header of the file says how
to get jsdom and Odoo's owl.js. It complements the Odoo tests, which cover
the server side.
